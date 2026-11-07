from datetime import date, datetime, timezone
from typing import Any, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Search(StrictModel):
    keyword: str = Field(default="", max_length=80)
    since: datetime | None = None
    until: datetime | None = None
    page: int = Field(default=1, ge=1, le=1000)

    @field_validator("since", "until")
    @classmethod
    def with_timezone(cls, value):
        if value and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value


ReasonCode = Literal["QUALITY", "UNWANTED", "WRONG_ITEM", "OTHER"]


class Intent(StrictModel):
    order_item_ref: str = Field(min_length=1, max_length=64)
    reason_code: ReasonCode
    reason: str = Field(min_length=1, max_length=200)


class Quote(StrictModel):
    variant_label: str | None = None
    category_ref: str | None = None
    policy_category: str | None = None
    policy_date: date | None = None
    return_window_days: int | None = Field(default=None, ge=0)
    order_ref: str
    order_item_ref: str
    title: str
    sku: str
    quantity: int = Field(gt=0)
    amount_cents: int = Field(ge=0)
    rule_version: str
    eligible: bool
    decision: str


class BusinessError(Exception):
    def __init__(self, code: str, message: str, next_step: str = "核对当前任务"):
        super().__init__(message)
        self.code = code
        self.next_step = next_step


class ToolError(StrictModel):
    code: str
    message: str
    retryable: bool
    next_step: str


class Result(StrictModel):
    ok: bool
    data: Any = None
    error: ToolError | None = None
    trace_id: UUID = Field(default_factory=uuid4)
    observed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
