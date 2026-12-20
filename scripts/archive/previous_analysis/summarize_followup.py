from pathlib import Path
import pandas as pd
import re, unicodedata
from python_calamine import CalamineWorkbook

R = Path(__file__).resolve().parents[3]
O = R / "output/professor_followup"
w = CalamineWorkbook.from_path(str(R / "materials/Bubi 2.0 új gyűjtőállomások.xlsx"))
r = w.get_sheet_by_index(0).to_python()
m = pd.DataFrame(r[1:], columns=r[0])
m["code"] = pd.to_numeric(m["Docking station ID"], errors="coerce").map(
    lambda x: f"{int(x):04d}" if pd.notna(x) else None
)


def norm(v):
    return re.sub(r"[^\w]+", "", unicodedata.normalize("NFKC", str(v)).casefold())


obs = pd.read_csv(R / "output/station_observations.csv", dtype={"code": "string"})
obs["code"] = obs.code.str.zfill(4)
obs["name"] = obs.label.str.replace(r"^\d{4}\s*-\s*", "", regex=True).map(norm)
lookup = obs.groupby("name").code.agg(lambda v: sorted(set(v)))
m["match_method"] = "supplied_id"
for idx, row in m[m.code.isna()].iterrows():
    codes = lookup.get(norm(row["Name of the docking station"]), [])
    if len(codes) == 1:
        m.loc[idx, "code"] = codes[0]
        m.loc[idx, "match_method"] = "unique_normalized_name"
    else:
        m.loc[idx, "match_method"] = "unmatched_or_ambiguous_name"
m.to_csv(O / "station_metadata_mapping.csv", index=False)
assert not m.code.dropna().duplicated().any()
s = pd.read_csv(O / "station_year_counts.csv", dtype={"code": "string"}).merge(
    m[["code", "Name of the docking station", "Date of start"]].dropna(subset=["code"]),
    on="code",
    how="left",
    validate="many_to_one",
)
s.to_csv(O / "station_year_with_metadata.csv", index=False)
p = s.pivot(
    index=["scenario", "code"], columns="year", values=["trips", "annual_share"]
)
p.columns = [f"{a}_{b}" for a, b in p.columns]
p = p.reset_index()
p["change_2022_2024_pp"] = 100 * (p.annual_share_2024 - p.annual_share_2022)
p["at_least_1000_trips_each_year"] = (p.trips_2022 >= 1000) & (p.trips_2024 >= 1000)
p = p.merge(
    m[["code", "Name of the docking station", "Date of start"]].dropna(subset=["code"]),
    on="code",
    how="left",
)
p.sort_values("change_2022_2024_pp", ascending=False).to_csv(
    O / "station_share_changes.csv", index=False
)
a = pd.read_csv(O / "annual_ticket_counts.csv")
tot = a.groupby(["scenario", "year"]).trips.sum().unstack("scenario")
tot["removed"] = tot.baseline - tot.at_least_60_seconds
tot["removed_percent"] = 100 * tot.removed / tot.baseline
print("TOTALS", tot.to_string())
print(
    "ANNUAL SHARE",
    a.assign(
        share=100 * a.trips / a.groupby(["scenario", "year"]).trips.transform("sum")
    )
    .query("group=='annual'")
    .to_string(index=False),
)
print(
    "TOP STATIONS",
    p.query("scenario=='at_least_60_seconds' and at_least_1000_trips_each_year")
    .sort_values("change_2022_2024_pp", ascending=False)
    .head(10)
    .to_string(index=False),
)
print(
    "UNMATCHED",
    s.loc[s["Name of the docking station"].isna()]
    .groupby(["scenario", "code"], dropna=False)
    .trips.sum()
    .to_string(),
)
print(
    "ENDPOINT",
    pd.read_csv(O / "endpoint_classification.csv")
    .groupby(["scenario", "origin_kind", "destination_kind"])
    .trips.sum()
    .to_string(),
)
print("SWITCHING", pd.read_csv(O / "switching_summary.csv").to_string(index=False))
print("AUDIT", pd.read_csv(O / "source_checks.csv").sum(numeric_only=True).to_string())
