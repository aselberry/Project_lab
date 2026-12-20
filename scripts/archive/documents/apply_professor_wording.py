"""Apply only the supervisor's four tracked text edits to the original DOCX."""

from pathlib import Path
from zipfile import ZipFile
from lxml import etree as E
import json

R = Path(__file__).resolve().parents[3]
O = R / "output/professor_reply"
O.mkdir(exist_ok=True)
N = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
with ZipFile(R / "materials/Early_Findings.docx") as z:
    root = E.fromstring(z.read("word/document.xml"))
changes = [
    ("composition of trips by pass type", "composition of trips by ticket type"),
    ("remained visible in the following year.", "persisted into the following year."),
    (
        "The network also changed, and weather",
        "The network also changed, more bicycles were available, and weather",
    ),
    ("Daily trip counts by pass type", "Daily trip counts by ticket type"),
]
for old, new in changes:
    matches = []
    for p in root.xpath("//w:body/w:p", namespaces=N):
        ts = p.xpath(".//w:t", namespaces=N)
        text = "".join(t.text or "" for t in ts)
        if old in text:
            matches.append((ts, text))
    assert len(matches) == 1, (old, len(matches))
    ts, text = matches[0]
    lo = text.index(old)
    hi = lo + len(old)
    pos = 0
    inserted = False
    for t in ts:
        v = t.text or ""
        a, b = pos, pos + len(v)
        pos = b
        if b <= lo or a >= hi:
            continue
        left = v[: max(0, lo - a)]
        right = v[max(0, hi - a) :]
        t.text = left + (new if not inserted else "") + right
        t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        inserted = True
    assert "".join(t.text or "" for t in ts) == text.replace(old, new, 1)
# Verify exact correspondence with all accepted professor text; never apply comments as edits.
with ZipFile(R / "materials/Early_Findings_commBZ.docx") as z:
    p = E.fromstring(z.read("word/document.xml"))
for d in p.xpath("//w:del", namespaces=N):
    d.getparent().remove(d)
expected = [
    "".join(x.xpath(".//w:t/text()", namespaces=N))
    for x in p.xpath("//w:body/w:p", namespaces=N)
]
actual = [
    "".join(x.xpath(".//w:t/text()", namespaces=N))
    for x in root.xpath("//w:body/w:p", namespaces=N)
]
assert actual == expected
out = O / "Early_Findings_wording_revised.docx"
with ZipFile(R / "materials/Early_Findings.docx") as src, ZipFile(out, "w") as dst:
    for entry in src.infolist():
        dst.writestr(
            entry,
            E.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
            if entry.filename == "word/document.xml"
            else src.read(entry.filename),
        )
(O / "wording_changes.json").write_text(
    json.dumps([{"from": a, "to": b} for a, b in changes], ensure_ascii=False, indent=2)
)
print(out)
