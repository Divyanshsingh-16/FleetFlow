from __future__ import annotations

import csv
import io
from datetime import date

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.core.exceptions import ValidationError

MEDIA_TYPES = {
    "csv": "text/csv",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pdf": "application/pdf",
}


def _filename(report: str, fmt: str) -> str:
    return f"fleetflow-{report}-{date.today().isoformat()}.{fmt}"


def export_report(table: dict, fmt: str) -> tuple[bytes, str, str]:
    fmt = fmt.lower()
    if fmt not in MEDIA_TYPES:
        raise ValidationError("Unsupported export format. Use csv, xlsx or pdf.")
    if fmt == "csv":
        payload = _csv(table)
    elif fmt == "xlsx":
        payload = _xlsx(table)
    else:
        payload = _pdf(table)
    return payload, MEDIA_TYPES[fmt], _filename(table.get("report", "report"), fmt)


def _columns(table: dict) -> list[str]:
    columns: list[str] = []
    for row in table.get("rows", []):
        for key in row:
            if key not in columns:
                columns.append(key)
    return columns


def _excel_value(value):
    import json
    import uuid
    from datetime import date, datetime
    from decimal import Decimal

    if isinstance(value, datetime):
        return value.replace(tzinfo=None).isoformat(sep=" ")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, (dict, list)):
        return json.dumps(value, default=str)
    return value


def _csv(table: dict) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([f"FleetFlow report: {table.get('report')}"])
    writer.writerow(["From", table.get("date_from"), "To", table.get("date_to")])
    for key, value in (table.get("summary") or {}).items():
        writer.writerow([key, value])
    writer.writerow([])
    columns = _columns(table)
    if columns:
        writer.writerow(columns)
        for row in table.get("rows", []):
            writer.writerow([row.get(c, "") for c in columns])
    return buffer.getvalue().encode("utf-8")


def _xlsx(table: dict) -> bytes:
    wb = Workbook()
    summary = wb.active
    summary.title = "Summary"
    summary["A1"] = f"FleetFlow report: {table.get('report')}"
    summary["A1"].font = Font(bold=True, size=14)
    summary.append(["From", str(table.get("date_from") or "")])
    summary.append(["To", str(table.get("date_to") or "")])
    summary.append([])
    summary.append(["Metric", "Value"])
    for cell in summary[5]:
        cell.font = Font(bold=True)
    for key, value in (table.get("summary") or {}).items():
        summary.append([key, _excel_value(value)])

    sheet = wb.create_sheet("Data")
    columns = _columns(table)
    if columns:
        sheet.append(columns)
        for cell in sheet[1]:
            cell.font = Font(bold=True)
            cell.fill = PatternFill("solid", fgColor="DCE6F5")
        for row in table.get("rows", []):
            sheet.append([_excel_value(row.get(c, "")) for c in columns])
        for idx, column in enumerate(columns, start=1):
            width = max(len(str(column)) + 2, 14)
            sheet.column_dimensions[sheet.cell(row=1, column=idx).column_letter].width = min(width, 48)
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def _pdf(table: dict) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=landscape(A4), title=f"FleetFlow {table.get('report')} report")
    styles = getSampleStyleSheet()
    story = [
        Paragraph(f"FleetFlow - {str(table.get('report')).replace('_', ' ').title()} Report", styles["Title"]),
        Paragraph(f"Period: {table.get('date_from')} to {table.get('date_to')}", styles["Normal"]),
        Spacer(1, 6 * mm),
    ]
    summary_data = [[str(k), str(v)] for k, v in (table.get("summary") or {}).items()]
    if summary_data:
        summary_table = Table(summary_data, colWidths=[70 * mm, 90 * mm])
        summary_table.setStyle(TableStyle([
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#cbd5e1")),
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f1f5f9")),
        ]))
        story += [summary_table, Spacer(1, 6 * mm)]
    columns = _columns(table)
    rows = table.get("rows", [])
    if columns and rows:
        data = [columns] + [[str(row.get(c, ""))[:38] for c in columns] for row in rows[:100]]
        pdf_table = Table(data, repeatRows=1)
        pdf_table.setStyle(TableStyle([
            ("FONTSIZE", (0, 0), (-1, -1), 7),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f2a4a")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#cbd5e1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ]))
        story.append(pdf_table)
        if len(rows) > 100:
            story.append(Paragraph(f"Showing 100 of {len(rows)} rows. Export CSV or XLSX for the full data set.", styles["Italic"]))
    doc.build(story)
    return buffer.getvalue()
