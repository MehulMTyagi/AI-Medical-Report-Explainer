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
    confidence_score: float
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
    processing_error: str | None = None


class ReportDetailResponse(ReportListItem):
    lab_results: list[LabResultResponse]
    safety_notice: str


class ReportStatusResponse(BaseModel):
    id: str
    status: str
    processing_error: str | None
    result_count: int


class ReportSummaryMarker(BaseModel):
    display_name: str
    value: str
    unit: str | None
    status: str
    explanation: str


class ReportSummaryResponse(BaseModel):
    report_id: str
    lab_name: str | None
    report_date: str | None
    total_markers: int
    abnormal_markers: int
    normal_markers: int
    unknown_markers: int
    markers: list[ReportSummaryMarker]
    doctor_questions: list[str]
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


class MarkerTrendResponse(TrendResponse):
    display_name: str


class AllTrendsResponse(BaseModel):
    markers: list[MarkerTrendResponse]
