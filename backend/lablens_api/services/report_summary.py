import json
import textwrap

import fitz

from lablens_api.db.models import Report
from lablens_api.schemas.reports import ReportSummaryMarker, ReportSummaryResponse
from lablens_api.services.safety import SAFETY_NOTICE


def build_report_summary(report: Report) -> ReportSummaryResponse:
    markers = [
        ReportSummaryMarker(
            display_name=result.display_name,
            value=result.value,
            unit=result.unit,
            status=result.status,
            explanation=result.explanation,
        )
        for result in report.lab_results
    ]
    all_questions: list[str] = []
    seen_questions: set[str] = set()
    for result in report.lab_results:
        for question in json.loads(result.doctor_questions):
            if question not in seen_questions:
                seen_questions.add(question)
                all_questions.append(question)

    abnormal_count = sum(1 for marker in markers if marker.status in {"high", "low"})
    normal_count = sum(1 for marker in markers if marker.status == "normal")
    unknown_count = len(markers) - abnormal_count - normal_count

    return ReportSummaryResponse(
        report_id=report.id,
        lab_name=report.lab_name,
        report_date=report.report_date,
        total_markers=len(markers),
        abnormal_markers=abnormal_count,
        normal_markers=normal_count,
        unknown_markers=unknown_count,
        markers=markers,
        doctor_questions=all_questions[:8],
        safety_notice=SAFETY_NOTICE,
    )


def render_summary_pdf(summary: ReportSummaryResponse) -> bytes:
    document = fitz.open()
    page = document.new_page(width=595, height=842)
    y = 54

    def write_line(text: str, *, size: int = 11, bold: bool = False, gap: int = 16) -> None:
        nonlocal page, y
        fontname = "Helvetica-Bold" if bold else "Helvetica"
        for line in _wrap_text(text, width=88 if size <= 11 else 64):
            if y > 790:
                page = document.new_page(width=595, height=842)
                y = 54
            page.insert_text((54, y), line, fontsize=size, fontname=fontname)
            y += gap

    write_line("LabLens AI Patient-Friendly Report Summary", size=16, bold=True, gap=22)
    write_line(f"Lab: {summary.lab_name or 'Unknown'}")
    write_line(f"Report date: {summary.report_date or 'Unknown'}")
    write_line(
        "Markers: "
        f"{summary.total_markers} total, "
        f"{summary.abnormal_markers} abnormal, "
        f"{summary.normal_markers} normal, "
        f"{summary.unknown_markers} unknown"
    )
    y += 8

    write_line("Marker explanations", size=13, bold=True, gap=20)
    for marker in summary.markers:
        unit = f" {marker.unit}" if marker.unit else ""
        write_line(
            f"- {marker.display_name}: {marker.value}{unit} ({marker.status}). "
            f"{marker.explanation}"
        )

    y += 8
    write_line("Questions to ask your doctor", size=13, bold=True, gap=20)
    for question in summary.doctor_questions:
        write_line(f"- {question}")

    y += 8
    write_line("Important safety notice", size=13, bold=True, gap=20)
    write_line(summary.safety_notice)

    pdf_bytes = document.tobytes()
    document.close()
    return pdf_bytes


def _wrap_text(text: str, width: int) -> list[str]:
    return textwrap.wrap(text, width=width, break_long_words=False) or [""]
