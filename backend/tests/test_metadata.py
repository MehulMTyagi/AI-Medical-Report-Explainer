from lablens_api.services.metadata import extract_report_metadata


def test_extract_report_metadata() -> None:
    text = """
    Lab: City Diagnostics
    Patient: Example Person
    Report Date: 12/06/2026
    HbA1c 6.2 % Reference Range 4.0-5.6 High
    """

    metadata = extract_report_metadata(text)

    assert metadata.lab_name == "City Diagnostics"
    assert metadata.report_date == "12/06/2026"

