import json
from dataclasses import dataclass

from lablens_api.core.config import settings
from lablens_api.services.safety import enforce_educational_safety


@dataclass(frozen=True)
class ExplanationResult:
    explanation: str
    doctor_questions: list[str]


MARKER_EXPLANATIONS: dict[str, str] = {
    "hba1c": "HbA1c reflects average blood sugar levels over the last 2 to 3 months.",
    "hdl": "HDL is often called good cholesterol because it helps carry cholesterol away from arteries.",
    "ldl": "LDL is often called bad cholesterol because higher levels can be linked with plaque buildup risk.",
    "sgpt": "SGPT, also called ALT, is an enzyme commonly checked to understand liver cell irritation.",
    "alt": "ALT is an enzyme commonly checked to understand liver cell irritation.",
    "sgot": "SGOT, also called AST, is an enzyme used in liver and muscle-related assessment.",
    "ast": "AST is an enzyme used in liver and muscle-related assessment.",
    "creatinine": "Creatinine is a waste product doctors use as one input when assessing kidney filtration.",
    "hemoglobin": "Hemoglobin is the oxygen-carrying protein inside red blood cells.",
    "wbc": "WBC count measures white blood cells, which are involved in immune response.",
    "platelet": "Platelets help blood clot and are interpreted with other blood count findings.",
    "triglycerides": "Triglycerides are a type of fat in the blood, often reviewed with cholesterol markers.",
    "total cholesterol": "Total cholesterol is a combined cholesterol measure reviewed with HDL, LDL, and triglycerides.",
    "rbc": "RBC count measures red blood cells, which help carry oxygen through the body.",
    "mcv": "MCV describes the average size of red blood cells.",
    "mch": "MCH estimates the average amount of hemoglobin in each red blood cell.",
    "tsh": "TSH is commonly reviewed when doctors assess thyroid function.",
    "vitamin d": "Vitamin D is reviewed for bone, muscle, and general health context.",
    "vitamin b12": "Vitamin B12 is important for nerve function and red blood cell production.",
    "urea": "Urea is a waste product often reviewed with kidney-related markers.",
    "bun": "BUN is a blood urea nitrogen marker often reviewed with kidney and hydration context.",
    "uric acid": "Uric acid is a waste product sometimes reviewed with joint, kidney, or metabolic context.",
    "sodium": "Sodium is an electrolyte important for fluid balance and nerve and muscle function.",
    "potassium": "Potassium is an electrolyte important for heart, nerve, and muscle function.",
    "bilirubin": "Bilirubin is a pigment commonly reviewed with liver and bile flow markers.",
}


DEFAULT_EXPLANATION = (
    "This marker is part of a lab report and should be interpreted with the printed reference "
    "range, symptoms, medical history, age, sex, and medicines."
)


def build_explanation(
    marker_name: str,
    status: str,
    *,
    value: str | None = None,
    unit: str | None = None,
    reference_range: str | None = None,
) -> tuple[str, list[str]]:
    if settings.ai_provider == "openai" and settings.openai_api_key:
        ai_result = _try_openai_explanation(
            marker_name=marker_name,
            status=status,
            value=value,
            unit=unit,
            reference_range=reference_range,
        )
        if ai_result:
            return ai_result.explanation, ai_result.doctor_questions
    local_result = _build_local_explanation(marker_name, status)
    return local_result.explanation, local_result.doctor_questions


def _build_local_explanation(marker_name: str, status: str) -> ExplanationResult:
    key = marker_name.lower()
    base = MARKER_EXPLANATIONS.get(key, DEFAULT_EXPLANATION)
    status_sentence = _status_sentence(status)
    explanation = enforce_educational_safety(f"{base} {status_sentence}")
    questions = [
        f"What does my {marker_name} result mean in the context of my health history?",
        "Do I need to repeat this test or add any follow-up tests?",
        "Could medicines, diet, recent illness, or exercise affect this result?",
    ]
    return ExplanationResult(explanation=explanation, doctor_questions=questions)


def _try_openai_explanation(
    *,
    marker_name: str,
    status: str,
    value: str | None,
    unit: str | None,
    reference_range: str | None,
) -> ExplanationResult | None:
    try:
        from openai import OpenAI
    except ImportError:
        return None

    client = OpenAI(api_key=settings.openai_api_key)
    prompt = {
        "marker_name": marker_name,
        "value": value,
        "unit": unit,
        "reference_range": reference_range,
        "status": status,
        "rules": [
            "Educational only.",
            "Do not diagnose.",
            "Do not prescribe medicine.",
            "Do not give treatment instructions.",
            "Use the report reference range as context, not as a diagnosis.",
        ],
    }

    try:
        response = client.responses.create(
            model=settings.openai_model,
            input=[
                {
                    "role": "system",
                    "content": (
                        "You explain lab report markers for patient education only. "
                        "Return concise JSON. Never diagnose, prescribe, or claim certainty."
                    ),
                },
                {"role": "user", "content": json.dumps(prompt)},
            ],
            text={
                "format": {
                    "type": "json_schema",
                    "name": "lab_marker_education",
                    "schema": {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "explanation": {"type": "string"},
                            "doctor_questions": {
                                "type": "array",
                                "items": {"type": "string"},
                                "minItems": 2,
                                "maxItems": 4,
                            },
                        },
                        "required": ["explanation", "doctor_questions"],
                    },
                    "strict": True,
                }
            },
        )
        data = json.loads(response.output_text)
        explanation = enforce_educational_safety(str(data["explanation"]))
        questions = [enforce_educational_safety(str(item)) for item in data["doctor_questions"]]
        return ExplanationResult(explanation=explanation, doctor_questions=questions)
    except Exception:
        return None


def summarize_trend(marker_name: str, values: list[float]) -> str:
    if len(values) < 2:
        return f"Not enough previous {marker_name} results are available for a trend."
    first = values[0]
    last = values[-1]
    if last > first:
        direction = "increased"
    elif last < first:
        direction = "decreased"
    else:
        direction = "stayed about the same"
    return enforce_educational_safety(
        f"Your recorded {marker_name} values have {direction} across stored reports. "
        "Discuss the trend with a doctor, because lab trends depend on context and reference ranges."
    )


def _status_sentence(status: str) -> str:
    normalized = status.lower()
    if normalized == "high":
        return "This appears above the reference range found in the report."
    if normalized == "low":
        return "This appears below the reference range found in the report."
    if normalized == "normal":
        return "This appears within the reference range found in the report."
    return "The report did not provide enough structured information to classify this clearly."
