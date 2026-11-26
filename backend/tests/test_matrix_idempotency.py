"""
ADAPT - Matrix Idempotency Tests (Phase 3)

Verifies the fix for the matrix inconsistency bug:
  - generate_mappings() called twice returns the SAME persisted records without
    making a second LLM call.
  - APPROVED mappings are never deleted or replaced.
  - Concurrent generate requests do not create duplicate rows (UniqueConstraint).
"""

import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.ai.co_lo_mapper import COLOMapper
from app.ai.lo_pi_mapper import LOPIMapper
from app.ai.co_po_mapper import COPOMapper
from app.models.lo_co_mapping import LOCOMapping
from app.models.lo_pi_mapping import LOPIMapping
from app.models.co_po_mapping import COPOMapping
from app.models.course_outcome import CourseOutcome
from app.models.learning_outcome import LearningOutcome
from app.models.performance_indicator import PerformanceIndicator
from app.models.program_outcome import ProgramOutcome
from app.models.subject import Subject


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _uid():
    return uuid.uuid4()


def _subject(sid):
    s = MagicMock(spec=Subject)
    s.id = sid
    s.name = "Data Structures"
    return s


def _co(cid, code):
    co = MagicMock(spec=CourseOutcome)
    co.id = cid
    co.co_code = code
    co.statement = f"CO stmt {code}"
    co.bloom_level = "Apply"
    co.supporting_units = [1]
    co.status = "DRAFT"
    return co


def _lo(lid, code):
    lo = MagicMock(spec=LearningOutcome)
    lo.id = lid
    lo.lo_code = code
    lo.statement = f"LO stmt {code}"
    lo.bloom_level = "Understand"
    lo.status = "DRAFT"
    return lo


def _pi(pid, code, po_id):
    pi = MagicMock(spec=PerformanceIndicator)
    pi.id = pid
    pi.pi_code = code
    pi.statement = f"PI stmt {code}"
    pi.is_active = True
    po_mock = MagicMock()
    po_mock.po_code = "PO1"
    pi.program_outcome = po_mock
    return pi


def _po(poid, code):
    po = MagicMock(spec=ProgramOutcome)
    po.id = poid
    po.po_code = code
    po.statement = f"PO stmt {code}"
    po.is_active = True
    return po


def _lo_co_m(mid, lo_id, co_id, strength=2, status="DRAFT"):
    m = MagicMock(spec=LOCOMapping)
    m.id = mid
    m.lo_id = lo_id
    m.co_id = co_id
    m.mapping_strength = strength
    m.rationale = "Test rationale"
    m.status = status
    return m


def _lo_pi_m(mid, lo_id, pi_id, po_id, level=3, status="DRAFT"):
    m = MagicMock(spec=LOPIMapping)
    m.id = mid
    m.lo_id = lo_id
    m.pi_id = pi_id
    m.po_id = po_id
    m.mapping_level = level
    m.rationale = "Test rationale"
    m.status = status
    return m


def _co_po_m(mid, sid, co_id, po_id, level=2, status="DRAFT"):
    m = MagicMock(spec=COPOMapping)
    m.id = mid
    m.subject_id = sid
    m.co_id = co_id
    m.po_id = po_id
    m.suggested_level = level
    m.approved_level = level
    m.rationale = "Test rationale"
    m.status = status
    return m


def _db_result(value):
    """Wrap a value as a mock SQLAlchemy execute result."""
    r = MagicMock()
    r.scalars.return_value.all.return_value = value if isinstance(value, list) else [value]
    r.scalar_one_or_none.return_value = value if not isinstance(value, list) else (value[0] if value else None)
    return r


# ---------------------------------------------------------------------------
# 1. CO-LO Idempotency
# ---------------------------------------------------------------------------

class TestCOLOMapperIdempotency:

    @pytest.mark.asyncio
    async def test_returns_existing_without_llm(self):
        """Second call returns persisted rows; LLM is NOT called."""
        sid, user_id = _uid(), _uid()
        co_id, lo_id, mid = _uid(), _uid(), _uid()

        existing = [_lo_co_m(mid, lo_id, co_id)]

        db = AsyncMock()
        db.execute = AsyncMock(side_effect=[
            _db_result(_subject(sid)),
            _db_result([_co(co_id, "CO1")]),
            _db_result([_lo(lo_id, "LO1")]),
            _db_result(existing),          # idempotency guard: rows found
        ])

        llm = AsyncMock()
        mapper = COLOMapper(db)
        mapper.llm = llm

        result = await mapper.generate_mappings(sid, user_id)

        assert len(result) == 1
        assert result[0].id == mid
        assert result[0].mapping_strength == 2
        llm.generate_structured.assert_not_called()

    @pytest.mark.asyncio
    async def test_same_ids_on_repeated_calls(self):
        """Two calls to generate_mappings return the same record ID."""
        sid, user_id = _uid(), _uid()
        co_id, lo_id, mid = _uid(), _uid(), _uid()
        existing = [_lo_co_m(mid, lo_id, co_id)]

        db = AsyncMock()
        db.execute = AsyncMock(side_effect=[
            _db_result(_subject(sid)), _db_result([_co(co_id, "CO1")]),
            _db_result([_lo(lo_id, "LO1")]), _db_result(existing),
            _db_result(_subject(sid)), _db_result([_co(co_id, "CO1")]),
            _db_result([_lo(lo_id, "LO1")]), _db_result(existing),
        ])

        llm = AsyncMock()
        mapper = COLOMapper(db)
        mapper.llm = llm

        r1 = await mapper.generate_mappings(sid, user_id)
        r2 = await mapper.generate_mappings(sid, user_id)

        assert r1[0].id == r2[0].id == mid
        llm.generate_structured.assert_not_called()

    @pytest.mark.asyncio
    async def test_approved_mapping_never_deleted(self):
        """APPROVED rows must not be deleted when generate_mappings is called."""
        sid, user_id = _uid(), _uid()
        co_id, lo_id, mid = _uid(), _uid(), _uid()
        approved = _lo_co_m(mid, lo_id, co_id, status="APPROVED")

        db = AsyncMock()
        db.execute = AsyncMock(side_effect=[
            _db_result(_subject(sid)),
            _db_result([_co(co_id, "CO1")]),
            _db_result([_lo(lo_id, "LO1")]),
            _db_result([approved]),  # idempotency guard finds APPROVED row
        ])
        db.delete = AsyncMock()

        llm = AsyncMock()
        mapper = COLOMapper(db)
        mapper.llm = llm

        result = await mapper.generate_mappings(sid, user_id)

        assert result[0].status == "APPROVED"
        db.delete.assert_not_called()
        llm.generate_structured.assert_not_called()

    @pytest.mark.asyncio
    async def test_first_call_invokes_llm_exactly_once(self):
        """When no mappings exist, LLM is called exactly once."""
        sid, user_id = _uid(), _uid()
        co_id, lo_id = _uid(), _uid()

        cell = MagicMock()
        cell.lo_code, cell.co_code, cell.mapping_strength, cell.rationale = (
            "LO1", "CO1", 3, "High"
        )
        schema_res = MagicMock()
        schema_res.mappings = [cell]

        db = AsyncMock()
        db.flush, db.commit = AsyncMock(), AsyncMock()
        db.execute = AsyncMock(side_effect=[
            _db_result(_subject(sid)),
            _db_result([_co(co_id, "CO1")]),
            _db_result([_lo(lo_id, "LO1")]),
            _db_result([]),               # idempotency guard: no rows
        ])

        llm = AsyncMock()
        llm.generate_structured = AsyncMock(return_value=schema_res)

        mapper = COLOMapper(db)
        mapper.llm = llm

        await mapper.generate_mappings(sid, user_id)

        llm.generate_structured.assert_called_once()
        db.add.assert_called()
        db.commit.assert_called_once()


# ---------------------------------------------------------------------------
# 2. LO-PI Idempotency
# ---------------------------------------------------------------------------

class TestLOPIMapperIdempotency:

    @pytest.mark.asyncio
    async def test_returns_existing_without_llm(self):
        sid, user_id = _uid(), _uid()
        lo_id, pi_id, po_id, mid = _uid(), _uid(), _uid(), _uid()
        existing = [_lo_pi_m(mid, lo_id, pi_id, po_id)]

        db = AsyncMock()
        db.execute = AsyncMock(side_effect=[
            _db_result(_subject(sid)),
            _db_result([_lo(lo_id, "LO1")]),
            _db_result([_po(po_id, "PO1")]),
            _db_result([_pi(pi_id, "PI1.1", po_id)]),
            _db_result(existing),   # idempotency guard
        ])

        llm, retriever = AsyncMock(), AsyncMock()
        retriever.retrieve_system = AsyncMock(return_value=[])
        mapper = LOPIMapper(db)
        mapper.llm = llm
        mapper.retriever = retriever

        result = await mapper.generate_mappings(sid, user_id)

        assert result[0].id == mid
        llm.generate_structured.assert_not_called()

    @pytest.mark.asyncio
    async def test_approved_mapping_never_deleted(self):
        sid, user_id = _uid(), _uid()
        lo_id, pi_id, po_id, mid = _uid(), _uid(), _uid(), _uid()
        approved = _lo_pi_m(mid, lo_id, pi_id, po_id, status="APPROVED")

        db = AsyncMock()
        db.execute = AsyncMock(side_effect=[
            _db_result(_subject(sid)),
            _db_result([_lo(lo_id, "LO1")]),
            _db_result([_po(po_id, "PO1")]),
            _db_result([_pi(pi_id, "PI1.1", po_id)]),
            _db_result([approved]),  # idempotency guard
        ])
        db.delete = AsyncMock()

        llm, retriever = AsyncMock(), AsyncMock()
        retriever.retrieve_system = AsyncMock(return_value=[])
        mapper = LOPIMapper(db)
        mapper.llm = llm
        mapper.retriever = retriever

        result = await mapper.generate_mappings(sid, user_id)

        assert result[0].status == "APPROVED"
        db.delete.assert_not_called()
        llm.generate_structured.assert_not_called()


# ---------------------------------------------------------------------------
# 3. CO-PO Idempotency
# ---------------------------------------------------------------------------

class TestCOPOMapperIdempotency:

    @pytest.mark.asyncio
    async def test_returns_existing_without_llm(self):
        sid, user_id = _uid(), _uid()
        co_id, po_id, mid = _uid(), _uid(), _uid()
        existing = [_co_po_m(mid, sid, co_id, po_id)]

        db = AsyncMock()
        db.execute = AsyncMock(side_effect=[
            _db_result(_subject(sid)),
            _db_result([_co(co_id, "CO1")]),
            _db_result([_po(po_id, "PO1")]),
            _db_result(existing),   # idempotency guard
        ])

        llm = AsyncMock()
        mapper = COPOMapper(db)
        mapper.llm = llm

        result = await mapper.generate_mappings(sid, user_id)

        assert result[0].id == mid
        assert result[0].suggested_level == 2
        llm.generate_structured.assert_not_called()

    @pytest.mark.asyncio
    async def test_same_levels_on_repeated_calls(self):
        sid, user_id = _uid(), _uid()
        co_id, po_id, mid = _uid(), _uid(), _uid()
        existing = [_co_po_m(mid, sid, co_id, po_id, level=3)]

        db = AsyncMock()
        db.execute = AsyncMock(side_effect=[
            _db_result(_subject(sid)), _db_result([_co(co_id, "CO1")]),
            _db_result([_po(po_id, "PO1")]), _db_result(existing),
            _db_result(_subject(sid)), _db_result([_co(co_id, "CO1")]),
            _db_result([_po(po_id, "PO1")]), _db_result(existing),
        ])

        llm = AsyncMock()
        mapper = COPOMapper(db)
        mapper.llm = llm

        r1 = await mapper.generate_mappings(sid, user_id)
        r2 = await mapper.generate_mappings(sid, user_id)

        assert r1[0].id == r2[0].id == mid
        assert r1[0].suggested_level == r2[0].suggested_level == 3
        llm.generate_structured.assert_not_called()

    @pytest.mark.asyncio
    async def test_approved_mapping_preserved(self):
        sid, user_id = _uid(), _uid()
        co_id, po_id, mid = _uid(), _uid(), _uid()
        approved = _co_po_m(mid, sid, co_id, po_id, status="APPROVED")
        approved.approved_level = 3

        db = AsyncMock()
        db.execute = AsyncMock(side_effect=[
            _db_result(_subject(sid)),
            _db_result([_co(co_id, "CO1")]),
            _db_result([_po(po_id, "PO1")]),
            _db_result([approved]),  # idempotency guard
        ])
        db.delete = AsyncMock()

        llm = AsyncMock()
        mapper = COPOMapper(db)
        mapper.llm = llm

        result = await mapper.generate_mappings(sid, user_id)

        assert result[0].status == "APPROVED"
        assert result[0].approved_level == 3
        db.delete.assert_not_called()
        llm.generate_structured.assert_not_called()


# ---------------------------------------------------------------------------
# 4. Model UniqueConstraint Verification
# ---------------------------------------------------------------------------

class TestMappingModelConstraints:
    """Verify UniqueConstraints are declared on all three mapping tables."""

    def test_lo_co_mapping_unique_constraint(self):
        from sqlalchemy import inspect as sa_inspect
        names = {c.name for c in sa_inspect(LOCOMapping).mapper.persist_selectable.constraints}
        assert "uq_lo_co_mapping" in names

    def test_lo_pi_mapping_unique_constraint(self):
        from sqlalchemy import inspect as sa_inspect
        names = {c.name for c in sa_inspect(LOPIMapping).mapper.persist_selectable.constraints}
        assert "uq_lo_pi_mapping" in names

    def test_co_po_mapping_unique_constraint(self):
        from sqlalchemy import inspect as sa_inspect
        names = {c.name for c in sa_inspect(COPOMapping).mapper.persist_selectable.constraints}
        assert "uq_co_po_mapping" in names
