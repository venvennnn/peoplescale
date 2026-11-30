"""SQLModel tables. Phone numbers are stored only as a hash and are never
selected by an API response.
"""

from typing import Optional

from sqlmodel import Field, SQLModel


class Block(SQLModel, table=True):
    id: str = Field(primary_key=True)
    name: str
    polygon_json: str


class Depot(SQLModel, table=True):
    id: str = Field(primary_key=True)
    code: str
    name: str
    block_id: str
    x: float
    y: float


class Unit(SQLModel, table=True):
    id: str = Field(primary_key=True)
    code: str
    name: str
    type: str
    scheme: str
    block_id: str
    depot_id: Optional[str] = None
    x: float
    y: float


class Household(SQLModel, table=True):
    id: str = Field(primary_key=True)
    unit_id: str
    number: int
    phone_hash: str
    language: str
    card_type: Optional[str] = None
    members: Optional[int] = None
    logged_qty: Optional[float] = None
    scheme: str


class Call(SQLModel, table=True):
    id: str = Field(primary_key=True)
    household_id: str
    unit_id: str
    status: str
    step: str
    cycle: str
    language: str
    followup_used: bool = False
    transcript: Optional[str] = None
    extraction_json: Optional[str] = None
    entitled: Optional[float] = None
    logged: Optional[float] = None
    received_lo: Optional[float] = None
    received_hi: Optional[float] = None
    shortfall_lo: Optional[float] = None
    shortfall_hi: Optional[float] = None
    short_changed: Optional[bool] = None
    excuse: Optional[str] = None
    created_at: str


class RRResponse(SQLModel, table=True):
    """A randomised-response bit. No household id, on purpose."""

    __tablename__ = "rr_response"

    id: str = Field(primary_key=True)
    unit_id: str
    block_id: str
    answer: str
    created_at: str
