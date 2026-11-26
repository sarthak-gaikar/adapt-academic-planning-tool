"""
ADAPT — CO-PO Mapping Engine

Generates NBA-aligned suggested correlation matrix between active COs and POs.

Idempotency guarantee:
  - If ANY COPOMapping rows already exist for this subject, the existing
    mappings are returned immediately without calling the LLM.
  - DRAFT and APPROVED mappings are NEVER silently deleted during normal
    generation.  To force a fresh run, reset mappings via an explicit admin
    action before calling generate_mappings().
"""

from typing import Any, Dict, List, Optional
from uuid import UUID
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.factory import get_llm_provider
from app.ai.prompts.co_po_mapping import (
    CO_PO_MAPPING_SYSTEM_PROMPT,
    CO_PO_MAPPING_USER_PROMPT,
)
from app.core.exceptions import LLMError, NotFoundError
from app.core.logging import get_logger
from app.models.co_po_mapping import COPOMapping
from app.models.course_outcome import CourseOutcome
from app.models.generation_run import GenerationRun
from app.models.program_outcome import ProgramOutcome
from app.models.subject import Subject
from app.schemas.co_po import COPOMappingResponseSchema

logger = get_logger("ai.co_po_mapper")


class COPOMapper:
    """Computes CO-PO mapping correlations with justifications.

    Idempotent: calling generate_mappings() when mappings already exist returns
    the persisted records without calling the LLM again or deleting anything.
    """

    def __init__(self, db: AsyncSession, provider_name: Optional[str] = None):
        self.db = db
        self.provider_name = provider_name
        self.llm = get_llm_provider(provider_name)

    async def generate_mappings(
        self,
        subject_id: UUID,
        user_id: UUID,
        regenerate: bool = False,
        ai_model: Optional[str] = None,
    ) -> List[COPOMapping]:
        if ai_model:
            self.llm = get_llm_provider(ai_model)
        from collections import defaultdict
        from app.models.learning_outcome import LearningOutcome
        from app.models.lo_co_mapping import LOCOMapping
        from app.models.lo_pi_mapping import LOPIMapping
        from app.models.performance_indicator import PerformanceIndicator
        from app.rag.institutional_service import get_institutional_po_for_pi

        # 1. Fetch Subject
        s_res = await self.db.execute(select(Subject).where(Subject.id == subject_id))
        subject = s_res.scalar_one_or_none()
        if not subject:
            raise NotFoundError("Subject", str(subject_id))

        # 2. Fetch Active COs
        co_res = await self.db.execute(
            select(CourseOutcome)
            .where(
                CourseOutcome.subject_id == subject_id,
                CourseOutcome.status.in_(["DRAFT", "APPROVED"]),
            )
            .order_by(CourseOutcome.co_code)
        )
        cos = co_res.scalars().all()
        if not cos:
            raise NotFoundError("Course Outcomes", f"for subject {subject.name}. Please generate COs first.")

        # 3. Fetch POs
        po_res = await self.db.execute(
            select(ProgramOutcome).where(ProgramOutcome.is_active == True).order_by(ProgramOutcome.po_code)
        )
        pos = po_res.scalars().all()
        if not pos:
            await self._seed_default_pos()
            po_res = await self.db.execute(
                select(ProgramOutcome).where(ProgramOutcome.is_active == True).order_by(ProgramOutcome.po_code)
            )
            pos = po_res.scalars().all()

        co_dict = {co.co_code: co for co in cos}
        po_dict = {po.po_code: po for po in pos}

        # IDEMPOTENCY GUARD — unless explicit regeneration is requested,
        # return existing mappings only if they have valid non-zero contributions.
        # If total_contributions == 0, the matrix is unpopulated/stale and MUST be derived.
        existing_check = await self.db.execute(
            select(COPOMapping).where(COPOMapping.subject_id == subject_id)
        )
        existing_mappings = existing_check.scalars().all()
        has_valid_contributions = any((m.total_contributions or 0) > 0 for m in existing_mappings)
        if existing_mappings and has_valid_contributions and not regenerate:
            logger.info(
                f"CO-PO mapper: {len(existing_mappings)} existing mappings with contributions found for "
                f"subject {subject_id} — skipping recalculation (idempotent)."
            )
            return existing_mappings

        # Track existing records to preserve IDs and approved values
        approved_map = {(m.co_id, m.po_id): m for m in existing_mappings if m.status == "APPROVED"}
        draft_map = {(m.co_id, m.po_id): m for m in existing_mappings if m.status != "APPROVED"}

        # 4. Institutional derivation process: CO → LO → PI → PO chain
        # Step 4a: Identify each LO and its associated CO
        lo_res = await self.db.execute(
            select(LearningOutcome)
            .where(
                LearningOutcome.subject_id == subject_id,
                LearningOutcome.status.in_(["DRAFT", "APPROVED"]),
            )
            .order_by(LearningOutcome.lo_code)
        )
        los = lo_res.scalars().all()
        lo_ids = [lo.id for lo in los]
        active_code_to_id = {lo.lo_code: lo.id for lo in los}

        # Also get all subject LOs for fallback code resolution across versions
        all_lo_res = await self.db.execute(
            select(LearningOutcome).where(LearningOutcome.subject_id == subject_id)
        )
        all_lo_id_to_code = {lo.id: lo.lo_code for lo in all_lo_res.scalars().all()}
        all_lo_ids = list(all_lo_id_to_code.keys()) if all_lo_id_to_code else lo_ids

        co_to_los = defaultdict(set)
        if all_lo_ids:
            loco_res = await self.db.execute(
                select(LOCOMapping).where(
                    LOCOMapping.lo_id.in_(all_lo_ids),
                    LOCOMapping.mapping_strength > 0,
                )
            )
            for m in loco_res.scalars().all():
                resolved_id = (
                    m.lo_id
                    if m.lo_id in active_code_to_id.values()
                    else active_code_to_id.get(all_lo_id_to_code.get(m.lo_id), m.lo_id)
                )
                if resolved_id:
                    co_to_los[m.co_id].add(resolved_id)

        # Fallback if no explicit LO-CO mappings exist yet: map via supporting units
        if not co_to_los and los:
            from app.models.syllabus import SyllabusUnit
            unit_res = await self.db.execute(
                select(SyllabusUnit).where(SyllabusUnit.subject_id == subject_id)
            )
            units = {u.id: u.unit_number for u in unit_res.scalars().all()}
            unit_to_los = defaultdict(set)
            for lo in los:
                u_num = units.get(lo.unit_id)
                if u_num:
                    unit_to_los[u_num].add(lo.id)

            for co in cos:
                for u_num in (co.supporting_units or []):
                    for lo_id in unit_to_los.get(u_num, set()):
                        co_to_los[co.id].add(lo_id)

        # Step 4b & 4c: Identify PIs associated with each LO & determine supported POs
        lo_to_pos = defaultdict(list)
        if all_lo_ids:
            from sqlalchemy.orm import selectinload
            lpm_res = await self.db.execute(
                select(LOPIMapping)
                .options(selectinload(LOPIMapping.performance_indicator))
                .where(
                    LOPIMapping.lo_id.in_(all_lo_ids),
                    LOPIMapping.mapping_level > 0,
                )
            )
            for m in lpm_res.scalars().all():
                # Use stored po_id or resolve authoritatively via institutional rules
                target_po_id = m.po_id
                if not target_po_id and m.performance_indicator:
                    inst_po_code = get_institutional_po_for_pi(m.performance_indicator.pi_code)
                    if inst_po_code and inst_po_code in po_dict:
                        target_po_id = po_dict[inst_po_code].id
                if target_po_id:
                    resolved_id = (
                        m.lo_id
                        if m.lo_id in active_code_to_id.values()
                        else active_code_to_id.get(all_lo_id_to_code.get(m.lo_id), m.lo_id)
                    )
                    if resolved_id:
                        lo_to_pos[resolved_id].append(target_po_id)

        # Step 4d: Aggregate contributions for each CO-PO cell
        cell_counts = defaultdict(int)
        for co in cos:
            for lo_id in co_to_los.get(co.id, set()):
                for po_id in lo_to_pos.get(lo_id, []):
                    cell_counts[(co.id, po_id)] += 1

        # Step 4e: Normalize counts according to institutional method (count / total_contributions)
        total_contributions = sum(cell_counts.values())

        gen_run = GenerationRun(
            subject_id=subject_id,
            triggered_by=user_id,
            operation="CO_PO_MAPPING",
            model_used="institutional-chain-derivation",
            status="RUNNING",
        )
        self.db.add(gen_run)
        await self.db.flush()

        result_mappings = []
        for co in cos:
            for po in pos:
                key = (co.id, po.id)
                count = cell_counts.get(key, 0)
                formatted_str = f"{count}/{total_contributions}" if total_contributions > 0 and count > 0 else "-"
                rationale_str = (
                    f"Derived: {count}/{total_contributions} contributions via CO→LO→PI→PO chain"
                    if count > 0 and total_contributions > 0
                    else "No direct alignment"
                )

                if key in approved_map:
                    # Preserve APPROVED cells (stable ID and approved_level)
                    m = approved_map[key]
                    m.contribution_count = count
                    m.total_contributions = total_contributions
                    if count > 0 and total_contributions > 0:
                        m.rationale = rationale_str
                    result_mappings.append(m)
                elif key in draft_map:
                    # Update existing DRAFT cell
                    m = draft_map[key]
                    m.suggested_level = count
                    m.approved_level = count
                    m.contribution_count = count
                    m.total_contributions = total_contributions
                    m.rationale = rationale_str
                    m.version += 1
                    result_mappings.append(m)
                else:
                    # Create new cell
                    m = COPOMapping(
                        subject_id=subject_id,
                        co_id=co.id,
                        po_id=po.id,
                        suggested_level=count,
                        approved_level=count,
                        contribution_count=count,
                        total_contributions=total_contributions,
                        rationale=rationale_str,
                        status="DRAFT",
                    )
                    self.db.add(m)
                    result_mappings.append(m)

        gen_run.status = "COMPLETED"
        await self.db.commit()
        return result_mappings

    async def _seed_default_pos(self):
        """Seeds default PO1-PO12 + PSO1-PSO2 into ProgramOutcome table."""
        import json
        from pathlib import Path
        path = Path("data/knowledge_base/program_outcomes.json")
        if path.exists():
            with open(path, "r", encoding="utf-8") as f:
                po_list = json.load(f)
                for item in po_list:
                    po = ProgramOutcome(
                        po_code=item["po_code"],
                        statement=item["statement"],
                        category=item.get("category", "PO"),
                        is_active=True,
                    )
                    self.db.add(po)
            await self.db.flush()
