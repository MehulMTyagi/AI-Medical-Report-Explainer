from lablens_api.services.lab_parser import parse_lab_results


def test_parse_common_lab_markers() -> None:
    text = """
    HbA1c 6.2 % Reference Range 4.0-5.6 High
    HDL Cholesterol 48 mg/dL Range 40-60
    Creatinine 0.9 mg/dL Reference Range 0.6-1.2
    """

    results = parse_lab_results(text)

    assert [result.display_name for result in results] == ["HbA1c", "HDL", "Creatinine"]
    assert results[0].status == "high"
    assert results[0].confidence_score > 0.8
    assert results[1].status == "normal"
    assert results[2].reference_range == "0.6-1.2"


def test_parse_marker_with_ocr_punctuation_artifact() -> None:
    text = "HbA‘1c 6.2 % Reference Range 4.0-5.6 High"

    results = parse_lab_results(text)

    assert len(results) == 1
    assert results[0].display_name == "HbA1c"
    assert results[0].value == "6.2"


def test_parse_additional_markers() -> None:
    text = """
    TSH 3.1 uIU/mL Range 0.4-4.0
    Vitamin D 22 ng/mL Range 30-100 Low
    Sodium 139 mmol/L Range 135-145
    """

    results = parse_lab_results(text)

    assert [result.display_name for result in results] == ["TSH", "Vitamin D", "Sodium"]
    assert results[1].status == "low"
