"""
ADAPT — Document Export API

POST /api/export                  — Generate downloadable DOCX for any subject component
GET  /api/exports/{id}/download   — Download exported file
GET  /api/subjects/{id}/export-inventory — Inventory of all exportable documents for a subject
"""

import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.config import get_settings
from app.database import get_db
from app.document_generation.docx_generator import DOCXGenerator
from app.models.aap import AAPPlan
from app.models.answer_key import AnswerKey
from app.models.assignment import Assignment, AssignmentQuestion
from app.models.co_po_mapping import COPOMapping
from app.models.course_outcome import CourseOutcome
from app.models.document_export import DocumentExport
from app.models.exam import ExamPaper, ExamQuestion
from app.models.learning_outcome import LearningOutcome
from app.models.lo_co_mapping import LOCOMapping
from app.models.lo_pi_mapping import LOPIMapping
from app.models.performance_indicator import PerformanceIndicator
from app.models.program_outcome import ProgramOutcome
from app.models.question import Question
from app.models.subject import Subject
from app.models.syllabus import Syllabus, SyllabusUnit, Topic
from app.models.user import User
from app.schemas.export import (
    DocumentExportRequest,
    DocumentExportResponse,
    ExportInventoryResponse,
    ExportItemInfo,
)

router = APIRouter(prefix="/api", tags=["Document Export"])
EXPORT_DIR = Path(get_settings().export_dir)
EXPORT_DIR.mkdir(parents=True, exist_ok=True)


async def _resolve_subject(db: AsyncSession, source_id: UUID) -> Optional[Subject]:
    """Tries to find the subject directly, or by checking related entities."""
    s_res = await db.execute(select(Subject).where(Subject.id == source_id))
    subject = s_res.scalar_one_or_none()
    if subject:
        return subject

    # Try ExamPaper
    ep_res = await db.execute(select(ExamPaper).where(ExamPaper.id == source_id))
    ep = ep_res.scalar_one_or_none()
    if ep:
        s_res = await db.execute(select(Subject).where(Subject.id == ep.subject_id))
        return s_res.scalar_one_or_none()

    # Try Assignment
    asg_res = await db.execute(select(Assignment).where(Assignment.id == source_id))
    asg = asg_res.scalar_one_or_none()
    if asg:
        s_res = await db.execute(select(Subject).where(Subject.id == asg.subject_id))
        return s_res.scalar_one_or_none()

    # Try AAPPlan
    aap_res = await db.execute(select(AAPPlan).where(AAPPlan.id == source_id))
    aap = aap_res.scalar_one_or_none()
    if aap:
        s_res = await db.execute(select(Subject).where(Subject.id == aap.subject_id))
        return s_res.scalar_one_or_none()

    # Try Syllabus
    syl_res = await db.execute(select(Syllabus).where(Syllabus.id == source_id))
    syl = syl_res.scalar_one_or_none()
    if syl:
        s_res = await db.execute(select(Subject).where(Subject.id == syl.subject_id))
        return s_res.scalar_one_or_none()

    return None


@router.post("/export", response_model=DocumentExportResponse)
async def export_document(
    req: DocumentExportRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generate official academic DOCX export for any course component."""
    export_id = uuid4()
    source_type_normalized = req.source_type.upper().strip()

    subject = await _resolve_subject(db, req.source_id)
    subject_code = subject.course_code.replace(" ", "_") if subject else "COURSE"
    subject_name = subject.name if subject else "Course"

    filename = f"{source_type_normalized.lower()}_{subject_code}_{export_id.hex[:8]}.docx"
    file_path = str(EXPORT_DIR / filename)

    if source_type_normalized == "EXAM":
        res = await db.execute(select(ExamPaper).where(ExamPaper.id == req.source_id))
        paper = res.scalar_one_or_none()
        if not paper:
            raise HTTPException(status_code=404, detail="Exam paper not found")

        s_res = await db.execute(select(Subject).where(Subject.id == paper.subject_id))
        subject = s_res.scalar_one_or_none()

        eq_res = await db.execute(
            select(ExamQuestion, Question)
            .join(Question, ExamQuestion.question_id == Question.id)
            .where(ExamQuestion.exam_paper_id == paper.id)
            .order_by(ExamQuestion.sequence_order)
        )
        questions_data = []
        for eq, q in eq_res.all():
            questions_data.append({
                "sequence_order": eq.sequence_order,
                "section": eq.section,
                "question_text": q.question_text,
                "marks": eq.marks,
                "co_code": q.co_code,
                "bloom_level": q.bloom_level,
                "choice_group": eq.choice_group,
            })

        DOCXGenerator.generate_exam_paper_docx(
            subject_name=subject.name if subject else "Course",
            course_code=subject.course_code if subject else "ITXXX",
            exam_type=paper.exam_type,
            title=paper.title,
            total_marks=paper.total_marks,
            instructions=paper.instructions or "",
            questions=questions_data,
            output_path=file_path,
            include_tags=req.include_co_bloom_tags,
        )

    elif source_type_normalized == "AAP":
        res = await db.execute(
            select(AAPPlan).where((AAPPlan.id == req.source_id) | (AAPPlan.subject_id == req.source_id))
        )
        plan = res.scalars().first()
        if not plan:
            raise HTTPException(status_code=404, detail="AAP plan not found for this subject")

        s_res = await db.execute(select(Subject).where(Subject.id == plan.subject_id))
        subject = s_res.scalar_one_or_none()

        weeks_data = (plan.plan_data or {}).get("weeks", [])
        DOCXGenerator.generate_aap_docx(
            subject_name=subject.name if subject else "Course",
            course_code=subject.course_code if subject else "ITXXX",
            total_weeks=plan.total_weeks or len(weeks_data),
            total_hours=plan.total_hours or 45,
            weeks_data=weeks_data,
            output_path=file_path,
        )

    elif source_type_normalized == "ANSWER_KEY":
        # Search by AnswerKey id or ExamPaper id
        res = await db.execute(
            select(AnswerKey).where((AnswerKey.id == req.source_id) | (AnswerKey.exam_paper_id == req.source_id))
        )
        ak = res.scalars().first()
        if not ak:
            raise HTTPException(status_code=404, detail="Answer key not found")

        exam_res = await db.execute(select(ExamPaper).where(ExamPaper.id == ak.exam_paper_id))
        paper = exam_res.scalar_one_or_none()
        s_res = await db.execute(select(Subject).where(Subject.id == paper.subject_id)) if paper else None
        subject = s_res.scalar_one_or_none() if s_res else None

        DOCXGenerator.generate_answer_key_docx(
            subject_name=subject.name if subject else "Course",
            exam_title=paper.title if paper else "Examination",
            answers=ak.answers or [],
            output_path=file_path,
        )

    elif source_type_normalized in ["ASSIGNMENT", "ASSIGNMENTS"]:
        res = await db.execute(
            select(Assignment).where((Assignment.id == req.source_id) | (Assignment.subject_id == req.source_id)).order_by(Assignment.created_at.desc())
        )
        asg = res.scalars().first()
        if not asg:
            raise HTTPException(status_code=404, detail="Assignment not found")

        s_res = await db.execute(select(Subject).where(Subject.id == asg.subject_id))
        subject = s_res.scalar_one_or_none()

        aq_res = await db.execute(
            select(AssignmentQuestion, Question)
            .join(Question, AssignmentQuestion.question_id == Question.id)
            .where(AssignmentQuestion.assignment_id == asg.id)
            .order_by(AssignmentQuestion.sequence_order)
        )
        questions_data = []
        for aq, q in aq_res.all():
            questions_data.append({
                "sequence_order": aq.sequence_order,
                "marks": aq.marks,
                "question_text": q.question_text,
                "co_code": q.co_code,
                "bloom_level": q.bloom_level,
                "reference_answer": q.reference_answer,
            })

        DOCXGenerator.generate_assignment_docx(
            subject_name=subject.name if subject else "Course",
            course_code=subject.course_code if subject else "ITXXX",
            title=asg.title,
            total_marks=asg.total_marks,
            questions=questions_data,
            instructions=asg.description or "Solve all questions showing detailed steps and formulations.",
            output_path=file_path,
            include_answer_key=req.include_answer_key,
        )

    elif source_type_normalized in ["SYLLABUS", "SYLLABUS_DOC"]:
        # Find syllabus
        res = await db.execute(
            select(Syllabus).where((Syllabus.id == req.source_id) | (Syllabus.subject_id == req.source_id)).order_by(Syllabus.version.desc())
        )
        syl = res.scalars().first()
        if not syl:
            raise HTTPException(status_code=404, detail="No syllabus found for this subject")

        s_res = await db.execute(select(Subject).where(Subject.id == syl.subject_id))
        subject = s_res.scalar_one_or_none()

        u_res = await db.execute(
            select(SyllabusUnit).where(SyllabusUnit.syllabus_id == syl.id).order_by(SyllabusUnit.unit_number)
        )
        units_db = u_res.scalars().all()
        units_data = []
        for u in units_db:
            t_res = await db.execute(select(Topic).where(Topic.unit_id == u.id).order_by(Topic.sequence_order))
            topics = [t.name for t in t_res.scalars().all()]
            units_data.append({
                "unit_number": u.unit_number,
                "title": u.title,
                "hours": u.hours or 8,
                "topics": topics,
            })

        structured = syl.structured_data or {}
        DOCXGenerator.generate_syllabus_docx(
            subject_name=subject.name if subject else "Course",
            course_code=subject.course_code if subject else "ITXXX",
            units=units_data,
            output_path=file_path,
            credits=subject.credits if subject else 3,
            teaching_hours=subject.teaching_hours if subject else 45,
            semester=subject.semester if subject else "VI",
            course_overview=structured.get("course_description") or (subject.description if subject else None),
            textbooks=structured.get("textbooks") or [],
            reference_books=structured.get("reference_books") or [],
        )

    elif source_type_normalized in ["CO", "COURSE_OUTCOMES", "CO_REPORT"]:
        if not subject:
            raise HTTPException(status_code=404, detail="Subject not found")

        co_res = await db.execute(
            select(CourseOutcome)
            .where(CourseOutcome.subject_id == subject.id, CourseOutcome.status != "ARCHIVED")
            .order_by(CourseOutcome.co_code)
        )
        cos = co_res.scalars().all()
        if not cos:
            raise HTTPException(status_code=404, detail="No Course Outcomes found for this subject")

        cos_data = [
            {
                "co_code": c.co_code,
                "statement": c.statement,
                "bloom_level": c.bloom_level,
                "bloom_order": c.bloom_order,
                "supporting_units": c.supporting_units or [],
                "rationale": c.rationale,
            }
            for c in cos
        ]

        DOCXGenerator.generate_course_outcomes_docx(
            subject_name=subject.name,
            course_code=subject.course_code,
            cos=cos_data,
            output_path=file_path,
        )

    elif source_type_normalized in ["LO", "LEARNING_OUTCOMES", "LO_REPORT"]:
        if not subject:
            raise HTTPException(status_code=404, detail="Subject not found")

        lo_res = await db.execute(
            select(LearningOutcome)
            .where(LearningOutcome.subject_id == subject.id, LearningOutcome.status != "ARCHIVED")
            .order_by(LearningOutcome.lo_code)
        )
        los = lo_res.scalars().all()
        if not los:
            raise HTTPException(status_code=404, detail="No Learning Outcomes found for this subject")

        # Map unit_id to unit_number
        u_res = await db.execute(select(SyllabusUnit))
        unit_lookup = {u.id: u.unit_number for u in u_res.scalars().all()}

        los_data = [
            {
                "lo_code": l.lo_code,
                "statement": l.statement,
                "unit_number": unit_lookup.get(l.unit_id, 1),
                "bloom_level": l.bloom_level,
                "bloom_order": l.bloom_order,
                "rationale": l.rationale,
            }
            for l in los
        ]

        DOCXGenerator.generate_learning_outcomes_docx(
            subject_name=subject.name,
            course_code=subject.course_code,
            los=los_data,
            output_path=file_path,
        )

    elif source_type_normalized in ["PO_PI", "CO_PO", "CO_PO_MATRIX", "PO_PI_REPORT"]:
        if not subject:
            raise HTTPException(status_code=404, detail="Subject not found")

        # POs
        po_res = await db.execute(select(ProgramOutcome).where(ProgramOutcome.is_active.is_(True)).order_by(ProgramOutcome.po_code))
        pos_db = po_res.scalars().all()
        pos_data = [{"po_code": p.po_code, "category": p.category or "PO", "statement": p.statement} for p in pos_db]

        # COs
        co_res = await db.execute(
            select(CourseOutcome).where(CourseOutcome.subject_id == subject.id, CourseOutcome.status != "ARCHIVED").order_by(CourseOutcome.co_code)
        )
        cos_db = co_res.scalars().all()
        cos_data = [{"co_code": c.co_code, "statement": c.statement} for c in cos_db]

        # COPOMappings
        m_res = await db.execute(select(COPOMapping).where(COPOMapping.subject_id == subject.id))
        mappings_db = m_res.scalars().all()
        # Lookup co_code and po_code
        co_map = {c.id: c.co_code for c in cos_db}
        po_map = {p.id: p.po_code for p in pos_db}
        mappings_data = [
            {
                "co_code": co_map.get(m.co_id, ""),
                "po_code": po_map.get(m.po_id, ""),
                "suggested_level": m.suggested_level,
                "approved_level": m.approved_level,
                "rationale": m.rationale,
            }
            for m in mappings_db
            if m.co_id in co_map and m.po_id in po_map
        ]

        DOCXGenerator.generate_copo_matrix_docx(
            subject_name=subject.name,
            course_code=subject.course_code,
            pos=pos_data,
            cos=cos_data,
            mappings=mappings_data,
            output_path=file_path,
        )

    elif source_type_normalized in ["OBE_MATRIX", "OBE_REPORT"]:
        if not subject:
            raise HTTPException(status_code=404, detail="Subject not found")

        # Traceability rows: CO -> LO -> PI -> PO
        co_res = await db.execute(
            select(CourseOutcome).where(CourseOutcome.subject_id == subject.id, CourseOutcome.status != "ARCHIVED").order_by(CourseOutcome.co_code)
        )
        cos = co_res.scalars().all()

        u_res = await db.execute(select(SyllabusUnit))
        unit_lookup = {u.id: u.unit_number for u in u_res.scalars().all()}

        lo_res = await db.execute(select(LearningOutcome).where(LearningOutcome.subject_id == subject.id, LearningOutcome.status != "ARCHIVED"))
        los = lo_res.scalars().all()
        lo_dict = {l.id: l for l in los}

        loco_res = await db.execute(select(LOCOMapping))
        loco_list = loco_res.scalars().all()

        lopi_res = await db.execute(select(LOPIMapping))
        lopi_list = lopi_res.scalars().all()

        pi_res = await db.execute(select(PerformanceIndicator))
        pi_dict = {pi.id: pi for pi in pi_res.scalars().all()}

        po_res = await db.execute(select(ProgramOutcome))
        po_dict = {po.id: po for po in po_res.scalars().all()}

        traceability_rows = []
        for co in cos:
            # Find mapped LOs
            mapped_lo_ids = [m.lo_id for m in loco_list if m.co_id == co.id]
            if not mapped_lo_ids:
                # Add bare CO row
                traceability_rows.append({
                    "co_code": co.co_code,
                    "unit_number": (co.supporting_units or [1])[0] if co.supporting_units else 1,
                    "lo_code": "-",
                    "lo_statement": "General Course Competency",
                    "bloom_level": co.bloom_level or "Apply",
                    "pi_code": "-",
                    "po_code": "-",
                    "level": 3,
                })
            else:
                for lo_id in mapped_lo_ids:
                    lo = lo_dict.get(lo_id)
                    if not lo:
                        continue
                    # Find mapped PIs
                    mapped_pis = [m for m in lopi_list if m.lo_id == lo.id]
                    if not mapped_pis:
                        traceability_rows.append({
                            "co_code": co.co_code,
                            "unit_number": unit_lookup.get(lo.unit_id, 1),
                            "lo_code": lo.lo_code,
                            "lo_statement": lo.statement,
                            "bloom_level": lo.bloom_level or "Understand",
                            "pi_code": "-",
                            "po_code": "-",
                            "level": 3,
                        })
                    else:
                        for lopi in mapped_pis:
                            pi = pi_dict.get(lopi.pi_id)
                            po = po_dict.get(pi.po_id) if pi else None
                            traceability_rows.append({
                                "co_code": co.co_code,
                                "unit_number": unit_lookup.get(lo.unit_id, 1),
                                "lo_code": lo.lo_code,
                                "lo_statement": lo.statement,
                                "bloom_level": lo.bloom_level or "Understand",
                                "pi_code": pi.pi_code if pi else "-",
                                "po_code": po.po_code if po else "-",
                                "level": lopi.level or 3,
                            })

        DOCXGenerator.generate_obe_matrix_docx(
            subject_name=subject.name,
            course_code=subject.course_code,
            traceability_rows=traceability_rows,
            output_path=file_path,
        )

    elif source_type_normalized in ["QUESTION_BANK", "QB", "QUESTIONS"]:
        if not subject:
            raise HTTPException(status_code=404, detail="Subject not found")

        q_stmt = select(Question).where(Question.subject_id == subject.id, Question.status != "ARCHIVED")
        if req.unit_filter is not None:
            q_stmt = q_stmt.where(Question.unit_number == req.unit_filter)
        if req.co_filter:
            q_stmt = q_stmt.where(Question.co_code == req.co_filter)

        q_stmt = q_stmt.order_by(Question.unit_number, Question.marks)
        q_res = await db.execute(q_stmt)
        questions_db = q_res.scalars().all()

        questions_data = [
            {
                "question_text": q.question_text,
                "marks": q.marks,
                "difficulty": q.difficulty,
                "bloom_level": q.bloom_level,
                "co_code": q.co_code,
                "lo_code": q.lo_code,
                "unit_number": q.unit_number,
                "question_type": q.question_type,
                "reference_answer": q.reference_answer,
                "marking_scheme": q.marking_scheme,
            }
            for q in questions_db
        ]

        DOCXGenerator.generate_question_bank_docx(
            subject_name=subject.name,
            course_code=subject.course_code,
            questions=questions_data,
            output_path=file_path,
            include_answers=req.include_answer_key or True,
        )

    elif source_type_normalized in ["COURSE_DOSSIER", "COURSE_FILE", "ALL"]:
        if not subject:
            raise HTTPException(status_code=404, detail="Subject not found")

        # Compile full course package
        # 1. Syllabus
        syl_res = await db.execute(select(Syllabus).where(Syllabus.subject_id == subject.id).order_by(Syllabus.version.desc()))
        syl = syl_res.scalars().first()
        syllabus_data = None
        if syl:
            u_res = await db.execute(select(SyllabusUnit).where(SyllabusUnit.syllabus_id == syl.id).order_by(SyllabusUnit.unit_number))
            units = []
            for u in u_res.scalars().all():
                t_res = await db.execute(select(Topic).where(Topic.unit_id == u.id).order_by(Topic.sequence_order))
                units.append({
                    "unit_number": u.unit_number,
                    "title": u.title,
                    "hours": u.hours or 8,
                    "topics": [t.name for t in t_res.scalars().all()],
                })
            syllabus_data = {"units": units}

        # 2. COs
        co_res = await db.execute(select(CourseOutcome).where(CourseOutcome.subject_id == subject.id, CourseOutcome.status != "ARCHIVED").order_by(CourseOutcome.co_code))
        cos_data = [{"co_code": c.co_code, "statement": c.statement, "bloom_level": c.bloom_level, "supporting_units": c.supporting_units} for c in co_res.scalars().all()]

        # 3. LOs
        u_res = await db.execute(select(SyllabusUnit))
        unit_lookup = {u.id: u.unit_number for u in u_res.scalars().all()}
        lo_res = await db.execute(select(LearningOutcome).where(LearningOutcome.subject_id == subject.id, LearningOutcome.status != "ARCHIVED").order_by(LearningOutcome.lo_code))
        los_data = [{"lo_code": l.lo_code, "statement": l.statement, "bloom_level": l.bloom_level, "unit_number": unit_lookup.get(l.unit_id, 1)} for l in lo_res.scalars().all()]

        # 4. CO-PO
        po_res = await db.execute(select(ProgramOutcome).where(ProgramOutcome.is_active.is_(True)).order_by(ProgramOutcome.po_code))
        pos_list = [{"po_code": p.po_code, "statement": p.statement} for p in po_res.scalars().all()]
        m_res = await db.execute(select(COPOMapping).where(COPOMapping.subject_id == subject.id))
        co_map = {c.id: c.co_code for c in co_res.scalars().all()}
        po_map = {p.id: p.po_code for p in po_res.scalars().all()}
        mappings_list = [{"co_code": co_map.get(m.co_id, ""), "po_code": po_map.get(m.po_id, ""), "approved_level": m.approved_level or m.suggested_level} for m in m_res.scalars().all() if m.co_id in co_map and m.po_id in po_map]
        copo_data = {"pos": pos_list, "mappings": mappings_list}

        # 5. AAP
        aap_res = await db.execute(select(AAPPlan).where(AAPPlan.subject_id == subject.id))
        aap = aap_res.scalars().first()
        aap_data = aap.plan_data if aap else None

        # 6. Questions
        q_res = await db.execute(select(Question).where(Question.subject_id == subject.id, Question.status != "ARCHIVED").order_by(Question.unit_number))
        questions_data = [{"question_text": q.question_text, "marks": q.marks, "bloom_level": q.bloom_level, "co_code": q.co_code} for q in q_res.scalars().all()]

        # 7. Exams
        ex_res = await db.execute(select(ExamPaper).where(ExamPaper.subject_id == subject.id, ExamPaper.status != "ARCHIVED"))
        exams_data = [{"title": e.title, "exam_type": e.exam_type, "total_marks": e.total_marks, "status": e.status} for e in ex_res.scalars().all()]

        # 8. Assignments
        asg_res = await db.execute(select(Assignment).where(Assignment.subject_id == subject.id, Assignment.status != "ARCHIVED"))
        assignments_data = [{"title": a.title, "total_marks": a.total_marks, "status": a.status} for a in asg_res.scalars().all()]

        DOCXGenerator.generate_course_dossier_docx(
            subject_info={
                "name": subject.name,
                "course_code": subject.course_code,
                "credits": subject.credits,
                "teaching_hours": subject.teaching_hours,
                "semester": subject.semester,
            },
            output_path=file_path,
            syllabus_data=syllabus_data,
            cos_data=cos_data,
            los_data=los_data,
            copo_data=copo_data,
            aap_data=aap_data,
            questions_data=questions_data,
            exams_data=exams_data,
            assignments_data=assignments_data,
        )

    else:
        raise HTTPException(status_code=400, detail=f"Unsupported export source_type: {req.source_type}")

    # Track export in DB
    export_record = DocumentExport(
        id=export_id,
        source_id=req.source_id,
        source_type=source_type_normalized,
        format=req.format,
        file_path=file_path,
        generated_by=current_user.id,
    )
    db.add(export_record)
    await db.commit()

    return DocumentExportResponse(
        export_id=export_id,
        source_id=req.source_id,
        source_type=source_type_normalized,
        format=req.format,
        filename=filename,
        download_url=f"/api/exports/{export_id}/download",
        created_at=datetime.now(timezone.utc),
    )


@router.get("/subjects/{subject_id}/export-inventory", response_model=ExportInventoryResponse)
async def get_subject_export_inventory(
    subject_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Returns availability and metadata of all exportable course documents for a subject."""
    s_res = await db.execute(select(Subject).where(Subject.id == subject_id))
    subject = s_res.scalar_one_or_none()
    if not subject:
        raise HTTPException(status_code=404, detail="Subject not found")

    # Syllabus
    syl_res = await db.execute(select(Syllabus).where(Syllabus.subject_id == subject_id).order_by(Syllabus.version.desc()))
    syl = syl_res.scalars().first()
    units_cnt = 0
    if syl:
        u_res = await db.execute(select(SyllabusUnit).where(SyllabusUnit.syllabus_id == syl.id))
        units_cnt = len(u_res.scalars().all())

    # COs
    co_res = await db.execute(select(CourseOutcome).where(CourseOutcome.subject_id == subject_id, CourseOutcome.status != "ARCHIVED"))
    cos = co_res.scalars().all()

    # LOs
    lo_res = await db.execute(select(LearningOutcome).where(LearningOutcome.subject_id == subject_id, LearningOutcome.status != "ARCHIVED"))
    los = lo_res.scalars().all()

    # CO-PO
    copo_res = await db.execute(select(COPOMapping).where(COPOMapping.subject_id == subject_id))
    copo_cnt = len(copo_res.scalars().all())

    # AAP
    aap_res = await db.execute(select(AAPPlan).where(AAPPlan.subject_id == subject_id))
    aap = aap_res.scalars().first()

    # QB
    qb_res = await db.execute(select(Question).where(Question.subject_id == subject_id, Question.status != "ARCHIVED"))
    questions = qb_res.scalars().all()

    # Exams
    ex_res = await db.execute(select(ExamPaper).where(ExamPaper.subject_id == subject_id, ExamPaper.status != "ARCHIVED").order_by(ExamPaper.created_at.desc()))
    exams = ex_res.scalars().all()
    exam_items = []
    for ex in exams:
        ak_res = await db.execute(select(AnswerKey).where(AnswerKey.exam_paper_id == ex.id))
        ak = ak_res.scalars().first()
        exam_items.append({
            "id": str(ex.id),
            "title": ex.title,
            "exam_type": ex.exam_type,
            "total_marks": ex.total_marks,
            "status": ex.status,
            "has_answer_key": ak is not None,
            "answer_key_id": str(ak.id) if ak else None,
        })

    # Assignments
    asg_res = await db.execute(select(Assignment).where(Assignment.subject_id == subject_id, Assignment.status != "ARCHIVED").order_by(Assignment.created_at.desc()))
    assignments = asg_res.scalars().all()
    asg_items = [
        {
            "id": str(a.id),
            "title": a.title,
            "total_marks": a.total_marks,
            "status": a.status,
        }
        for a in assignments
    ]

    items = {
        "course_dossier": ExportItemInfo(
            available=True,
            title="Complete Course File / NBA Dossier",
            description="All-in-one comprehensive dossier containing syllabus, COs, LOs, matrices, AAP, QB, and papers.",
            source_id=subject.id,
            source_type="COURSE_DOSSIER",
        ),
        "syllabus": ExportItemInfo(
            available=syl is not None,
            title="Course Syllabus & Modular Specification",
            description="Modular unit breakdown with contact hours, detailed topics, and textbooks.",
            count=units_cnt,
            status=syl.status if syl else "NOT_UPLOADED",
            source_id=syl.id if syl else subject.id,
            source_type="SYLLABUS",
        ),
        "course_outcomes": ExportItemInfo(
            available=len(cos) > 0,
            title="Course Outcomes & Bloom Taxonomy",
            description="Formally articulated Course Outcomes with Bloom cognitive ordering.",
            count=len(cos),
            source_id=subject.id,
            source_type="CO",
        ),
        "learning_outcomes": ExportItemInfo(
            available=len(los) > 0,
            title="Unit-Wise Learning Outcomes (LOs)",
            description="Granular lesson objectives structured by unit and cognitive complexity.",
            count=len(los),
            source_id=subject.id,
            source_type="LO",
        ),
        "copo_matrix": ExportItemInfo(
            available=copo_cnt > 0 or len(cos) > 0,
            title="CO-PO Articulation Matrix & Justifications",
            description="Correlation strengths (1-3) mapping COs to PO1-PO12 and PSOs with academic justifications.",
            count=copo_cnt,
            source_id=subject.id,
            source_type="PO_PI",
        ),
        "obe_matrix": ExportItemInfo(
            available=len(cos) > 0,
            title="Comprehensive OBE Traceability Matrix",
            description="Complete end-to-end alignment table: CO → Unit → LO → Bloom → PI → PO.",
            count=len(cos),
            source_id=subject.id,
            source_type="OBE_MATRIX",
        ),
        "aap": ExportItemInfo(
            available=aap is not None,
            title="Academic Activity Plan (AAP) / Lesson Plan",
            description="15-Week instructional roadmap matching teaching hours, topics, and CO mapping.",
            count=aap.total_weeks if aap else 0,
            status=aap.status if aap else "NOT_GENERATED",
            source_id=aap.id if aap else subject.id,
            source_type="AAP",
        ),
        "question_bank": ExportItemInfo(
            available=len(questions) > 0,
            title="Subject Question Bank Repository",
            description="Syllabus-grounded question repository with Bloom tags, marks, and model solutions.",
            count=len(questions),
            source_id=subject.id,
            source_type="QUESTION_BANK",
        ),
        "exams": ExportItemInfo(
            available=len(exams) > 0,
            title="Examination Papers (MSE & ESE)",
            description="Institutional question papers with sections, internal choices, and answer keys.",
            count=len(exams),
            source_id=subject.id,
            source_type="EXAM",
            sub_items=exam_items,
        ),
        "assignments": ExportItemInfo(
            available=len(assignments) > 0,
            title="Continuous Assessment Assignments",
            description="Structured homework and assignment sets mapped to syllabus modules.",
            count=len(assignments),
            source_id=subject.id,
            source_type="ASSIGNMENT",
            sub_items=asg_items,
        ),
    }

    return ExportInventoryResponse(
        subject_id=subject.id,
        subject_name=subject.name,
        course_code=subject.course_code,
        items=items,
    )


@router.get("/exports/{export_id}/download")
async def download_exported_document(
    export_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Download the generated export document."""
    res = await db.execute(select(DocumentExport).where(DocumentExport.id == export_id))
    exp = res.scalar_one_or_none()
    if not exp or not Path(exp.file_path).exists():
        raise HTTPException(status_code=404, detail="Export file not found")

    file_name = Path(exp.file_path).name
    return FileResponse(
        path=exp.file_path,
        filename=file_name,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{file_name}"'},
    )
