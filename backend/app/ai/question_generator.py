"""
ADAPT — Question Generator Engine

Generates grounded questions using RAG, classifies Bloom levels,
checks duplicates against the existing question bank, and stores metadata.

Blueprint generation supports:
  - Multi-unit selection (faculty picks specific units)
  - Marks × count configuration (2M, 5M, 10M)
  - Request-scoped optional files (additional reference material)
  - RAG-grounded context from syllabus and approved question bank
"""

from typing import Any, Dict, List, Optional
from uuid import UUID
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.bloom_classifier import LLMBloomClassifier
from app.ai.factory import get_llm_provider, get_provider_model_name
from app.ai.prompts.question_generation import (
    QUESTION_GENERATION_SYSTEM_PROMPT,
    QUESTION_GENERATION_USER_PROMPT,
)
from app.core.exceptions import LLMError, NotFoundError
from app.core.logging import get_logger
from app.models.generation_run import GenerationRun
from app.models.question import Question
from app.models.subject import Subject
from app.rag.context_assembler import ContextAssembler
from app.rag.request_documents import RequestDocumentManager
from app.rag.retriever import VectorRetriever
from app.schemas.question import (
    QuestionBatchGenerationSchema,
    QuestionGenerateRequest,
)
from app.validators.duplicate_detector import DuplicateDetector

logger = get_logger("ai.question_generator")


class QuestionGenerator:
    """Generates syllabus-grounded questions with Bloom validation and duplicate detection."""

    def __init__(self, db: AsyncSession, provider_name: Optional[str] = None):
        self.db = db
        self.provider_name = provider_name
        self.llm = get_llm_provider(provider_name)
        self.retriever = VectorRetriever(db)
        self.bloom_classifier = LLMBloomClassifier(provider_name=provider_name)

    async def generate_questions(
        self,
        subject_id: UUID,
        user_id: UUID,
        request: QuestionGenerateRequest,
        generation_run_id: Optional[str] = None,
    ) -> List[Question]:
        if request and request.ai_model:
            self.llm = get_llm_provider(request.ai_model)
            self.bloom_classifier = LLMBloomClassifier(provider_name=request.ai_model)
        # 1. Fetch Subject
        s_res = await self.db.execute(select(Subject).where(Subject.id == subject_id))
        subject = s_res.scalar_one_or_none()
        if not subject:
            raise NotFoundError("Subject", str(subject_id))

        # 2. Retrieve relevant context via RAG (subject syllabus + optional request scope)
        query_parts = [subject.name]
        if request.topic:
            query_parts.append(request.topic)
        if request.unit_number:
            query_parts.append(f"Unit {request.unit_number}")
        query_str = " ".join(query_parts)

        chunks = await self.retriever.retrieve(
            query=query_str,
            subject_id=subject_id,
            unit_number=request.unit_number,
            top_k=5,
        )

        # Also retrieve request-scoped optional files if provided
        request_chunks = []
        if generation_run_id:
            request_chunks = await self.retriever.retrieve_request_scoped(
                query=query_str,
                generation_run_id=generation_run_id,
                top_k=3,
            )

        all_chunks = chunks + request_chunks
        context_str = ContextAssembler.assemble_context(all_chunks, max_characters=6000)

        # 3. Prompt LLM
        prompt = QUESTION_GENERATION_USER_PROMPT.format(
            count=request.count or 3,
            subject_name=subject.name,
            unit_spec=f"Unit {request.unit_number}" if request.unit_number else "Any Unit",
            topic_spec=request.topic or "Any core topic in unit",
            co_spec=request.co_code or "Applicable CO",
            bloom_spec=request.bloom_level or "Appropriate cognitive level",
            difficulty_spec=request.difficulty or "MEDIUM",
            marks_spec=request.marks or 5,
            type_spec=request.question_type or "DESCRIPTIVE",
            custom_guidelines=f"Additional Requirements: {request.custom_guidelines}" if request.custom_guidelines else "",
            retrieved_context=context_str,
        )

        gen_run = GenerationRun(
            subject_id=subject_id,
            triggered_by=user_id,
            operation="QUESTION_GENERATION",
            model_used=get_provider_model_name(self.llm),
            input_params=request.model_dump(),
            retrieved_documents=[str(c.chunk_id) for c in all_chunks],
            status="RUNNING",
        )
        self.db.add(gen_run)
        await self.db.flush()

        try:
            batch_result = await self.llm.generate_structured(
                prompt=prompt,
                schema=QuestionBatchGenerationSchema,
                system_prompt=QUESTION_GENERATION_SYSTEM_PROMPT,
            )

            # Fetch existing questions in bank for duplicate checking
            existing_q_res = await self.db.execute(
                select(Question.question_text).where(Question.subject_id == subject_id)
            )
            existing_texts = [row[0] for row in existing_q_res.all()]

            created_questions: List[Question] = []
            for item in batch_result.questions:
                # 4. Duplicate Detection Check
                dup_result = await DuplicateDetector.check_duplicates_against_bank(
                    item.question_text, existing_texts
                )
                if dup_result.is_duplicate:
                    logger.info(f"Skipping duplicate question (sim: {dup_result.similarity_score}): {item.question_text[:60]}")
                    continue

                # 5. Bloom cognitive classification
                bloom_res = await self.bloom_classifier.classify(item.question_text)

                q_obj = Question(
                    subject_id=subject_id,
                    generation_run_id=gen_run.id,
                    question_text=item.question_text,
                    question_type=item.question_type or request.question_type or "DESCRIPTIVE",
                    marks=item.marks or request.marks or 5,
                    difficulty=item.difficulty or request.difficulty or "MEDIUM",
                    bloom_level=bloom_res.level,
                    bloom_confidence=bloom_res.confidence,
                    co_code=item.co_code or request.co_code,
                    unit_number=item.unit_number or request.unit_number,
                    topic=item.topic or request.topic,
                    reference_answer=item.reference_answer,
                    marking_scheme=item.marking_scheme,
                    source_context={"retrieved_chunk_count": len(all_chunks), "similarity_score": dup_result.similarity_score},
                    status="DRAFT",
                    version=1,
                )
                self.db.add(q_obj)
                created_questions.append(q_obj)
                existing_texts.append(item.question_text)

            gen_run.status = "COMPLETED"
            await self.db.commit()
            return created_questions

        except Exception as e:
            gen_run.status = "FAILED"
            gen_run.error_message = str(e)
            await self.db.commit()
            logger.error(f"Question generation failed: {e}")
            raise LLMError(f"Failed to generate questions: {str(e)}")

    async def generate_from_blueprint(
        self,
        subject_id: UUID,
        user_id: UUID,
        blueprint,  # QuestionBankBlueprintRequest
    ) -> List[Question]:
        """Generate questions from a structured marks × count blueprint.
        
        Supports:
        - Multi-unit selection: questions distributed across selected units
        - Request-scoped optional files: ingested before generation
        - Marks × count configs: 2M, 5M, 10M question types
        - Duplicate detection across all generated questions
        
        Example: units=[1,3], mark_configs=[{marks:2, count:10}, {marks:5, count:5}]
        → 10 questions × 2M + 5 questions × 5M = 45 marks total
        """
        # Step A: Create top-level generation run for this blueprint session
        if getattr(blueprint, "ai_model", None):
            self.llm = get_llm_provider(blueprint.ai_model)
            self.bloom_classifier = LLMBloomClassifier(provider_name=blueprint.ai_model)

        gen_run_master = GenerationRun(
            subject_id=subject_id,
            triggered_by=user_id,
            operation="QUESTION_BANK_BLUEPRINT",
            model_used=get_provider_model_name(self.llm),
            input_params={
                "units": blueprint.units,
                "mark_configs": [{"marks": mc.marks, "count": mc.count} for mc in blueprint.mark_configs],
                "total_marks": blueprint.total_marks,
                "total_questions": blueprint.total_questions,
                "has_additional_files": bool(getattr(blueprint, "additional_file_paths", [])),
            },
            status="RUNNING",
        )
        self.db.add(gen_run_master)
        await self.db.flush()
        await self.db.refresh(gen_run_master)

        # Step B: Ingest request-scoped optional files if provided
        generation_run_id = str(gen_run_master.id)
        additional_file_paths = getattr(blueprint, "additional_file_paths", [])
        if additional_file_paths:
            req_doc_mgr = RequestDocumentManager(self.db)
            ingest_result = await req_doc_mgr.ingest_request_files(
                file_paths=additional_file_paths,
                generation_run_id=generation_run_id,
                subject_id=subject_id,
            )
            logger.info(
                f"QB Blueprint: Ingested {ingest_result['total_chunks']} chunks "
                f"from {len(additional_file_paths)} optional file(s)"
            )

        all_questions: List[Question] = []

        # Step C: Determine unit distribution across mark configs
        units = blueprint.units if blueprint.units else []
        n_units = len(units) if units else 1

        for mc in blueprint.mark_configs:
            # Determine question type from mark level
            if mc.marks <= 2:
                q_type = "SHORT"
            elif mc.marks <= 5:
                q_type = "DESCRIPTIVE"
            else:
                q_type = "LONG"

            if units and n_units > 1:
                # Distribute questions across selected units
                questions_per_unit = mc.count // n_units
                remainder = mc.count % n_units

                for unit_idx, unit_num in enumerate(units):
                    unit_count = questions_per_unit + (1 if unit_idx < remainder else 0)
                    if unit_count == 0:
                        continue

                    req = QuestionGenerateRequest(
                        unit_number=unit_num,
                        co_code=blueprint.cos[0] if len(blueprint.cos) == 1 else None,
                        bloom_level=blueprint.bloom_levels[0] if len(blueprint.bloom_levels) == 1 else None,
                        difficulty=blueprint.difficulty if blueprint.difficulty != "MIXED" else "MEDIUM",
                        marks=mc.marks,
                        question_type=q_type,
                        count=unit_count,
                        custom_guidelines=blueprint.custom_guidelines,
                    )
                    batch = await self.generate_questions(
                        subject_id, user_id, req,
                        generation_run_id=generation_run_id if additional_file_paths else None,
                    )
                    all_questions.extend(batch)
            else:
                # Single unit or no unit filter
                single_unit = units[0] if units else None
                req = QuestionGenerateRequest(
                    unit_number=single_unit,
                    co_code=blueprint.cos[0] if len(blueprint.cos) == 1 else None,
                    bloom_level=blueprint.bloom_levels[0] if len(blueprint.bloom_levels) == 1 else None,
                    difficulty=blueprint.difficulty if blueprint.difficulty != "MIXED" else "MEDIUM",
                    marks=mc.marks,
                    question_type=q_type,
                    count=mc.count,
                    custom_guidelines=blueprint.custom_guidelines,
                )
                batch = await self.generate_questions(
                    subject_id, user_id, req,
                    generation_run_id=generation_run_id if additional_file_paths else None,
                )
                all_questions.extend(batch)

        gen_run_master.status = "COMPLETED"
        gen_run_master.input_params = {
            **gen_run_master.input_params,
            "questions_generated": len(all_questions),
        }
        await self.db.commit()

        logger.info(
            f"QB Blueprint complete: {len(all_questions)} questions generated "
            f"({blueprint.total_marks} total marks, units={units})"
        )
        return all_questions
