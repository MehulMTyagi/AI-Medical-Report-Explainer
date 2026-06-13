from datetime import datetime

from pydantic import BaseModel


class LabResultResponse(BaseModel):
    id: str
    marker_name: str
    display_name: str
    value: str
    unit: str | None
    reference_range: str | None
    status: str
    explanation: str
    doctor_questions: list[str]


class ReportListItem(BaseModel):
    id: str
    original_filename: str
    status: str
    report_date: str | None
    lab_name: str | None
    created_at: datetime
    result_count: int


class ReportDetailResponse(ReportListItem):
    lab_results: list[LabResultResponse]
    safety_notice: str


class TrendPoint(BaseModel):
    report_id: str
    report_date: str | None
    created_at: datetime
    value: str
    unit: str | None
    status: str


class TrendResponse(BaseModel):
    marker_name: str
    points: list[TrendPoint]
    summary: str

