"""Pydantic schemas for request validation and typed API responses."""

from typing import List, Optional
from pydantic import BaseModel, Field


class ParityRequest(BaseModel):
    non_pwd_rate: float = Field(..., ge=0.0, le=100.0, description="Non-PWD access percentage (0-100)")
    pwd_rate: float = Field(..., ge=0.0, le=100.0, description="PWD access percentage (0-100)")


class ParityResponse(BaseModel):
    non_pwd_rate: float
    pwd_rate: float
    absolute_gap_pp: float
    parity_index_dpi: float
    relative_odds_ratio: Optional[float]
    interpretation: str


class NoteCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    category: str = Field(default="General", max_length=60)
    content: str = Field(..., min_length=1, max_length=10000)


class NoteUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    category: Optional[str] = Field(default=None, max_length=60)
    content: Optional[str] = Field(default=None, min_length=1, max_length=10000)


class AuditSimulationRequest(BaseModel):
    physical: int = Field(..., ge=0, le=100)
    assistive_tech: int = Field(..., ge=0, le=100)
    connectivity: int = Field(..., ge=0, le=100)
    staff_policy: int = Field(..., ge=0, le=100)


class AuditCreate(AuditSimulationRequest):
    preset_key: Optional[str] = Field(default=None, max_length=64)
    facility_name: str = Field(..., min_length=2, max_length=200)
    lga: str = Field(default="Nsukka LGA, Enugu", max_length=120)
    auditor_name: str = Field(default="Research Team", max_length=120)
    field_notes: str = Field(default="", max_length=2000)
