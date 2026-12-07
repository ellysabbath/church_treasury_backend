import io
from decimal import Decimal
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from reportlab.lib.units import cm
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill
from treasury.models import SabbathEntry, Expense, Department
from churches.models import Church


def money(n) -> str:
    if n is None:
        return "TZS 0"
    return f"TZS {int(n):,}"


def sec_breakdown(church_id, month):
    qs = SabbathEntry.objects.filter(church_id=church_id, month=month)
    tithe = sum(e.tithe for e in qs)
    sadaka_sec = sum(e.sadaka_total * Decimal("0.5") for e in qs)
    camps = sum(e.camps_sec for e in qs)
    specials = sum((s.amount for e in qs for s in e.special_offerings.all()), Decimal("0"))
    total = tithe + sadaka_sec + camps + specials
    return {
        "tithe": tithe, "sadaka_sec": sadaka_sec,
        "camps": camps, "specials": specials, "total": total,
    }


def build_sec_pdf(church: Church, month: str, breakdown: dict) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, margins=2 * cm)
    styles = getSampleStyleSheet()
    story = []

    story.append(Paragraph(f"<b>{church.name}</b>", styles["Title"]))
    story.append(Paragraph(church.address or "", styles["Normal"]))
    story.append(Spacer(1, 8))
    story.append(Paragraph(f"SEC Monthly Report — {month}", styles["Heading2"]))
    story.append(Spacer(1, 12))

    data = [
        ["Kipengele", "Kiasi"],
        ["Zaka (100%)", money(breakdown["tithe"])],
        ["Sadaka 50% (SEC)", money(breakdown["sadaka_sec"])],
        ["Makambi (SEC)", money(breakdown["camps"])],
        ["Sadaka Maalum", money(breakdown["specials"])],
        ["JUMLA KUU", money(breakdown["total"])],
    ]
    t = Table(data, colWidths=[10 * cm, 6 * cm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e40af")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#dbeafe")),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
    ]))
    story.append(t)
    story.append(Spacer(1, 40))

    sig = [["Mweka Hazina", "Mchungaji", "Katibu"]]
    t2 = Table(sig, colWidths=[5.3 * cm] * 3)
    t2.setStyle(TableStyle([
        ("LINEABOVE", (0, 0), (-1, 0), 0.5, colors.black),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
    ]))
    story.append(t2)

    doc.build(story)
    return buf.getvalue()


def build_sec_excel(church: Church, month: str, breakdown: dict) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "SEC"

    ws["A1"] = church.name
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = church.address or ""
    ws["A3"] = f"SEC Monthly Report — {month}"

    rows = [
        ("Kipengele", "Kiasi"),
        ("Zaka (100%)", int(breakdown["tithe"])),
        ("Sadaka 50% (SEC)", int(breakdown["sadaka_sec"])),
        ("Makambi (SEC)", int(breakdown["camps"])),
        ("Sadaka Maalum", int(breakdown["specials"])),
        ("JUMLA KUU", int(breakdown["total"])),
    ]
    for i, (label, value) in enumerate(rows, start=5):
        ws.cell(row=i, column=1, value=label)
        ws.cell(row=i, column=2, value=value)
        if i == 5:
            ws.cell(row=i, column=1).font = Font(bold=True)
            ws.cell(row=i, column=1).fill = PatternFill("solid", fgColor="1e40af")
            ws.cell(row=i, column=2).fill = PatternFill("solid", fgColor="1e40af")

    ws.cell(row=11, column=1, value="JUMLA KUU").font = Font(bold=True)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()