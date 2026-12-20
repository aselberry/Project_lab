"""Audit original monthly workbooks and build provisional descriptive counts."""

from pathlib import Path
import argparse, hashlib, json, sqlite3, re, calendar
import pandas as pd
from python_calamine import CalamineWorkbook

ROOT = Path(__file__).resolve().parents[2]
ALIASES = {
    "UID": "uid",
    "Start time": "start_time",
    "End time": "end_time",
    "Duration": "duration",
    "Rental place": "start_place_id",
    "Return place": "end_place_id",
    "Start lat": "start_lat",
    "Start lng": "start_lng",
    "End lat": "end_lat",
    "End lng": "end_lng",
    "Customer": "cust_id",
    "Bike number": "bike_number",
    "Termek": "coupon_name",
    "Termék": "coupon_name",
    "bike_name": "bike_number",
    "Bike Number": "bike_number",
    "termek": "coupon_name",
    "termek.Termék": "coupon_name",
}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--raw", type=Path, default=ROOT / "data/raw")
    p.add_argument("--out", type=Path, default=ROOT / "output")
    p.add_argument("--cutoff", default="2025-12-24")
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    cutoff = pd.Timestamp(a.cutoff)
    files = sorted(a.raw.glob("20??_??.xlsx"))
    if not files:
        raise SystemExit("No monthly workbooks found; place originals in data/raw.")
    # Disk-backed duplicate fingerprints, recreated on every run. Raw files never change.
    dbpath = a.out / "duplicate_index.sqlite"
    dbpath.unlink(missing_ok=True)
    db = sqlite3.connect(dbpath)
    db.execute(
        "CREATE TABLE seen (uid TEXT, fingerprint TEXT, PRIMARY KEY(uid,fingerprint))"
    )
    audits = []
    columns = []
    sheets = []
    daily = []
    cats = []
    stations = []
    observed = []
    for f in files:
        w = CalamineWorkbook.from_path(str(f))
        names = w.sheet_names
        # October 2021 has a leading notes sheet; explicitly prefer the named raw rentals.
        candidates = [
            n for n in names if "nextbike" in n.lower() and "rental" in n.lower()
        ]
        selected = candidates[0] if len(candidates) == 1 else names[0]
        sh = w.get_sheet_by_name(selected)
        rows = sh.to_python()
        headers = [str(x).strip() for x in rows[0]]
        for name in names:
            sheets.append(
                {"file": f.name, "sheet": name, "selected_raw": name == selected}
            )
        df = (
            pd.DataFrame(rows[1:], columns=headers).replace("", pd.NA).dropna(how="all")
        )
        original = df.copy()
        df = df.rename(columns=ALIASES)
        required = {
            "uid",
            "start_time",
            "end_time",
            "start_place_id",
            "end_place_id",
            "coupon_name",
        }
        if not required.issubset(df):
            raise ValueError(f"{f.name}: unrecognized raw schema: {headers}")
        for c in original:
            columns.append(
                {
                    "file": f.name,
                    "column": c,
                    "canonical": ALIASES.get(c, c),
                    "missing": int(original[c].isna().sum()),
                    "rows": len(df),
                }
            )
        start = pd.to_datetime(df.start_time, errors="coerce", format="mixed")
        end = pd.to_datetime(df.end_time, errors="coerce", format="mixed")
        if start.dt.tz is not None or end.dt.tz is not None:
            raise ValueError("Offset timestamps require explicit timezone review.")
        month = f.stem.replace("_", "-")
        rawdates = start.dropna().dt.strftime("%Y-%m-%d")
        observed.extend(rawdates.unique().tolist())
        # UID plus a fingerprint of ALL original columns: differing records sharing a UID are retained and flagged.
        hashes = pd.util.hash_pandas_object(original, index=False).astype(str)
        dup = []
        uid_conflicts = 0
        for uid, h in zip(df.uid, hashes):
            uid = "" if pd.isna(uid) else str(uid)
            prior = (
                db.execute(
                    "SELECT fingerprint FROM seen WHERE uid=? LIMIT 1", (uid,)
                ).fetchone()
                if uid
                else None
            )
            cur = db.execute("INSERT OR IGNORE INTO seen VALUES (?,?)", (uid, h))
            dup.append(cur.rowcount == 0)
            uid_conflicts += int(bool(prior and prior[0] != h))
        db.commit()
        duplicate = pd.Series(dup, index=df.index)
        dur = pd.to_numeric(df.get("duration"), errors="coerce")
        elapsed = (end - start).dt.total_seconds()
        clock_shift_like = (dur > 0) & ((elapsed - dur).abs() == 3600)
        # Preserve positive-duration records with an exact one-hour wall-time discrepancy.
        # This flags a DST-like pattern without asserting a documented timezone.
        bad = start.isna() | end.isna() | ((end <= start) & ~clock_shift_like)
        after = start.dt.normalize() > cutoff
        station_start = df.start_place_id.astype("string").str.extract(
            r"^(\d{4})\s*-", expand=False
        )
        station_end = df.end_place_id.astype("string").str.extract(
            r"^(\d{4})\s*-", expand=False
        )
        station_like = station_start.notna() & station_end.notna()
        keep = ~duplicate & ~bad & ~after
        d = df.loc[keep].copy()
        d["date"] = start[keep].dt.strftime("%Y-%m-%d")
        d["pass_type"] = d.coupon_name.astype("string").fillna("__MISSING__")
        d["station_like"] = station_like[keep]
        g = (
            d.groupby(["date", "pass_type"], dropna=False)
            .agg(trips=("uid", "size"), station_like_trips=("station_like", "sum"))
            .reset_index()
        )
        daily.append(g)
        for cat, n in (
            df.coupon_name.astype("string").fillna("__MISSING__").value_counts().items()
        ):
            cats.append({"file": f.name, "pass_type": cat, "raw_rows": int(n)})
        for side, codes, places in [
            ("start", station_start, df.start_place_id),
            ("end", station_end, df.end_place_id),
        ]:
            sd = pd.DataFrame(
                {"code": codes, "label": places, "date": start.dt.strftime("%Y-%m-%d")}
            ).dropna(subset=["code", "date"])
            st = (
                sd.groupby(["code", "label"])
                .agg(
                    first_observed=("date", "min"),
                    last_observed=("date", "max"),
                    records=("date", "size"),
                )
                .reset_index()
            )
            st["file"] = f.name
            st["side"] = side
            stations.extend(st.to_dict("records"))
        mismatch = ((end - start).dt.total_seconds() - dur).abs() > 1
        audits.append(
            {
                "file": f.name,
                "sha256": hashlib.sha256(f.read_bytes()).hexdigest(),
                "bytes": f.stat().st_size,
                "sheet": selected,
                "extra_sheets": "; ".join(n for n in names if n != selected),
                "raw_rows": len(df),
                "min_start": str(start.min()),
                "max_start": str(start.max()),
                "observed_days": rawdates.nunique(),
                "missing_days_in_filename_month": ";".join(
                    sorted(
                        set(
                            pd.date_range(
                                month + "-01",
                                periods=calendar.monthrange(
                                    int(month[:4]), int(month[5:])
                                )[1],
                            ).strftime("%Y-%m-%d")
                        )
                        - set(rawdates)
                    )
                ),
                "outside_filename_month": int(
                    (start.notna() & (start.dt.strftime("%Y-%m") != month)).sum()
                ),
                "invalid_timestamp_or_nonpositive_elapsed": int(bad.sum()),
                "duplicate_fingerprints": int(duplicate.sum()),
                "nonpositive_wall_elapsed": int((end <= start).sum()),
                "clock_shift_like": int(clock_shift_like.sum()),
                "retained_clock_shift_nonpositive_elapsed": int(
                    ((end <= start) & clock_shift_like & keep).sum()
                ),
                "repeated_uid_different_record": uid_conflicts,
                "missing_uid": int(df.uid.isna().sum()),
                "missing_customer": int(
                    df.get("cust_id", pd.Series(dtype=object)).isna().sum()
                ),
                "missing_pass": int(df.coupon_name.isna().sum()),
                "non_station_like": int((~station_like).sum()),
                "duration_disagrees_seconds": int(mismatch.sum()),
                "after_cutoff": int(after.sum()),
                "included_rows": int(keep.sum()),
            }
        )
        print(f"{f.name}: {len(df):,} raw; {keep.sum():,} included", flush=True)
        w.close()
    db.close()
    dbpath.unlink()  # Only derived aggregates leave the run; discard scratch UID fingerprints.
    for name, records in [
        ("file_coverage", audits),
        ("columns", columns),
        ("sheets", sheets),
        ("pass_categories", cats),
        ("station_observations", stations),
    ]:
        pd.DataFrame(records).to_csv(a.out / f"{name}.csv", index=False)
    st = pd.DataFrame(stations)
    st.groupby("code").agg(
        first_observed=("first_observed", "min"),
        last_observed=("last_observed", "max"),
        records=("records", "sum"),
    ).to_csv(a.out / "station_first_last_observed.csv")
    st["month"] = st.file.str[:7].str.replace("_", "-")
    st.groupby(["month", "side"]).code.nunique().rename(
        "distinct_station_like_codes"
    ).to_csv(a.out / "monthly_observed_network.csv")
    ct = pd.DataFrame(cats)
    ct["month"] = ct.file.str[:7].str.replace("_", "-")
    ct.groupby("pass_type").agg(
        first_file_month=("month", "min"),
        last_file_month=("month", "max"),
        raw_rows=("raw_rows", "sum"),
    ).to_csv(a.out / "category_first_last_observed.csv")
    counts = (
        pd.concat(daily)
        .groupby(["date", "pass_type"], as_index=False)[["trips", "station_like_trips"]]
        .sum()
    )
    # No invented zero days: missing observed dates are written separately for review.
    counts.to_csv(a.out / "daily_trips_by_pass.csv", index=False)
    totals = counts.groupby("date", as_index=False)[
        ["trips", "station_like_trips"]
    ].sum()
    totals.to_csv(a.out / "daily_trips.csv", index=False)
    counts["month"] = counts.date.str[:7]
    monthly = counts.groupby(["month", "pass_type"], as_index=False)[
        ["trips", "station_like_trips"]
    ].sum()
    monthly["share"] = monthly.trips / monthly.groupby("month").trips.transform("sum")
    monthly.to_csv(a.out / "monthly_trips_by_pass.csv", index=False)
    mt = monthly.groupby("month", as_index=False)[["trips", "station_like_trips"]].sum()
    mt["observed_raw_days"] = [
        sum(x.startswith(m) for x in set(observed)) for m in mt.month
    ]
    mt["included_days"] = [
        totals.loc[totals.date.str.startswith(m), "date"].nunique() for m in mt.month
    ]
    mt["calendar_days"] = [
        calendar.monthrange(int(m[:4]), int(m[5:]))[1] for m in mt.month
    ]
    mt["partial_or_cutoff"] = (mt.observed_raw_days < mt.calendar_days) | (
        mt.month == a.cutoff[:7]
    )
    mt.to_csv(a.out / "monthly_totals.csv", index=False)
    have = {f.stem.replace("_", "-") for f in files}
    expected = pd.period_range(min(have), max(have), freq="M").astype(str)
    (a.out / "run_summary.json").write_text(
        json.dumps(
            {
                "cutoff": a.cutoff,
                "files": len(files),
                "missing_filename_months": sorted(set(expected) - have),
                "raw_rows": sum(x["raw_rows"] for x in audits),
                "included_rows": int(counts.trips.sum()),
                "timezone": "undocumented; naive source wall times preserved, no conversion",
                "status": "provisional descriptive counts, not price-effect estimates",
            },
            indent=2,
        )
    )
    plot(a.out, mt, monthly)


def plot(out, mt, monthly):
    if mt.empty:
        return  # Audit-only runs after the cutoff have no eligible counts.
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {"font.size": 10, "axes.spines.top": False, "axes.spines.right": False}
    )
    x = pd.to_datetime(mt.month + "-01")
    fig, ax = plt.subplots(figsize=(12, 4.6))
    ax.plot(x, mt.trips, color="#176b71", label="All retained trips")
    ax.plot(
        x,
        mt.station_like_trips,
        color="#999999",
        label="Station-like endpoints (sensitivity)",
        linewidth=1,
    )
    ax.scatter(
        x[mt.partial_or_cutoff],
        mt.loc[mt.partial_or_cutoff, "trips"],
        marker="o",
        facecolors="white",
        edgecolors="#176b71",
        label="Partial month / cutoff",
    )
    ax.axvline(
        pd.Timestamp("2023-01-19"),
        color="#555555",
        linestyle="--",
        linewidth=1,
        label="Price change: 19 Jan 2023",
    )
    ax.set(
        title="MOL Bubi monthly trips — provisional descriptive series",
        xlabel="Trip start month (source wall time)",
        ylabel="Retained trips (count)",
    )
    ax.legend(fontsize=8)
    fig.text(
        0.01,
        0.01,
        "Source: original shared monthly Excel rental sheets. End date: 24 Dec 2025. Partial months are not comparable to full months.",
        fontsize=8,
    )
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(out / "monthly_trips.png", dpi=170)
    plt.close(fig)
    pivot = monthly.pivot(index="month", columns="pass_type", values="share").fillna(0)
    pivot.index = pd.to_datetime(pivot.index + "-01")
    top = monthly.groupby("pass_type").trips.sum().nlargest(6).index.tolist()
    display = pivot[top].copy()
    display["Remaining recorded labels (sum)"] = pivot.drop(columns=top).sum(axis=1)
    fig, ax = plt.subplots(figsize=(12, 5.5))
    display.plot(ax=ax, linewidth=1.5)
    ax.set(
        title="MOL Bubi monthly trip shares by recorded pass category",
        xlabel="Trip start month (source wall time)",
        ylabel="Share of retained trips (0–1)",
        ylim=(0, 1),
    )
    ax.legend(
        title="Recorded category",
        bbox_to_anchor=(1.01, 1),
        loc="upper left",
        fontsize=7,
    )
    fig.text(
        0.01,
        0.01,
        "Source: original rental sheets through 24 Dec 2025. Six largest raw labels + remaining labels summed; no semantic merging. Descriptive, not causal.",
        fontsize=8,
    )
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(out / "monthly_pass_shares.png", dpi=170)
    plt.close(fig)
    # Separate, fully labelled panels make every small recorded category inspectable.
    import math, textwrap

    ncols = 4
    nrows = math.ceil(len(pivot.columns) / ncols)
    fig, axes = plt.subplots(
        nrows, ncols, figsize=(16, nrows * 2.4), sharex=True, sharey=True, squeeze=False
    )
    for ax, cat in zip(axes.flat, pivot.columns):
        ax.plot(pivot.index, pivot[cat], color="#176b71", linewidth=1)
        ax.set_title("\n".join(textwrap.wrap(cat, 32)), fontsize=8)
        ax.set_ylim(0, 1)
    for ax in list(axes.flat)[len(pivot.columns) :]:
        ax.set_visible(False)
    fig.suptitle(
        "Monthly trip shares: every recorded pass label (separate panels)", fontsize=14
    )
    fig.supxlabel("Trip start month (source wall time)")
    fig.supylabel("Share of retained trips (0–1)")
    fig.tight_layout(rect=(0.02, 0.02, 1, 0.97))
    fig.savefig(out / "monthly_pass_shares_all_labels.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
