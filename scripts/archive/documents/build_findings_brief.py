"""Build the short supervisor update from the 2022-2024 descriptive outputs."""

from pathlib import Path
import json, math
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Image,
    Table,
    TableStyle,
    PageBreak,
    KeepTogether,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "output/findings_2022_2024"
s = json.loads((OUT / "summary.json").read_text())
annual = s["annual"]
pdfmetrics.registerFont(TTFont("Arial", "/System/Library/Fonts/Supplemental/Arial.ttf"))
pdfmetrics.registerFont(
    TTFont("ArialBold", "/System/Library/Fonts/Supplemental/Arial Bold.ttf")
)
pdfmetrics.registerFontFamily("Arial", normal="Arial", bold="ArialBold")
styles = getSampleStyleSheet()
styles.add(
    ParagraphStyle(
        name="BodyA",
        fontName="Arial",
        fontSize=10,
        leading=14,
        spaceAfter=8,
        textColor=colors.HexColor("#222222"),
    )
)
styles.add(
    ParagraphStyle(
        name="SmallA",
        parent=styles["BodyA"],
        fontSize=8.2,
        leading=11,
        spaceAfter=7,
        textColor=colors.HexColor("#555555"),
    )
)
styles.add(
    ParagraphStyle(
        name="HeadingA",
        fontName="ArialBold",
        fontSize=14,
        leading=18,
        spaceBefore=6,
        spaceAfter=9,
    )
)
styles.add(
    ParagraphStyle(
        name="TitleA", fontName="ArialBold", fontSize=21, leading=25, spaceAfter=8
    )
)
styles.add(
    ParagraphStyle(
        name="CaptionA", parent=styles["SmallA"], fontSize=8, leading=10.5, spaceAfter=9
    )
)
story = []
md = []
W = A4[0] - 96


def p(text, style="BodyA"):
    story.append(Paragraph(text, styles[style]))
    md.append(text.replace("<b>", "**").replace("</b>", "**") + "\n")


def heading(text):
    p(text, "HeadingA")


def figure(name, caption):
    iw, ih = ImageReader(str(OUT / name)).getSize()
    story.append(Image(str(OUT / name), width=W, height=W * ih / iw))
    p(caption, "CaptionA")
    md.append(f"![{caption}]({name})\n")


def table(rows, widths):
    t = Table(rows, colWidths=widths, hAlign="LEFT")
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), "ArialBold"),
                ("FONTNAME", (0, 1), (-1, -1), "Arial"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eeeeee")),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#d9d9d9")),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
            ]
        )
    )
    story.append(t)
    story.append(Spacer(1, 10))
    md.extend(" | ".join(str(v) for v in row) + "\n" for row in rows)


p("MOL Bubi preliminary findings", "TitleA")
p("1 January 2022 to 31 December 2024  |  Prepared 31 October 2026", "SmallA")
p("Asel Temiralieva and Marija Vasic<br/>For Professor Zombor Berezvai", "SmallA")
p(
    "We examined whether the shift toward annual-pass trips around the January 2023 price increase remained visible in later data. Annual-pass trips made up a larger share in both 2023 and 2024 than in 2022. Total recorded ridership also rose. These are preliminary descriptive findings; we have not yet separated pricing from weather, seasonality or changes in service provision."
)
heading("Coverage and total ridership")
p(
    "The selected period contains 36 monthly files and trips on all 1,096 calendar dates. After excluding two zero-duration records, the dataset contains <b>9,959,348 trips</b>. We retain trips outside station-like endpoints in the main series and show a narrower sensitivity series. The price change occurred on <b>19 January 2023</b>; the annual totals below are calendar-year summaries, so 2023 includes 18 days before the change.",
    "BodyA",
)
table(
    [["Year", "Retained trips", "Change from previous year"]]
    + [
        [
            a["year"],
            f"{a['trips']:,}",
            "Baseline" if a["year"] == "2022" else f"+{a['change_pct']:.1f}%",
        ]
        for a in annual
    ],
    [65, 150, W - 215],
)
figure(
    "01_monthly_totals.png",
    "Figure 1. Retained monthly trips in 2022-2024. The grey series requires both endpoint labels to have a four-digit station-like code; it is not a verified fixed-station sample. Source: BKK monthly rental sheets supplied for the project.",
)
p(
    "<b>What this shows.</b> Annual trips rose by 16.8% in 2023 and a further 7.3% in 2024. Monthly counts have a pronounced seasonal pattern. The station-like series is lower but follows a similar broad pattern. Growth in these totals does not establish that the price increase raised demand."
)
story.append(PageBreak())

heading("The annual-pass shift remained visible in 2024")
p(
    "We compared both trip shares and absolute counts. The table uses each full calendar year as its denominator. These are the products recorded for trips, not the numbers of passes sold or renewed."
)
figure(
    "02_pass_shares.png",
    "Figure 2. Monthly shares of retained trips by product group, January 2022-December 2024. The dashed line marks 19 January 2023. Source: the same rental sheets and cleaning rules as Figure 1.",
)
table(
    [["Year", "Annual pass trips", "Annual share", "Monthly share", "PAYG share"]]
    + [
        [
            a["year"],
            f"{a['Annual pass']:,}",
            f"{a['Annual pass share']:.1%}",
            f"{a['Monthly pass share']:.1%}",
            f"{a['PAYG share']:.1%}",
        ]
        for a in annual
    ],
    [48, 127, 108, 108, W - 391],
)
p(
    "<b>What this shows.</b> Annual-pass trip share increased from <b>11.0% in 2022 to 25.1% in 2023</b>, then eased to <b>22.9% in 2024</b>. Annual-pass trips rose from 321,347 to 852,918, then declined slightly to 835,325. Thus the annual-pass shift remained visible in the following calendar year, but did not continue increasing in 2024."
)
p(
    "Monthly-pass share moved in the opposite direction: 78.7% in 2022, 62.8% in 2023 and 66.1% in 2024. Its partial recovery in 2024 suggests that describing a permanent, one-way move from monthly to annual passes would be too strong."
)
p(
    "<b>Category handling.</b> For these display groups we combine only capitalization variants of the same label, such as “Éves bérlet” and “Éves Bérlet”. Annual coupons remain separate from annual passes and monthly coupons remain separate from monthly passes. Coupons, other products and one missing label are included in “Other products or missing”. The original labels and the full display mapping are retained in the accompanying data.",
    "SmallA",
)
p(
    "<b>Interpretation limit.</b> The pattern is consistent with a longer-lasting change in the mix of trips after January 2023. It does not establish that particular users switched products, bought early, or renewed annual passes. We do not have verified purchase or renewal histories.",
    "BodyA",
)
story.append(PageBreak())

heading("Seasonality and network changes affect comparisons")
figure(
    "03_same_months.png",
    "Figure 3. Monthly retained trips overlaid by calendar month for 2022, 2023 and 2024. Matching months makes broad seasonality visible; it does not control for differences in weather or the network. Source: the same rental sheets.",
)
p(
    "<b>What this shows.</b> Demand is substantially higher in the warmer part of each year. Comparing neighbouring winter and spring months alone could mistake a seasonal change for a pricing response. Comparisons across the same calendar months provide a more useful descriptive starting point; weather-adjusted analysis is still needed."
)
figure(
    "04_network_context.png",
    "Figure 4. Distinct station-like origin codes appearing in each month, January 2022-December 2024. This is an observation-based diagnostic, not an official count of operating stations or their opening dates. Source: origin labels in the raw rental sheets.",
)
p(
    "<b>Why this matters.</b> Observed origin codes increased from 156 in January 2022 to 219 in December 2024. The series can reflect network changes, usage and naming inconsistencies. We need a verified station roster and opening dates before constructing a comparable-station analysis or attributing higher totals to pricing."
)
p(
    "<b>Questions for discussion.</b> Could you advise on a suitable regression design for the 2022-2024 period? Are the earlier analysis code and weather extract available? Could we obtain station/fleet history and a product dictionary to check comparability?"
)
p(
    "<b>Data status.</b> Counts remain provisional. Source timestamps have no documented timezone; exact one-hour elapsed-time discrepancies are flagged and retained when explained by positive recorded duration. No weather controls, official network adjustment, individual retention analysis or price-effect estimates are included. Checks passed for date coverage, count reconciliation and product shares.",
    "SmallA",
)
p(
    "Prepared from the local audit and aggregation pipeline and checked against the chosen 2022-2024 period. Broader 2021-2025 material is available as background but is not included in these headline findings.",
    "SmallA",
)


def footer(canvas, doc):
    canvas.setFont("Arial", 8)
    canvas.setFillColor(colors.HexColor("#666666"))
    canvas.drawString(
        48, 25, "MOL Bubi  |  Preliminary descriptive findings  |  2022-2024"
    )
    canvas.drawRightString(A4[0] - 48, 25, f"{doc.page}")


pdf = OUT / "MOL_Bubi_Preliminary_Findings_2022_2024.pdf"
SimpleDocTemplate(
    str(pdf),
    pagesize=A4,
    rightMargin=48,
    leftMargin=48,
    topMargin=38,
    bottomMargin=42,
    title="MOL Bubi preliminary findings 2022 to 2024",
    author="Asel Temiralieva and Marija Vasic",
).build(story, onFirstPage=footer, onLaterPages=footer)
(OUT / "findings_text.md").write_text("\n".join(md))
print(pdf)
