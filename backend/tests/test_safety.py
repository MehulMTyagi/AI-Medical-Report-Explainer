from lablens_api.services.safety import enforce_educational_safety


def test_safety_rewrites_diagnostic_language() -> None:
    text = "You have diabetes and should take this medicine."

    safe = enforce_educational_safety(text)

    assert "licensed medical professional" in safe
    assert "take this medicine" not in safe.lower()

