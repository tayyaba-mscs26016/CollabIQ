"""Request bodies (validated by pydantic)."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

EMAIL = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
DATE = r"^\d{4}-\d{2}-\d{2}$"


class RegisterIn(BaseModel):
    email: str = Field(pattern=EMAIL, max_length=160)
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=80)
    role: Literal["student", "teacher"] = "student"


class LoginIn(BaseModel):
    email: str = Field(max_length=160)
    password: str = Field(max_length=128)


class ProfileIn(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=80)


class ProjectIn(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    course: str | None = Field(default=None, max_length=80)
    description: str | None = Field(default=None, max_length=3000)
    start_date: str | None = Field(default=None, pattern=DATE)
    deadline: str | None = Field(default=None, pattern=DATE)


class ProjectPatch(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=120)
    course: str | None = Field(default=None, max_length=80)
    description: str | None = Field(default=None, max_length=3000)
    start_date: str | None = Field(default=None, pattern=DATE)
    deadline: str | None = Field(default=None, pattern=DATE)


class JoinIn(BaseModel):
    code: str = Field(min_length=4, max_length=20)


class MemberIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: str | None = Field(default=None, max_length=160)
    aliases: list[str] = Field(default_factory=list, max_length=10)
    skills: list[str] = Field(default_factory=list, max_length=12)
    role_in_team: str | None = Field(default=None, max_length=60)


class MessageIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class VoiceIn(BaseModel):
    audio_b64: str = Field(min_length=10, max_length=12_000_000)   # 16 kHz mono WAV, max ~2.5 min
    mime: str = "audio/wav"
    duration_s: float = Field(default=0, ge=0, le=180)
    browser_text: str = Field(default="", max_length=4000)       # live Web Speech transcript (fallback)
    language: str = "en"


class TaskIn(BaseModel):
    title: str = Field(min_length=2, max_length=140)
    description: str | None = Field(default=None, max_length=2000)
    assignee_id: int | None = None
    due_date: str | None = Field(default=None, pattern=DATE)
    status: Literal["todo", "doing", "done"] = "todo"
    milestone_id: int | None = None


class TaskPatch(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=140)
    description: str | None = Field(default=None, max_length=2000)
    assignee_id: int | None = None
    due_date: str | None = Field(default=None, pattern=DATE)
    status: Literal["todo", "doing", "done"] | None = None
    clear_due: bool = False


class SuggestionIn(BaseModel):
    action: Literal["accept", "dismiss"]
    title: str | None = Field(default=None, max_length=140)
    assignee_id: int | None = None
    due_date: str | None = Field(default=None, pattern=DATE)


class FileIn(BaseModel):
    filename: str = Field(min_length=1, max_length=200)
    content_b64: str
    milestone_id: int | None = None
    note: str | None = Field(default=None, max_length=500)

    @field_validator("filename")
    @classmethod
    def no_path(cls, v: str) -> str:
        return v.replace("\\", "/").split("/")[-1]


class GitTextIn(BaseModel):
    text: str = Field(min_length=10, max_length=8_000_000)


class GitFolderIn(BaseModel):
    path: str = Field(min_length=2, max_length=400)


class IdentityIn(BaseModel):
    mapping: dict[str, int | None]


class MilestoneIn(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    due_date: str | None = Field(default=None, pattern=DATE)
    component_key: str | None = Field(default=None, max_length=30)


class ReviewIn(BaseModel):
    marks: float | None = Field(default=None, ge=0, le=1000)
    feedback: str | None = Field(default=None, max_length=2000)


class RubricItem(BaseModel):
    key: str = Field(min_length=1, max_length=30, pattern=r"^[a-z0-9_]+$")
    label: str = Field(min_length=1, max_length=60)
    max: float = Field(gt=0, le=1000)
    type: Literal["team", "viva", "contribution", "individual"]


class GradingIn(BaseModel):
    rubric: list[RubricItem] | None = Field(default=None, max_length=12)
    team_marks: dict[str, float | None] | None = None
    overrides: dict[str, float | None] | None = None


class VivaStartIn(BaseModel):
    member_id: int
    mode: Literal["practice", "official"] = "practice"
    language: Literal["en", "ur"] = "en"
    num_questions: int = Field(default=5, ge=3, le=10)


class AnswerIn(BaseModel):
    turn_id: int
    answer: str = Field(default="", max_length=6000)
    metrics: dict = Field(default_factory=dict)


class TeacherQuestionIn(BaseModel):
    question: str = Field(min_length=5, max_length=600)


class TeacherScoreIn(BaseModel):
    turn_id: int
    score: float = Field(ge=0, le=10)


class VivaFinishIn(BaseModel):
    teacher_marks: float | None = Field(default=None, ge=0, le=100)
    teacher_comment: str | None = Field(default=None, max_length=2000)


class ChatTurn(BaseModel):
    role: Literal["user", "model"]
    text: str = Field(max_length=4000)


class CopilotIn(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    history: list[ChatTurn] = Field(default_factory=list, max_length=20)


class PlanTask(BaseModel):
    title: str = Field(min_length=2, max_length=140)
    assignee_id: int | None = None
    due_date: str | None = Field(default=None, pattern=DATE)


class PlanIn(BaseModel):
    description: str | None = Field(default=None, max_length=3000)
    apply: bool = False
    tasks: list[PlanTask] | None = Field(default=None, max_length=20)


class MeetingIn(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    held_at: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}")   # local date-time, e.g. 2026-12-05T16:00
    duration_min: int = Field(default=30, ge=5, le=480)
    agenda: str = Field(default="", max_length=2000)
    notes: str = Field(default="", max_length=20000)
    attendees: list[int] = Field(default_factory=list, max_length=50)


class MeetingPatch(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=120)
    held_at: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}")
    duration_min: int | None = Field(default=None, ge=5, le=480)
    agenda: str | None = Field(default=None, max_length=2000)
    notes: str | None = Field(default=None, max_length=20000)
    attendees: list[int] | None = Field(default=None, max_length=50)


class ActionAcceptIn(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=200)
    assignee_id: int | None = None
    due_date: str | None = Field(default=None, pattern=DATE)


class AudioIn(BaseModel):
    audio_b64: str = Field(min_length=10, max_length=12_000_000)
    mime: str = "audio/wav"


class ReadIn(BaseModel):
    keys: list[str] = Field(default_factory=list, max_length=500)
    all: bool = False
