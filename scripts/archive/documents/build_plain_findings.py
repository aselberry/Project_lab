"""Create a plain Word update and separate academic-style plot attachments."""

from pathlib import Path
import csv, zipfile
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "output/findings_2022_2024/word_and_figures"
OUT.mkdir(exist_ok=True)
doc = Document()
sec = doc.sections[0]
sec.page_width = Inches(8.27)
sec.page_height = Inches(11.69)
sec.top_margin = sec.bottom_margin = sec.left_margin = sec.right_margin = Inches(1)
for name in ["Normal", "Title", "Subtitle", "Heading 1", "Heading 2"]:
    st = doc.styles[name]
    st.font.name = "Times New Roman"
    st.font.color.rgb = RGBColor(0, 0, 0)
    st.font.size = Pt(12)
    st.paragraph_format.space_after = Pt(6)
    fonts = st.element.get_or_add_rPr().rFonts
    for attr in list(fonts.attrib):
        if "Theme" in attr:
            del fonts.attrib[attr]
    for attr in ["ascii", "hAnsi", "eastAsia", "cs"]:
        fonts.set(qn("w:" + attr), "Times New Roman")
doc.styles["Normal"].paragraph_format.line_spacing = 1.1
doc.styles["Title"].font.size = Pt(14)
doc.styles["Title"].font.bold = True
doc.styles["Heading 1"].font.bold = True
doc.styles["Heading 1"].paragraph_format.space_before = Pt(9)
for name in ["Title", "Heading 1", "Heading 2"]:
    for el in list(doc.styles[name].element.xpath(".//w:pBdr")):
        el.getparent().remove(el)
doc.add_paragraph("MOL Bubi preliminary findings", style="Title")
doc.add_paragraph(
    "Period: 1 January 2022 to 31 December 2024\nAsel Temiralieva and Marija Vasic\n31 October 2026"
)
doc.add_paragraph(
    "We have prepared an initial descriptive analysis of ridership and pass use over our selected 2022–2024 period. The main finding is that annual-pass trips represented a larger share in both 2023 and 2024 than in 2022. Total recorded ridership also increased. We have not yet estimated how much of these changes can be attributed to the January 2023 price increase."
)


def section(title, text):
    h = doc.add_paragraph(title, style="Heading 1")
    if title == "Seasonality and network context":
        h.paragraph_format.page_break_before = True
    for p in text:
        doc.add_paragraph(p)


section(
    "Data and preparation",
    [
        "The period contains 36 monthly files, with trips recorded on all 1,096 calendar dates. After excluding two records with zero duration, the dataset contains 9,959,348 trips. We standardised the changing column names and checked date coverage, missing values and duplicates. Original files were preserved.",
        "The figures count trips by their starting date. Source timestamps have no documented timezone. We retained and flagged records where a positive recorded duration explains an exact one-hour difference in the wall-clock times. These may reflect clock changes. The main counts include off-station trips; a narrower station-like series is shown for comparison.",
    ],
)
section(
    "Total ridership",
    [
        "There were 2,910,770 retained trips in 2022, 3,400,329 in 2023 and 3,648,249 in 2024. This represents increases of 16.8% in 2023 and 7.3% in 2024. Figure 1 shows the monthly totals. Both the main series and the station-like comparison follow a similar broad seasonal pattern.",
        "These are calendar-year summaries. The price change occurred on 19 January 2023, so the 2023 total includes 18 days before it. Higher totals alone do not demonstrate a positive price effect; weather and service expansion could also contribute.",
    ],
)
section(
    "Changes in pass use",
    [
        "Annual-pass trip share increased from 11.0% in 2022 to 25.1% in 2023, then eased to 22.9% in 2024 (Figure 2). The corresponding annual-pass trip counts were 321,347, 852,918 and 835,325. The shift therefore remained visible in 2024, although annual-pass use did not continue increasing.",
        "Monthly-pass share fell from 78.7% in 2022 to 62.8% in 2023, then partly recovered to 66.1% in 2024. For the figures, we combined only capitalization variants of the same product label. Coupons remain separate from passes and are included with other uncommon products and one missing label in “Other products or missing”. These are shares of trips, not pass sales, customer shares or renewal rates.",
    ],
)
section(
    "Seasonality and network context",
    [
        "Figure 3 compares the same calendar months in 2022, 2023 and 2024. Ridership is substantially higher in the warmer part of each year. This makes matching seasons important, but comparisons of the same months still require weather and network controls.",
        "Figure 4 shows that observed station-like origin codes increased from 156 in January 2022 to 219 in December 2024. This is a diagnostic based on trip labels, not an official count of operating stations. A verified roster and opening dates are needed for a comparable-station analysis.",
    ],
)
section(
    "Next steps and questions",
    [
        "The next stage is to confirm product groupings and station-selection rules, obtain weather data and document station or fleet changes. We would appreciate advice on an appropriate regression design for 2022–2024 and access to the earlier analysis code, weather extract and station history. No individual retention or renewal analysis has been conducted."
    ],
)
section(
    "Separate figure attachments",
    [
        "Figure 1 – Monthly trip counts.\nFigure 2 – Monthly trip shares by product group.\nFigure 3 – Monthly ridership compared across years.\nFigure 4 – Observed station-like origin codes.",
        "Source for all figures: BKK monthly rental sheets supplied for the project, January 2022–December 2024. All results are provisional descriptive findings.",
    ],
)
footer = sec.footer.paragraphs[0]
footer.alignment = 2
field = OxmlElement("w:fldSimple")
field.set(qn("w:instr"), "PAGE")
footer._p.append(field)
doc.core_properties.author = "Asel Temiralieva and Marija Vasic"
doc.core_properties.title = "MOL Bubi preliminary findings 2022 to 2024"
path = OUT / "MOL_Bubi_Preliminary_Findings_2022_2024.docx"
doc.save(path)
print(path)
