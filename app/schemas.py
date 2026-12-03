from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


# Length caps mirror the DB column sizes in models.py. Without them an oversized
# value reaches Postgres and fails as an opaque 500; with them the client gets a
# clear 422. raw_sms is TEXT in the DB but capped too, so nobody can store
# megabytes per row (real bank SMS are well under 1000 chars).
class ExpenseBase(BaseModel):
    merchant: str = Field(max_length=255)
    amount: float
    date: datetime
    # raw_sms / upi_id stay optional for back-compat, but the privacy-respecting
    # app no longer sends them — it parses on-device and uploads only the cleaned
    # transaction plus raw_sms_hash (a one-way dedupe token, never the text).
    raw_sms: str = Field(default="", max_length=2000)
    raw_sms_hash: str | None = Field(default=None, max_length=64)
    upi_id: str | None = Field(default=None, max_length=255)
    is_labeled: bool = True
    category: str | None = Field(default=None, max_length=100)
    method: str = Field(default="upi", max_length=20)  # upi | card
    direction: str = Field(default="debit", max_length=10)  # debit = money out, credit = money in (income)
    # How it entered Klaro: manual | sms | email | upi | aa. Optional on create
    # (the server infers it from raw_sms for older app builds); always returned.
    source: str | None = Field(default=None, max_length=20)
    # Budget scoping (returned to clients). Whether this spend counts toward the
    # monthly budget, and whether it's a large/fee-like capture awaiting the user's
    # include/exclude decision. On create these are ignored — the server decides via
    # the ingestion heuristic; the client sets them later through PATCH.
    in_budget: bool = True
    budget_review: bool = False


class ExpenseCreate(ExpenseBase):
    pass


class ExpenseUpdate(BaseModel):
    """Partial update — labeling an unknown merchant, or deciding a budget review
    (set in_budget to the user's choice and clear budget_review)."""
    merchant: str | None = Field(default=None, max_length=255)
    category: str | None = Field(default=None, max_length=100)
    is_labeled: bool | None = None
    in_budget: bool | None = None
    budget_review: bool | None = None


class ExpenseOut(ExpenseBase):
    model_config = ConfigDict(from_attributes=True)
    id: int


class BudgetIn(BaseModel):
    amount: float = Field(gt=0)


class BudgetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    category: str  # a category name, or "overall" for the whole month
    amount: float
