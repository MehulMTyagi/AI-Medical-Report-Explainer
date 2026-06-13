import re
from dataclasses import dataclass


@dataclass(frozen=True)
class ReportMetadata:
    report_date: str | None
    lab_name: str | None


DATE_PATTERNS = [
    re.compile(r"\b(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b"),
    re.compile(
        r"\b(\d{1,2}\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*"
        r"\s+\d{2,4})\b",
        re.IGNORECASE,
    ),
]

LAB_PATTERNS = [
    re.compile(r"\b(?:lab|laboratory|diagnostics?)\s*[:\-]\s*(.+)", re.IGNORECASE),
    re.compile(r"\b([A-Z][A-Za-z&.\s]{2,80}(?:Lab|Labs|Laboratory|Diagnostics))\b"),
]


def extract_report_metadata(text: str) -> ReportMetadata:
    return ReportMetadata(report_date=_find_report_date(text), lab_name=_find_lab_name(text))


def _find_report_date(text: str) -> str | None:
    date_lines = [
        line
        for line in text.splitlines()
        if re.search(r"\b(report|collected|collection|date|sample)\b", line, re.IGNORECASE)
    ]
    candidates = date_lines or text.splitlines()
    for line in candidates:
        for pattern in DATE_PATTERNS:
            match = pattern.search(line)
            if match:
                return match.group(1).strip()
    return None


def _find_lab_name(text: str) -> str | None:
    for line in text.splitlines()[:12]:
        cleaned = " ".join(line.split())
        if not cleaned:
            continue
        for pattern in LAB_PATTERNS:
            match = pattern.search(cleaned)
            if match:
                return _clean_lab_name(match.group(1))
    return None


def _clean_lab_name(value: str) -> str:
    cleaned = value.strip(" :-|")
    return cleaned[:160]
