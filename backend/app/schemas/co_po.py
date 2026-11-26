"""
ADAPT — CO-PO Mapping Pydantic Schemas
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID
from pydantic import BaseModel, Field


class COPOMappingCell(BaseModel):
    co_code: str
    po_code: str
    suggested_level: int = Field(..., ge=0, le=3, description="0=None, 1=Low, 2=Med, 3=High")
    rationale: Optional[str] = None


class COPOMappingResponseSchema(BaseModel):
    """Structured LLM output for CO-PO matrix generation."""
    mappings: List[COPOMappingCell] = Field(default_factory=list)


class GenerateCOPOMappingRequest(BaseModel):
    regenerate: bool = False
    ai_model: Optional[str] = Field(None, description="Preferred AI model ('groq' or 'gemini')")


# ---- API Schemas ----

class COPOMappingItemResponse(BaseModel):
    id: UUID
    subject_id: UUID
    co_id: UUID
    po_id: UUID
    co_code: str
    po_code: str
    suggested_level: int
    approved_level: Optional[int] = None
    contribution_count: Optional[int] = 0
    total_contributions: Optional[int] = 0
    formatted: Optional[str] = "-"
    rationale: Optional[str] = None
    status: str
    version: int


class POHeaderItem(BaseModel):
    po_code: str
    label: str  # e.g. "Knowledge A", "Analysis", "Design"...


class COPOCellInfo(BaseModel):
    id: Optional[str] = None
    suggested: int = 0
    approved: Optional[int] = None
    count: int = 0
    total: int = 0
    formatted: str = "-"  # e.g. "7/53" or "-"
    rationale: Optional[str] = None
    status: str = "DRAFT"


class COPOMatrixResponse(BaseModel):
    subject_id: UUID
    co_list: List[str] = []
    po_list: List[str] = []
    po_headers: List[POHeaderItem] = []  # Two-tier header support (PO 1 / Knowledge A)
    matrix: Dict[str, Dict[str, Dict[str, Any]]] = {}  # {CO1: {PO1: {suggested, approved, count, total, formatted, rationale}}}
    total_contributions: int = 0


class COPOMappingUpdate(BaseModel):
    approved_level: int = Field(..., ge=0, le=3)
    rationale: Optional[str] = None
