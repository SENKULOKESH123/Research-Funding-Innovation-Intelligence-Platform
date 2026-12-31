"""Module 11: reports and export.

Five report kinds, three formats. PDF and Excel are built in memory and streamed
back with the right content type, so nothing is written to disk on the server.
"""

import io
from datetime import datetime, timezone

from openpyxl import Workbook
from openpyxl.styles import Font
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

KINDS = {
    "funding": "Funding report",
    "patent": "Patent report",
    "research_trend": "Research trend report",
    "innovation_intelligence": "Innovation intelligence report",
    "commercialization": "Commercialization report",
}


def build_report(kind: str, data: dict, title: str | None = None) -> dict:
    """Assemble the sections for a report kind from data already computed."""
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    heading = title or KINDS.get(kind, "Report")
    sections: list[dict] = []

    if kind in {"funding", "innovation_intelligence"}:
        sections.append({
            "heading": "Funding opportunities",
            "columns": ["Title", "Funder", "Amount (INR)", "Deadline", "Themes"],
            "rows": [
                [g.get("title"), g.get("funder"), g.get("amount_inr"), g.get("deadline"),
                 ", ".join(g.get("themes") or [])]
                for g in data.get("grants", [])
            ],
        })
    if kind in {"patent", "innovation_intelligence"}:
        sections.append({
            "heading": "Patent landscape",
            "columns": ["Title", "Assignee", "Year", "Cluster", "Citations"],
            "rows": [
                [p.get("title"), p.get("assignee"), p.get("year"), p.get("cluster_id"), p.get("citations")]
                for p in data.get("patents", [])
            ],
        })
    if kind in {"research_trend", "innovation_intelligence"}:
        trend = data.get("trend", {})
        sections.append({
            "heading": "Research trend",
            "columns": ["Year", "Papers"],
            "rows": [[year, count] for year, count in zip(trend.get("years", []), trend.get("counts", []))],
        })
        sections.append({
            "heading": "Growth keywords",
            "columns": ["Keyword", "Earlier", "Later", "Change"],
            "rows": [
                [row.get("keyword"), row.get("early"), row.get("late"), row.get("delta")]
                for row in data.get("keyword_trend", [])
            ],
        })
    if kind in {"commercialization", "innovation_intelligence"}:
        sections.append({
            "heading": "Commercialization recommendations",
            "columns": ["Item", "Route", "Score", "Startup ready"],
            "rows": [
                [r.get("item"), r.get("recommended_route"), r.get("score"), r.get("startup_ready")]
                for r in data.get("recommendations", [])
            ],
        })
    if kind == "innovation_intelligence":
        counts = data.get("counts", {})
        sections.insert(0, {
            "heading": "Platform summary",
            "columns": ["Metric", "Value"],
            "rows": [[key.replace("_", " "), value] for key, value in counts.items()],
        })

    return {
        "kind": kind,
        "title": heading,
        "generated_at": generated,
        "sections": sections,
    }


def _cells(value) -> str:
    if value is None:
        return ""
    return str(value)


def to_pdf(report: dict) -> bytes:
    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer, pagesize=A4,
        leftMargin=18 * mm, rightMargin=18 * mm, topMargin=18 * mm, bottomMargin=16 * mm,
        title=report["title"], author="Research Funding and Innovation Intelligence Platform",
    )
    styles = getSampleStyleSheet()
    story = [
        Paragraph(report["title"], styles["Title"]),
        Paragraph("Generated %s" % report["generated_at"], styles["Normal"]),
        Spacer(1, 6 * mm),
    ]
    for section in report["sections"]:
        story.append(Paragraph(section["heading"], styles["Heading2"]))
        rows = [section["columns"]] + [[_cells(c) for c in row] for row in section["rows"]]
        if len(rows) == 1:
            rows.append(["no records"] + [""] * (len(section["columns"]) - 1))
        table = Table(rows, repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f2937")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f1f5f9")]),
        ]))
        story.append(table)
        story.append(Spacer(1, 6 * mm))
    document.build(story)
    return buffer.getvalue()


def to_excel(report: dict) -> bytes:
    book = Workbook()
    sheet = book.active
    sheet.title = report["kind"][:28]
    sheet["A1"] = report["title"]
    sheet["A1"].font = Font(bold=True, size=13)
    sheet["A2"] = "Generated %s" % report["generated_at"]
    row = 4
    for section in report["sections"]:
        sheet.cell(row=row, column=1, value=section["heading"]).font = Font(bold=True)
        row += 1
        for column, name in enumerate(section["columns"], start=1):
            sheet.cell(row=row, column=column, value=name).font = Font(bold=True)
        row += 1
        for record in section["rows"]:
            for column, value in enumerate(record, start=1):
                if isinstance(value, (list, dict)):
                    value = str(value)
                sheet.cell(row=row, column=column, value=value)
            row += 1
        row += 1
    for column in range(1, 8):
        sheet.column_dimensions[chr(64 + column)].width = 26
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def to_json(report: dict) -> dict:
    return report
