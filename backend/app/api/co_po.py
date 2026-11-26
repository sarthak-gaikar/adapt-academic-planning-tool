"""
ADAPT — CO-PO Mapping API

POST /api/subjects/{id}/co-po/generate — Generate suggested correlation matrix
GET  /api/subjects/{id}/co-po          — Get full CO x PO matrix with justifications
PUT  /api/co-po/{mapping_id}           — Override individual cell value (0-3)
POST /api/subjects/{id}/co-po/approve  — Officially approve the matrix
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.co_po_mapper import COPOMapper
from app.api.deps import get_current_user
from app.core.background_tasks import get_task_manager
from app.database import async_session_factory, get_db
from app.models.co_po_mapping import COPOMapping
from app.models.course_outcome import CourseOutcome
from app.models.program_outcome import ProgramOutcome
from app.models.subject import Subject
from app.models.user import User
from app.rag.institutional_service import PO_SHORT_LABELS
from app.schemas.co_po import (
    COPOMappingItemResponse,
    COPOMappingUpdate,
    COPOMatrixResponse,
    GenerateCOPOMappingRequest,
    POHeaderItem,
)

router = APIRouter(tags=["CO-PO Mapping"])


async def _run_bg_co_po_generation(task_info, subject_id: UUID, user_id: UUID, regenerate: bool = False, ai_model: Optional[str] = None):
    async with async_session_factory() as session:
        mapper = COPOMapper(session, provider_name=ai_model)
        mappings = await mapper.generate_mappings(subject_id, user_id, regenerate=regenerate, ai_model=ai_model)
        return {"cells_generated": len(mappings)}


@router.post("/api/subjects/{subject_id}/co-po/generate", response_model=dict, status_code=status.HTTP_202_ACCEPTED)
async def generate_co_po_mapping(
    subject_id: UUID,
    payload: Optional[GenerateCOPOMappingRequest] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Trigger background generation of NBA CO-PO mapping matrix. Idempotent unless regenerate=True."""
    res = await db.execute(select(Subject).where(Subject.id == subject_id))
    if not res.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Subject not found")

    regenerate = payload.regenerate if payload else False
    ai_model = payload.ai_model if payload else None
    task_mgr = get_task_manager()
    task_id = task_mgr.submit(
        f"Generate CO-PO Mapping for {subject_id}",
        _run_bg_co_po_generation,
        subject_id,
        current_user.id,
        regenerate,
        ai_model,
    )
    return {"task_id": task_id, "message": "CO-PO mapping generation started in background."}


@router.get("/api/subjects/{subject_id}/co-po", response_model=COPOMatrixResponse)
async def get_co_po_matrix(
    subject_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Fetch complete 2D matrix of CO x PO with institutional normalization."""
    # Fetch all mappings
    res = await db.execute(
        select(COPOMapping, CourseOutcome.co_code, ProgramOutcome.po_code)
        .join(CourseOutcome, COPOMapping.co_id == CourseOutcome.id)
        .join(ProgramOutcome, COPOMapping.po_id == ProgramOutcome.id)
        .where(COPOMapping.subject_id == subject_id)
        .order_by(CourseOutcome.co_code, ProgramOutcome.po_code)
    )
    rows = res.all()

    # If no mappings exist or all existing mappings have 0 total contributions,
    # attempt an auto-derivation from the LO-PI knowledge chain if available.
    if not rows or all((r[0].total_contributions or 0) == 0 for r in rows):
        try:
            mapper = COPOMapper(db)
            new_mappings = await mapper.generate_mappings(subject_id, current_user.id, regenerate=True)
            if new_mappings:
                res = await db.execute(
                    select(COPOMapping, CourseOutcome.co_code, ProgramOutcome.po_code)
                    .join(CourseOutcome, COPOMapping.co_id == CourseOutcome.id)
                    .join(ProgramOutcome, COPOMapping.po_id == ProgramOutcome.id)
                    .where(COPOMapping.subject_id == subject_id)
                    .order_by(CourseOutcome.co_code, ProgramOutcome.po_code)
                )
                rows = res.all()
        except Exception:
            # Skip auto-derivation gracefully if prerequisite data is not ready
            pass

    co_set = set()
    po_set = set()
    matrix_dict = {}

    import re

    def _po_sort_key(code: str):
        nums = [int(n) for n in re.findall(r"\d+", code)]
        return (0 if "PO" in code and "PSO" not in code else 1, nums if nums else [code])

    def _co_sort_key(code: str):
        nums = [int(n) for n in re.findall(r"\d+", code)]
        return nums if nums else [code]

    total_matrix_contributions = 0

    for mapping_obj, co_code, po_code in rows:
        co_set.add(co_code)
        po_set.add(po_code)

        if co_code not in matrix_dict:
            matrix_dict[co_code] = {}

        cnt = mapping_obj.contribution_count if mapping_obj.contribution_count is not None else mapping_obj.suggested_level
        tot = mapping_obj.total_contributions or 0
        if tot > total_matrix_contributions:
            total_matrix_contributions = tot

        formatted_val = f"{cnt}/{tot}" if tot > 0 and cnt > 0 else "-"

        matrix_dict[co_code][po_code] = {
            "id": str(mapping_obj.id),
            "suggested": mapping_obj.suggested_level,
            "approved": mapping_obj.approved_level if mapping_obj.approved_level is not None else mapping_obj.suggested_level,
            "count": cnt,
            "total": tot,
            "formatted": formatted_val,
            "rationale": mapping_obj.rationale,
            "status": mapping_obj.status,
        }

    sorted_pos = sorted(list(po_set), key=_po_sort_key)
    sorted_cos = sorted(list(co_set), key=_co_sort_key)

    po_headers = [
        POHeaderItem(
            po_code=po,
            label=PO_SHORT_LABELS.get(po.upper().replace(" ", ""), po),
        )
        for po in sorted_pos
    ]

    return COPOMatrixResponse(
        subject_id=subject_id,
        co_list=sorted_cos,
        po_list=sorted_pos,
        po_headers=po_headers,
        matrix=matrix_dict,
        total_contributions=total_matrix_contributions,
    )


@router.put("/api/co-po/{mapping_id}", response_model=COPOMappingItemResponse)
async def update_mapping_cell(
    mapping_id: UUID,
    data: COPOMappingUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Faculty edits a specific CO-PO cell level or rationale."""
    res = await db.execute(select(COPOMapping).where(COPOMapping.id == mapping_id))
    mapping = res.scalar_one_or_none()
    if not mapping:
        raise HTTPException(status_code=404, detail="Mapping cell not found")

    mapping.approved_level = data.approved_level
    if data.rationale:
        mapping.rationale = data.rationale
    mapping.status = "DRAFT"

    await db.commit()
    await db.refresh(mapping)

    # Fetch CO code and PO code
    co_res = await db.execute(select(CourseOutcome.co_code).where(CourseOutcome.id == mapping.co_id))
    po_res = await db.execute(select(ProgramOutcome.po_code).where(ProgramOutcome.id == mapping.po_id))

    cnt = mapping.contribution_count if mapping.contribution_count is not None else mapping.suggested_level
    tot = mapping.total_contributions or 0
    formatted_val = f"{cnt}/{tot}" if tot > 0 and cnt > 0 else "-"

    return COPOMappingItemResponse(
        id=mapping.id,
        subject_id=mapping.subject_id,
        co_id=mapping.co_id,
        po_id=mapping.po_id,
        co_code=co_res.scalar_one() or "",
        po_code=po_res.scalar_one() or "",
        suggested_level=mapping.suggested_level,
        approved_level=mapping.approved_level,
        contribution_count=cnt,
        total_contributions=tot,
        formatted=formatted_val,
        rationale=mapping.rationale,
        status=mapping.status,
        version=mapping.version,
    )


@router.post("/api/subjects/{subject_id}/co-po/approve", response_model=dict)
async def approve_all_mappings(
    subject_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Faculty officially approves the entire CO-PO matrix."""
    res = await db.execute(select(COPOMapping).where(COPOMapping.subject_id == subject_id))
    mappings = res.scalars().all()
    now = datetime.now(timezone.utc)
    for m in mappings:
        m.status = "APPROVED"
        m.approved_by = current_user.id
        if m.approved_level is None:
            m.approved_level = m.suggested_level

    await db.commit()
    return {"message": "CO-PO mapping approved successfully."}


@router.get("/api/subjects/{subject_id}/co-po/derived", response_model=COPOMatrixResponse)
async def get_derived_co_po_matrix(
    subject_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Derive CO-PO correlations from the CO→LO→PI→PO chain.
    
    For each CO, traces through its mapped LOs → each LO's PI mappings → PI's parent PO.
    The derived level for each CO-PO pair is the maximum mapping level found through the chain.
    """
    from app.models.learning_outcome import LearningOutcome
    from app.models.lo_co_mapping import LOCOMapping
    from app.models.lo_pi_mapping import LOPIMapping

    # Fetch COs
    co_res = await db.execute(
        select(CourseOutcome)
        .where(CourseOutcome.subject_id == subject_id, CourseOutcome.status.in_(["DRAFT", "APPROVED"]))
        .order_by(CourseOutcome.co_code)
    )
    cos = co_res.scalars().all()

    # Fetch LOs
    lo_res = await db.execute(
        select(LearningOutcome)
        .where(LearningOutcome.subject_id == subject_id, LearningOutcome.status.in_(["DRAFT", "APPROVED"]))
    )
    los = lo_res.scalars().all()
    lo_dict = {lo.id: lo for lo in los}

    # Fetch CO-LO mappings
    lo_ids = [lo.id for lo in los]
    co_lo_map = {}  # co_id → [lo_id]
    if lo_ids:
        clm_res = await db.execute(select(LOCOMapping).where(LOCOMapping.lo_id.in_(lo_ids)))
        for m in clm_res.scalars().all():
            co_lo_map.setdefault(m.co_id, []).append(m.lo_id)

    # Fetch LO-PI mappings
    lo_pi_map = {}  # lo_id → [po_code]
    if lo_ids:
        lpm_res = await db.execute(select(LOPIMapping).where(LOPIMapping.lo_id.in_(lo_ids), LOPIMapping.mapping_level > 0))
        for m in lpm_res.scalars().all():
            po_code = m.program_outcome.po_code if m.program_outcome else ""
            if po_code:
                lo_pi_map.setdefault(m.lo_id, []).append(po_code)

    # Fetch POs
    po_res = await db.execute(
        select(ProgramOutcome).where(ProgramOutcome.is_active == True).order_by(ProgramOutcome.po_code)
    )
    pos = po_res.scalars().all()
    
    import re
    def _po_sort_key(code: str):
        nums = [int(n) for n in re.findall(r"\d+", code)]
        return (0 if "PO" in code and "PSO" not in code else 1, nums if nums else [code])

    sorted_pos = sorted([po.po_code for po in pos], key=_po_sort_key)
    po_headers = [
        POHeaderItem(
            po_code=po,
            label=PO_SHORT_LABELS.get(po.upper().replace(" ", ""), po),
        )
        for po in sorted_pos
    ]

    # Derive CO-PO matrix using institutional counts
    from collections import defaultdict
    cell_counts = defaultdict(int)
    co_list = [co.co_code for co in cos]

    for co in cos:
        mapped_lo_ids = co_lo_map.get(co.id, [])
        for lo_id in mapped_lo_ids:
            for po_code in lo_pi_map.get(lo_id, []):
                cell_counts[(co.co_code, po_code)] += 1

    total_contributions = sum(cell_counts.values())

    matrix = {}
    for co_code in co_list:
        matrix[co_code] = {}
        for po_code in sorted_pos:
            cnt = cell_counts.get((co_code, po_code), 0)
            formatted_val = f"{cnt}/{total_contributions}" if total_contributions > 0 and cnt > 0 else "-"
            matrix[co_code][po_code] = {
                "id": None,
                "suggested": cnt,
                "approved": cnt,
                "count": cnt,
                "total": total_contributions,
                "formatted": formatted_val,
                "rationale": f"Derived: {cnt}/{total_contributions} via LO-PI-PO chain" if cnt > 0 and total_contributions > 0 else "No direct alignment",
                "status": "DERIVED",
            }

    return COPOMatrixResponse(
        subject_id=subject_id,
        co_list=co_list,
        po_list=sorted_pos,
        po_headers=po_headers,
        matrix=matrix,
        total_contributions=total_contributions,
    )
