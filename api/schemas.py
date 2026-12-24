"""Query and response schemas for the UC-4 OpenAPI document."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, StringConstraints

Identifier = Annotated[int, Field(gt=0, lt=2**63)]
NonBlank = Annotated[str, StringConstraints(pattern=r"\S")]


class SnapshotQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dataset_id: NonBlank | None = Field(None, description="Версия снимка. По умолчанию UC4_DATASET_ID.")


class ReleaseQuery(SnapshotQuery):
    project_id: Identifier | None = Field(None, description="ID проекта GitLab.")


class ReportQuery(ReleaseQuery):
    group_id: Identifier | None = Field(None, description="Группа с потомками, без project_id.")
    release_tag: NonBlank | None = Field(None, description="Тег одного проекта без периода.")
    start: str | None = Field(None, description="Начало включительно, ISO 8601 с часовым поясом.")
    end: str | None = Field(None, description="Конец исключительно, ISO 8601 с часовым поясом.")


class ExportQuery(ReportQuery):
    format: Literal["csv", "json"] = Field("csv", description="Таблица файлов или весь отчёт.")


class Project(BaseModel):
    project_id: int
    name: str
    group_id: int | None


class Group(BaseModel):
    group_id: int
    name: str
    parent_id: int | None


class Release(BaseModel):
    project_id: int
    tag: str
    released_at: str | None
    membership_known: bool


class Projects(BaseModel):
    dataset_id: str
    projects: list[Project]
    groups: list[Group]


class Releases(BaseModel):
    dataset_id: str
    releases: list[Release]


class Filters(BaseModel):
    project_id: int | None
    group_id: int | None
    release_tag: str | None
    start: str | None
    end: str | None


class Meta(BaseModel):
    dataset_id: str
    captured_at: str
    contract_version: str
    labels_version: str
    metric_version: str
    simulated: bool
    filters: Filters
    status: Literal["ok", "empty", "partial"]


class WarningInfo(BaseModel):
    code: str
    message: str
    project_id: int | None
    mr_id: int | None
    path: str | None


class Summary(BaseModel):
    total_changes: int
    ai_changes: int
    human_changes: int
    unknown_changes: int
    ai_percentage: FiniteFloat | None
    human_percentage: FiniteFloat | None
    unknown_percentage: FiniteFloat | None
    total_mr: int
    incomplete_mr: int
    incomplete_files: int


class Agent(BaseModel):
    author_id: int
    name: str
    changes: int
    share_of_total: FiniteFloat | None
    total_mr: int


class ProjectSummary(BaseModel):
    project_id: int
    name: str
    summary: Summary


class GroupSummary(BaseModel):
    group_id: int
    name: str
    summary: Summary


class ReleaseSummary(BaseModel):
    project_id: int
    tag: str
    summary: Summary


class Day(BaseModel):
    date: str
    ai_changes: int
    human_changes: int
    unknown_changes: int
    ai_percentage: FiniteFloat | None


class MergeRequest(BaseModel):
    project_id: int
    mr_id: int
    author_id: int | None
    created_at: str | None
    merged_at: str | None
    web_url: str | None
    category: Literal["ai", "human", "unknown"]
    label_source: str | None
    changes: int | None
    complete: bool
    release_tags: list[str]


class File(BaseModel):
    project_id: int
    mr_id: int
    path: str
    additions: int | None
    deletions: int | None
    complete: bool


class ReportSection(BaseModel):
    meta: Meta
    warnings: list[WarningInfo]


class SummarySection(ReportSection):
    summary: Summary


class AgentsSection(ReportSection):
    agents: list[Agent]


class ProjectsSection(ReportSection):
    projects: list[ProjectSummary]
    groups: list[GroupSummary]


class DetailsSection(ReportSection):
    merge_requests: list[MergeRequest]
    files: list[File]


class Report(SummarySection, AgentsSection, ProjectsSection, DetailsSection):
    releases: list[ReleaseSummary]
    timeline: list[Day]


class Error(BaseModel):
    detail: str
