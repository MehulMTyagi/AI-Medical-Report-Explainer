import json

from lablens_api.db.models import LabResult, Report
from lablens_api.services.report_summary import build_report_summary, render_summary_pdf


def test_build_report_summary_counts_marker_statuses() -> None:
    report = Report(
        id="report-1",
        user_id="user-1",
        original_filename="report.pdf",
        content_type="application/pdf",
        storage_key="key",
        encrypted_extracted_text="encrypted",
        lab_name="City Diagnostics",
        report_date="12/06/2026",
    )
    report.lab_results = [
        LabResult(
            id="result-1",
            report_id="report-1",
            marker_name="hba1c",
            display_name="HbA1c",
            value="6.2",
            unit="%",
            reference_range="4.0-5.6",
            status="high",
            explanation="HbA1c reflects average blood sugar.",
            doctor_questions=json.dumps(["Question one?", "Question two?"]),
        ),
        LabResult(
            id="result-2",
            report_id="report-1",
            marker_name="hdl",
            display_name="HDL",
            value="48",
            unit="mg/dL",
            reference_range="40-60",
            status="normal",
            explanation="HDL is reviewed with cholesterol markers.",
            doctor_questions=json.dumps(["Question two?", "Question three?"]),
        ),
    ]

    summary = build_report_summary(report)
    pdf = render_summary_pdf(summary)

    assert summary.total_markers == 2
    assert summary.abnormal_markers == 1
    assert summary.normal_markers == 1
    assert summary.doctor_questions == ["Question one?", "Question two?", "Question three?"]
    assert pdf.startswith(b"%PDF")

