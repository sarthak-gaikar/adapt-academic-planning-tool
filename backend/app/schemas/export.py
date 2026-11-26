"""
ADAPT — Document Export Pydantic Schemas
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID
from pydantic import BaseModel, Field


class DocumentExportRequest(BaseModel):
    source_id: UUID = Field(
        ...,
        description="ID of Subject, ExamPaper, Assignment, AAP, Syllabus, etc."
    )
    source_type: str = Field(
        ...,
        description="EXAM | ASSIGNMENT | AAP | ANSWER_KEY | SYLLABUS | CO | LO | CO_PO | OBE_MATRIX | QUESTION_BANK | COURSE_DOSSIER"
    )
    format: str = Field("DOCX", description="DOCX | PDF")
    include_co_bloom_tags: bool = True
    include_answer_key: bool = False
    institution_header: Optional[str] = None
    unit_filter: Optional[int] = None
    co_filter: Optional[str] = None


class DocumentExportResponse(BaseModel):
    export_id: UUID
    source_id: UUID
    source_type: str
    format: str
    filename: str
    download_url: str
    created_at: datetime


class ExportItemInfo(BaseModel):
    available: bool
    title: str
    description: str
    count: Optional[int] = None
    status: Optional[str] = None
    source_id: Optional[UUID] = None
    source_type: str
    sub_items: Optional[List[Dict[str, Any]]] = None


class ExportInventoryResponse(BaseModel):
    subject_id: UUID
    subject_name: str
    course_code: str
    items: Dict[str, ExportItemInfo]
