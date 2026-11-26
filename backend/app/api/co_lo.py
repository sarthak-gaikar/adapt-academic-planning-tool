"""
ADAPT — CO-LO Mapping API

POST /api/subjects/{id}/co-lo-mappings/generate — AI-suggest CO-LO mappings
GET  /api/subjects/{id}/co-lo-mappings          — Get CO-LO matrix
PUT  /api/co-lo-mappings/{id}                   — Faculty edit mapping
POST /api/co-lo-mappings/{id}/approve           — Approve mapping
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.co_lo_mapper import COLOMapper
from app.api.deps import get_current_user
from app.core.background_tasks import get_task_manager
from app.database import async_session_factory, get_db
from app.models.course_outcome import CourseOutcome
from app.models.learning_outcome import LearningOutcome
from app.models.lo_co_mapping import LOCOMapping
from app.models.subject import Subject
from app.models.user import User
from app.schemas.co_lo import (
    COLOMappingItemResponse,
    COLOMatrixResponse,
    COLOMappingUpdate,
    CORowItem,
    GenerateMappingRequest,
)

router = APIRouter(tags=["CO-LO Mapping"])


async def _run_bg_co_lo_mapping(task_info, subject_id: UUID, user_id: UUID, regenerate: bool = False, ai_model: Optional[str] = None):
    async with async_session_factory() as session:
        mapper = COLOMapper(session, provider_name=ai_model)
        mappings = await mapper.generate_mappings(subject_id, user_id, regenerate=regenerate, ai_model=ai_model)
        return {"mappings_generated": len(mappings)}


@router.post("/api/subjects/{subject_id}/co-lo-mappings/generate", response_model=dict, status_code=status.HTTP_202_ACCEPTED)
async def generate_co_lo_mappings(
    subject_id: UUID,
    payload: Optional[GenerateMappingRequest] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Trigger AI-generated CO-LO mapping suggestions. Idempotent unless regenerate=True."""
    res = await db.execute(select(Subject).where(Subject.id == subject_id))
    if not res.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Subject not found")

    regenerate = payload.regenerate if payload else False
    ai_model = payload.ai_model if payload else None
    task_mgr = get_task_manager()
    task_id = task_mgr.submit(
        f"Generate CO-LO mappings for subject {subject_id}",
        _run_bg_co_lo_mapping,
        subject_id,
        current_user.id,
        regenerate,
        ai_model,
    )
    return {"task_id": task_id, "message": "CO-LO mapping generation started."}


@router.get("/api/subjects/{subject_id}/co-lo-mappings", response_model=COLOMatrixResponse)
async def get_co_lo_matrix(
    subject_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get the full CO-LO mapping matrix for a subject."""
    # Get COs
    co_res = await db.execute(
        select(CourseOutcome)
        .where(CourseOutcome.subject_id == subject_id, CourseOutcome.status.in_(["DRAFT", "APPROVED"]))
        .order_by(CourseOutcome.co_code)
    )
    cos = co_res.scalars().all()
    co_codes = [co.co_code for co in cos]

    # Get LOs
    lo_res = await db.execute(
        select(LearningOutcome)
        .where(LearningOutcome.subject_id == subject_id, LearningOutcome.status.in_(["DRAFT", "APPROVED"]))
        .order_by(LearningOutcome.lo_code)
    )
    los = lo_res.scalars().all()
    lo_codes = [lo.lo_code for lo in los]

    # Get mappings
    lo_ids = [lo.id for lo in los]
    mappings = []
    if lo_ids:
        m_res = await db.execute(
            select(LOCOMapping).where(LOCOMapping.lo_id.in_(lo_ids))
        )
        mappings = m_res.scalars().all()

    # Fallback: if no mappings on current active LOs, search across all subject LOs and heal to active LOs
    if not mappings:
        all_lo_res = await db.execute(
            select(LearningOutcome).where(LearningOutcome.subject_id == subject_id)
        )
        all_los = all_lo_res.scalars().all()
        all_lo_ids = [l.id for l in all_los]
        code_to_active_lo_id = {lo.lo_code: lo.id for lo in los}
        old_id_to_code = {l.id: l.lo_code for l in all_los}

        if all_lo_ids:
            fallback_res = await db.execute(
                select(LOCOMapping).where(LOCOMapping.lo_id.in_(all_lo_ids))
            )
            raw_mappings = fallback_res.scalars().all()
            for m in raw_mappings:
                code = old_id_to_code.get(m.lo_id)
                if code and code in code_to_active_lo_id:
                    m.lo_id = code_to_active_lo_id[code]
                    mappings.append(m)
            if mappings:
                await db.commit()

    # Build lookup
    lo_id_to_code = {lo.id: lo.lo_code for lo in los}
    co_id_to_code = {co.id: co.co_code for co in cos}
    co_id_to_stmt = {co.id: co.statement for co in cos}

    # Build matrix: {lo_code: {co_code: {strength, rationale, id, status}}}
    matrix: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for lo_code in lo_codes:
        matrix[lo_code] = {}

    co_mapped_los: Dict[str, List[str]] = {co_code: [] for co_code in co_codes}

    def _lo_sort_key(code: str):
        # Extract digits from e.g. "LO1.2" or "1.2"
        digits = [int(p) for p in re.findall(r"\d+", code)]
        return digits if digits else [code]

    import re

    for m in mappings:
        lo_code = lo_id_to_code.get(m.lo_id)
        co_code = co_id_to_code.get(m.co_id)
        if lo_code and co_code:
            matrix[lo_code][co_code] = {
                "id": str(m.id),
                "strength": m.mapping_strength,
                "rationale": m.rationale,
                "status": m.status,
            }
            if m.mapping_strength > 0 and lo_code not in co_mapped_los[co_code]:
                co_mapped_los[co_code].append(lo_code)

    # Sort mapped LOs naturally
    for co_code in co_mapped_los:
        co_mapped_los[co_code].sort(key=_lo_sort_key)

    # Build co_rows for Screenshot 1 layout
    co_rows = []
    for co in cos:
        mapped = co_mapped_los.get(co.co_code, [])
        # Format identifiers e.g. "1.1, 1.2"
        clean_mapped = [re.sub(r"^LO\s*", "", c) for c in mapped]
        co_rows.append(
            CORowItem(
                co_code=co.co_code,
                co_statement=co.statement,
                mapped_los=clean_mapped,
                mapped_los_string=", ".join(clean_mapped),
            )
        )

    return COLOMatrixResponse(
        subject_id=subject_id,
        lo_list=lo_codes,
        co_list=co_codes,
        matrix=matrix,
        co_mapped_los=co_mapped_los,
        co_rows=co_rows,
    )


@router.put("/api/co-lo-mappings/{mapping_id}", response_model=COLOMappingItemResponse)
async def update_co_lo_mapping(
    mapping_id: UUID,
    data: COLOMappingUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Faculty edits a CO-LO mapping strength or rationale."""
    res = await db.execute(select(LOCOMapping).where(LOCOMapping.id == mapping_id))
    m = res.scalar_one_or_none()
    if not m:
        raise HTTPException(status_code=404, detail="CO-LO mapping not found")

    m.mapping_strength = data.mapping_strength
    if data.rationale is not None:
        m.rationale = data.rationale
    await db.commit()
    await db.refresh(m)

    lo_code = m.learning_outcome.lo_code if m.learning_outcome else ""
    co_code = m.course_outcome.co_code if m.course_outcome else ""

    return COLOMappingItemResponse(
        id=m.id, lo_id=m.lo_id, co_id=m.co_id,
        lo_code=lo_code, co_code=co_code,
        mapping_strength=m.mapping_strength,
        rationale=m.rationale, status=m.status,
    )


@router.post("/api/co-lo-mappings/{mapping_id}/approve", response_model=COLOMappingItemResponse)
async def approve_co_lo_mapping(
    mapping_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Approve a CO-LO mapping."""
    res = await db.execute(select(LOCOMapping).where(LOCOMapping.id == mapping_id))
    m = res.scalar_one_or_none()
    if not m:
        raise HTTPException(status_code=404, detail="CO-LO mapping not found")

    m.status = "APPROVED"
    m.approved_by = current_user.id
    await db.commit()
    await db.refresh(m)

    lo_code = m.learning_outcome.lo_code if m.learning_outcome else ""
    co_code = m.course_outcome.co_code if m.course_outcome else ""

    return COLOMappingItemResponse(
        id=m.id, lo_id=m.lo_id, co_id=m.co_id,
        lo_code=lo_code, co_code=co_code,
        mapping_strength=m.mapping_strength,
        rationale=m.rationale, status=m.status,
    )
