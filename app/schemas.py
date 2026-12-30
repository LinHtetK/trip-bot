"""Pydantic models (validation) and the strict JSON schema sent to the LLM."""
from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

MAX_MMK = 100_000_000_000


class Category(str, Enum):
    fuel = "fuel"
    toll_gate = "toll_gate"
    checkpoint_fee = "checkpoint_fee"
    vehicle_maint = "vehicle_maint"
    stock_purchase = "stock_purchase"
    revenue = "revenue"
    other = "other"


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ParsedEntry(Strict):
    category: Category
    amount_mmk: Optional[int] = Field(None, gt=0, le=MAX_MMK)
    quantity: Optional[float] = Field(None, gt=0, le=1_000_000)
    unit_price_mmk: Optional[int] = Field(None, gt=0, le=MAX_MMK)
    note: str = Field(max_length=200)
    confidence: float = Field(ge=0, le=1)


class Query(Strict):
    metric: Literal["summary", "total_expense", "total_revenue", "net_profit", "list_entries"]
    categories: list[Category] = []
    scope: Literal["active_trip", "named_trip", "all_trips"] = "active_trip"
    trip_name: Optional[str] = Field(None, max_length=80)
    period: Literal["all", "today", "yesterday"] = "all"


class ParseResult(Strict):
    intent: Literal["log", "question", "other"]
    entries: list[ParsedEntry] = Field(default_factory=list, max_length=30)
    query: Optional[Query] = None


def _obj(props: dict) -> dict:
    return {"type": "object", "properties": props, "required": list(props),
            "additionalProperties": False}


def _nullable(s: dict) -> dict:
    return {"anyOf": [s, {"type": "null"}]}


_CATS = {"type": "string", "enum": [c.value for c in Category]}

LLM_SCHEMA = _obj({
    "intent": {"type": "string", "enum": ["log", "question", "other"]},
    "entries": {"type": "array", "items": _obj({
        "category": _CATS,
        "amount_mmk": _nullable({"type": "integer"}),
        "quantity": _nullable({"type": "number"}),
        "unit_price_mmk": _nullable({"type": "integer"}),
        "note": {"type": "string"},
        "confidence": {"type": "number"},
    })},
    "query": _nullable(_obj({
        "metric": {"type": "string", "enum": ["summary", "total_expense", "total_revenue",
                                              "net_profit", "list_entries"]},
        "categories": {"type": "array", "items": _CATS},
        "scope": {"type": "string", "enum": ["active_trip", "named_trip", "all_trips"]},
        "trip_name": _nullable({"type": "string"}),
        "period": {"type": "string", "enum": ["all", "today", "yesterday"]},
    })),
})
