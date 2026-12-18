"""Pydantic request/response models."""

from typing import Dict, List, Optional

from pydantic import BaseModel, Field, field_validator


class ParityRequest(BaseModel):
    non_pwd_rate: float = Field(..., ge=0.0, le=100.0, description="Non-PWD access percentage (0-100)")
    pwd_rate: float = Field(..., ge=0.0, le=100.0, description="PWD access percentage (0-100)")
    n_non_pwd: Optional[int] = Field(default=None, ge=1, le=10_000_000, description="Non-PWD sample size (optional)")
    n_pwd: Optional[int] = Field(default=None, ge=1, le=10_000_000, description="PWD sample size (optional)")


class ParityInference(BaseModel):
    n_pwd: int
    n_non_pwd: int
    gap_ci_95: List[Optional[float]]
    odds_ratio_ci_95: List[Optional[float]]
    chi_square: Optional[float]
    p_value: Optional[float]
    significant_at_05: bool


class ParityResponse(BaseModel):
    non_pwd_rate: float
    pwd_rate: float
    absolute_gap_pp: float
    parity_index_dpi: float
    relative_odds_ratio: Optional[float]
    interpretation: str
    inference: Optional[ParityInference] = None


NOTE_CATEGORIES = ["General", "Stata/R Syntax", "Hypothesis", "Fieldwork", "Policy", "Literature"]


class NoteCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    category: str = Field(default="General", max_length=60)
    content: str = Field(..., min_length=1, max_length=10000)


class NoteUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    category: Optional[str] = Field(default=None, max_length=60)
    content: Optional[str] = Field(default=None, min_length=1, max_length=10000)


class PillarWeights(BaseModel):
    physical: float = Field(default=0.25, ge=0, le=100)
    assistive_tech: float = Field(default=0.25, ge=0, le=100)
    connectivity: float = Field(default=0.25, ge=0, le=100)
    staff_policy: float = Field(default=0.25, ge=0, le=100)

    @field_validator("staff_policy")
    @classmethod
    def _not_all_zero(cls, v, info):
        if v == 0 and all(info.data.get(k, 0) == 0 for k in ("physical", "assistive_tech", "connectivity")):
            raise ValueError("At least one pillar weight must be greater than zero.")
        return v


class AuditSimulationRequest(BaseModel):
    physical: int = Field(..., ge=0, le=100)
    assistive_tech: int = Field(..., ge=0, le=100)
    connectivity: int = Field(..., ge=0, le=100)
    staff_policy: int = Field(..., ge=0, le=100)
    weights: Optional[PillarWeights] = None


class AuditCreate(AuditSimulationRequest):
    preset_key: Optional[str] = Field(default=None, max_length=64)
    facility_name: str = Field(..., min_length=2, max_length=200)
    lga: str = Field(default="Nsukka LGA, Enugu", max_length=120)
    auditor_name: str = Field(default="Research Team", max_length=120)
    field_notes: str = Field(default="", max_length=2000)


class AuditUpdate(BaseModel):
    preset_key: Optional[str] = Field(default=None, max_length=64)
    facility_name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    lga: Optional[str] = Field(default=None, max_length=120)
    auditor_name: Optional[str] = Field(default=None, max_length=120)
    field_notes: Optional[str] = Field(default=None, max_length=2000)
    physical: Optional[int] = Field(default=None, ge=0, le=100)
    assistive_tech: Optional[int] = Field(default=None, ge=0, le=100)
    connectivity: Optional[int] = Field(default=None, ge=0, le=100)
    staff_policy: Optional[int] = Field(default=None, ge=0, le=100)
    weights: Optional[PillarWeights] = None


def weights_dict(w: Optional[PillarWeights]) -> Optional[Dict[str, float]]:
    return w.model_dump() if w else None
