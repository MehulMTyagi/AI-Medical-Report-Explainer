import re
from dataclasses import dataclass

from lablens_api.services.explanation import build_explanation


@dataclass(frozen=True)
class ParsedLabResult:
    marker_name: str
    display_name: str
    value: str
    unit: str | None
    reference_range: str | None
    status: str
    confidence_score: float
    explanation: str
    doctor_questions: list[str]


MARKERS: dict[str, list[str]] = {
    "HbA1c": ["hba1c", "hb a1c", "glycated hemoglobin"],
    "HDL": ["hdl", "hdl cholesterol"],
    "LDL": ["ldl", "ldl cholesterol"],
    "SGPT": ["sgpt", "alt"],
    "SGOT": ["sgot", "ast"],
    "Creatinine": ["creatinine"],
    "Hemoglobin": ["hemoglobin", "haemoglobin", "hb"],
    "WBC": ["wbc", "white blood cell"],
    "Platelet": ["platelet", "platelet count"],
    "Triglycerides": ["triglycerides"],
    "Total Cholesterol": ["total cholesterol", "cholesterol total"],
    "RBC": ["rbc", "red blood cell"],
    "MCV": ["mcv", "mean corpuscular volume"],
    "MCH": ["mch", "mean corpuscular hemoglobin", "mean corpuscular haemoglobin"],
    "TSH": ["tsh", "thyroid stimulating hormone"],
    "Vitamin D": ["vitamin d", "25-oh vitamin d", "25 hydroxy vitamin d"],
    "Vitamin B12": ["vitamin b12", "b12"],
    "Urea": ["urea"],
    "BUN": ["bun", "blood urea nitrogen"],
    "Uric Acid": ["uric acid"],
    "Sodium": ["sodium", "na+"],
    "Potassium": ["potassium", "k+"],
    "Bilirubin": ["bilirubin", "total bilirubin"],
}

VALUE_RE = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)\s*([a-zA-Z/%]+(?:/[a-zA-Z]+)?)?")
RANGE_RE = re.compile(
    r"(?:(?:ref(?:erence)?\.?\s*range)|normal|range)?\s*[:\-]?\s*"
    r"(\d+(?:\.\d+)?)\s*(?:-|to|--|\u2013)\s*(\d+(?:\.\d+)?)",
    re.IGNORECASE,
)
LESS_THAN_RE = re.compile(r"(?:<|less than|below)\s*(\d+(?:\.\d+)?)", re.IGNORECASE)
GREATER_THAN_RE = re.compile(r"(?:>|greater than|above)\s*(\d+(?:\.\d+)?)", re.IGNORECASE)


def parse_lab_results(text: str) -> list[ParsedLabResult]:
    seen: set[str] = set()
    results: list[ParsedLabResult] = []

    for line in _candidate_lines(text):
        lowered = line.lower()
        for display_name, aliases in MARKERS.items():
            if display_name in seen:
                continue
            matched_alias = next((alias for alias in aliases if _contains_alias(lowered, alias)), None)
            if matched_alias:
                parsed = _parse_marker_line(display_name, line, matched_alias)
                if parsed:
                    seen.add(display_name)
                    results.append(parsed)
                break

    return results


def _candidate_lines(text: str) -> list[str]:
    lines = []
    for raw_line in text.splitlines():
        normalized_line = _normalize_ocr_artifacts(raw_line)
        line = " ".join(normalized_line.replace("|", " ").split())
        if len(line) >= 4:
            lines.append(line)
    return lines


def _normalize_ocr_artifacts(line: str) -> str:
    return (
        line.replace("\u2018", "")
        .replace("\u2019", "")
        .replace("`", "")
        .replace("\u00b4", "")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
    )


def _contains_alias(line: str, alias: str) -> bool:
    return re.search(rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])", line) is not None


def _parse_marker_line(display_name: str, line: str, matched_alias: str) -> ParsedLabResult | None:
    marker_alias_index = line.lower().find(display_name.lower())
    searchable = line[marker_alias_index + len(display_name) :] if marker_alias_index >= 0 else line
    value_match = VALUE_RE.search(searchable)
    if not value_match:
        value_match = VALUE_RE.search(line)
    if not value_match:
        return None

    value = value_match.group(1)
    unit = value_match.group(2)
    reference_range = _extract_reference_range(line)
    status = _classify_status(value, reference_range, line)
    confidence_score = _confidence_score(
        display_name=display_name,
        matched_alias=matched_alias,
        unit=unit,
        reference_range=reference_range,
        status=status,
    )
    explanation, doctor_questions = build_explanation(
        display_name,
        status,
        value=value,
        unit=unit,
        reference_range=reference_range,
    )
    return ParsedLabResult(
        marker_name=display_name.lower(),
        display_name=display_name,
        value=value,
        unit=unit,
        reference_range=reference_range,
        status=status,
        confidence_score=confidence_score,
        explanation=explanation,
        doctor_questions=doctor_questions,
    )


def _extract_reference_range(line: str) -> str | None:
    range_match = RANGE_RE.search(line)
    if range_match:
        return f"{range_match.group(1)}-{range_match.group(2)}"
    less_than = LESS_THAN_RE.search(line)
    if less_than:
        return f"<{less_than.group(1)}"
    greater_than = GREATER_THAN_RE.search(line)
    if greater_than:
        return f">{greater_than.group(1)}"
    return None


def _classify_status(value: str, reference_range: str | None, line: str) -> str:
    lowered = line.lower()
    if any(token in lowered for token in [" high", "above range", "abnormal high"]):
        return "high"
    if any(token in lowered for token in [" low", "below range", "abnormal low"]):
        return "low"
    if "normal" in lowered or "within range" in lowered:
        return "normal"
    if not reference_range:
        return "unknown"

    numeric_value = float(value)
    if reference_range.startswith("<"):
        return "normal" if numeric_value < float(reference_range[1:]) else "high"
    if reference_range.startswith(">"):
        return "normal" if numeric_value > float(reference_range[1:]) else "low"
    if "-" in reference_range:
        lower, upper = [float(part) for part in reference_range.split("-", 1)]
        if numeric_value < lower:
            return "low"
        if numeric_value > upper:
            return "high"
        return "normal"
    return "unknown"


def _confidence_score(
    *,
    display_name: str,
    matched_alias: str,
    unit: str | None,
    reference_range: str | None,
    status: str,
) -> float:
    score = 0.55
    if matched_alias == display_name.lower():
        score += 0.15
    if unit:
        score += 0.1
    if reference_range:
        score += 0.15
    if status != "unknown":
        score += 0.05
    return round(min(score, 0.98), 2)
