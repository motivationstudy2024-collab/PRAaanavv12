from typing import Any, Literal
from pydantic import BaseModel, Field


DisruptionType = Literal["teacher_absent", "room_unavailable", "lab_failure", "class_reschedule"]
ActionType = Literal["replace_teacher", "replace_room", "replace_both", "reschedule_slot", "cancel"]
ToneType = Literal["concise", "formal", "urgent"]


class ParsedDisruptionItem(BaseModel):
    disruption_type: DisruptionType
    faculty_id: int | None = None
    faculty_name: str | None = None
    room_id: int | None = None
    room_code: str | None = None
    room_name: str | None = None
    class_id: int | None = None
    class_code: str | None = None
    day_id: int = 1
    day_name: str = "Monday"
    slot_ids: list[int] = Field(default_factory=list)
    time_description: str = "Full day"
    reason: str = "Unplanned disruption"
    severity: Literal["low", "medium", "high", "critical"] = "high"
    confidence: float = Field(default=0.9, ge=0.0, le=1.0)
    notes: str = ""


class AnalyzeRequest(BaseModel):
    text: str = Field(..., min_length=3, max_length=1000)
    tone: ToneType = "concise"
    default_day_id: int = Field(default=1, ge=1, le=5)


class CandidateOption(BaseModel):
    candidate_id: str
    action: ActionType
    new_day_id: int
    new_day_name: str
    new_slot_id: int
    new_slot_label: str
    new_slot_display: str
    new_faculty_id: int
    new_faculty_name: str
    new_faculty_initials: str
    new_faculty_color: str
    new_room_id: int
    new_room_code: str
    new_room_name: str
    new_room_type: str
    new_room_capacity: int
    score: float
    checks: dict[str, bool]
    reasons: list[str]
    warnings: list[str] = Field(default_factory=list)
    summary_label: str


class EntryDecision(BaseModel):
    entry_id: int
    action: ActionType
    new_day_id: int
    new_slot_id: int
    new_faculty_id: int
    new_room_id: int
    score: float = 0.0
    reasons: list[str] = Field(default_factory=list)


class ApplyDisruptionRequest(BaseModel):
    raw_text: str = Field(..., min_length=3, max_length=1000)
    parser_mode: Literal["gemini", "fallback"] = "fallback"
    parsed_items: list[ParsedDisruptionItem]
    decisions: list[EntryDecision]
    tone: ToneType = "concise"


class RegenerateAnnouncementRequest(BaseModel):
    announcement_id: int | None = None
    disruption_id: int | None = None
    tone: ToneType = "concise"


class CustomVerifyRequest(BaseModel):
    entry_id: int
    new_day_id: int
    new_slot_id: int
    new_faculty_id: int
    new_room_id: int
    extra_constraints: list[dict[str, Any]] = Field(default_factory=list)


class ConflictIssue(BaseModel):
    rule_code: str
    rule_name: str
    severity: Literal["hard", "warning"]
    description: str
    entry_ids: list[int]
    day_name: str | None = None
    slot_label: str | None = None


class VerificationReport(BaseModel):
    is_valid: bool
    total_entries_checked: int
    hard_conflicts_count: int
    warnings_count: int
    rules_checked: list[dict[str, Any]]
    conflicts: list[ConflictIssue]
    warnings: list[ConflictIssue]
