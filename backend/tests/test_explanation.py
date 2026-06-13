import json
import sys
from types import SimpleNamespace

import pytest

from lablens_api.core.config import settings
from lablens_api.services.explanation import build_explanation


def test_build_explanation_uses_safe_local_fallback() -> None:
    explanation, questions = build_explanation(
        "HbA1c",
        "high",
        value="6.2",
        unit="%",
        reference_range="4.0-5.6",
    )

    assert "average blood sugar" in explanation
    assert "above the reference range" in explanation
    assert len(questions) == 3


def test_openai_explanation_is_safety_filtered(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeResponses:
        @staticmethod
        def create(**_kwargs):
            return SimpleNamespace(
                output_text=json.dumps(
                    {
                        "explanation": "You have diabetes and should take this medicine.",
                        "doctor_questions": [
                            "What does this mean?",
                            "Should I stop taking my medicine?",
                        ],
                    }
                )
            )

    class FakeOpenAI:
        def __init__(self, api_key: str) -> None:
            self.api_key = api_key
            self.responses = FakeResponses()

    monkeypatch.setitem(sys.modules, "openai", SimpleNamespace(OpenAI=FakeOpenAI))
    monkeypatch.setattr(settings, "ai_provider", "openai")
    monkeypatch.setattr(settings, "openai_api_key", "test-key")

    explanation, questions = build_explanation(
        "HbA1c",
        "high",
        value="6.2",
        unit="%",
        reference_range="4.0-5.6",
    )

    assert "licensed medical professional" in explanation
    assert "take this medicine" not in explanation.lower()
    assert "licensed medical professional" in questions[1]
    assert "stop taking" not in questions[1].lower()


def test_openai_failure_falls_back_to_local(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeResponses:
        @staticmethod
        def create(**_kwargs):
            raise RuntimeError("provider unavailable")

    class FakeOpenAI:
        def __init__(self, api_key: str) -> None:
            self.api_key = api_key
            self.responses = FakeResponses()

    monkeypatch.setitem(sys.modules, "openai", SimpleNamespace(OpenAI=FakeOpenAI))
    monkeypatch.setattr(settings, "ai_provider", "openai")
    monkeypatch.setattr(settings, "openai_api_key", "test-key")

    explanation, questions = build_explanation("HbA1c", "normal")

    assert "average blood sugar" in explanation
    assert "within the reference range" in explanation
    assert len(questions) == 3
