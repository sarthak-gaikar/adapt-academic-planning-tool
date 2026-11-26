"""
ADAPT — Institutional Mappings & Consistency Verification Test Suite

Tests all requirements:
1. Consistency across repeated requests (identical records, stable IDs, no unnecessary LLM calls).
2. Explicit regeneration preserves APPROVED mappings.
3. CO-LO matrix representation (COs as rows, matched LO identifiers as comma-separated list).
4. LO-PI mapping includes relevant PIs with IDs, Bloom taxonomy levels, and descriptions.
5. CO-PO matrix derivation via CO→LO→PI→PO chain with institutional count normalization.
6. Institutional knowledge base (po_pi_mapping.pdf) parsing and approved relationships.
"""

import uuid
from unittest.mock import AsyncMock, MagicMock
import pytest

from app.ai.co_lo_mapper import COLOMapper
from app.ai.lo_pi_mapper import LOPIMapper
from app.ai.co_po_mapper import COPOMapper
from app.models.co_po_mapping import COPOMapping
from app.models.course_outcome import CourseOutcome
from app.models.learning_outcome import LearningOutcome
from app.models.lo_co_mapping import LOCOMapping
from app.models.lo_pi_mapping import LOPIMapping
from app.models.performance_indicator import PerformanceIndicator
from app.models.program_outcome import ProgramOutcome
from app.models.subject import Subject
from app.rag.institutional_service import (
    PO_SHORT_LABELS,
    get_institutional_po_for_pi,
    parse_po_pi_mapping_pdf,
)
from app.schemas.co_lo import CORowItem, COLOMatrixResponse
from app.schemas.lo_pi import PIDetailItem, LOPIMatrixResponse
from app.schemas.co_po import COPOMatrixResponse, POHeaderItem


def _uid():
    return uuid.uuid4()


def _db_result(value):
    r = MagicMock()
    r.scalars.return_value.all.return_value = value if isinstance(value, list) else [value]
    r.scalar_one_or_none.return_value = value if not isinstance(value, list) else (value[0] if value else None)
    return r


class TestInstitutionalConsistencyAndIdempotency:
    """Verifies that repeated requests return identical mappings and scores without LLM calls."""

    @pytest.mark.asyncio
    async def test_colo_repeated_requests_identical_no_llm(self):
        sid, uid = _uid(), _uid()
        co_id, lo_id, mid = _uid(), _uid(), _uid()
        existing = [
            LOCOMapping(
                id=mid,
                lo_id=lo_id,
                co_id=co_id,
                mapping_strength=2,
                status="DRAFT",
            )
        ]

        db = AsyncMock()
        db.execute = AsyncMock(side_effect=[
            _db_result(MagicMock(spec=Subject, id=sid, name="NLP")),
            _db_result([MagicMock(spec=CourseOutcome, id=co_id, co_code="CO1", bloom_level="Apply", supporting_units=[1])]),
            _db_result([MagicMock(spec=LearningOutcome, id=lo_id, lo_code="1.1", bloom_level="Remember")]),
            _db_result(existing),
            # Second call
            _db_result(MagicMock(spec=Subject, id=sid, name="NLP")),
            _db_result([MagicMock(spec=CourseOutcome, id=co_id, co_code="CO1", bloom_level="Apply", supporting_units=[1])]),
            _db_result([MagicMock(spec=LearningOutcome, id=lo_id, lo_code="1.1", bloom_level="Remember")]),
            _db_result(existing),
        ])

        llm = AsyncMock()
        mapper = COLOMapper(db)
        mapper.llm = llm

        r1 = await mapper.generate_mappings(sid, uid)
        r2 = await mapper.generate_mappings(sid, uid)

        assert len(r1) == len(r2) == 1
        assert r1[0].id == r2[0].id == mid
        assert r1[0].mapping_strength == r2[0].mapping_strength == 2
        llm.generate_structured.assert_not_called()

    @pytest.mark.asyncio
    async def test_lopi_repeated_requests_identical_no_llm(self):
        sid, uid = _uid(), _uid()
        lo_id, pi_id, po_id, mid = _uid(), _uid(), _uid(), _uid()
        existing = [
            LOPIMapping(
                id=mid,
                lo_id=lo_id,
                pi_id=pi_id,
                po_id=po_id,
                mapping_level=3,
                status="DRAFT",
            )
        ]

        db = AsyncMock()
        db.execute = AsyncMock(side_effect=[
            _db_result(MagicMock(spec=Subject, id=sid, name="NLP")),
            _db_result([MagicMock(spec=LearningOutcome, id=lo_id, lo_code="1.1", bloom_level="Remember")]),
            _db_result([MagicMock(spec=ProgramOutcome, id=po_id, po_code="PO1")]),
            _db_result([MagicMock(spec=PerformanceIndicator, id=pi_id, pi_code="1.4.1", po_id=po_id)]),
            _db_result(existing),
            # Second call
            _db_result(MagicMock(spec=Subject, id=sid, name="NLP")),
            _db_result([MagicMock(spec=LearningOutcome, id=lo_id, lo_code="1.1", bloom_level="Remember")]),
            _db_result([MagicMock(spec=ProgramOutcome, id=po_id, po_code="PO1")]),
            _db_result([MagicMock(spec=PerformanceIndicator, id=pi_id, pi_code="1.4.1", po_id=po_id)]),
            _db_result(existing),
        ])

        llm = AsyncMock()
        mapper = LOPIMapper(db)
        mapper.llm = llm

        r1 = await mapper.generate_mappings(sid, uid)
        r2 = await mapper.generate_mappings(sid, uid)

        assert len(r1) == len(r2) == 1
        assert r1[0].id == r2[0].id == mid
        assert r1[0].mapping_level == r2[0].mapping_level == 3
        llm.generate_structured.assert_not_called()

    @pytest.mark.asyncio
    async def test_copo_repeated_requests_identical_no_llm(self):
        sid, uid = _uid(), _uid()
        co_id, po_id, mid = _uid(), _uid(), _uid()
        existing = [
            COPOMapping(
                id=mid,
                subject_id=sid,
                co_id=co_id,
                po_id=po_id,
                suggested_level=7,
                approved_level=7,
                contribution_count=7,
                total_contributions=53,
                status="DRAFT",
            )
        ]

        db = AsyncMock()
        db.execute = AsyncMock(side_effect=[
            _db_result(MagicMock(spec=Subject, id=sid, name="NLP")),
            _db_result([MagicMock(spec=CourseOutcome, id=co_id, co_code="CO1")]),
            _db_result([MagicMock(spec=ProgramOutcome, id=po_id, po_code="PO1")]),
            _db_result(existing),
            # Second call
            _db_result(MagicMock(spec=Subject, id=sid, name="NLP")),
            _db_result([MagicMock(spec=CourseOutcome, id=co_id, co_code="CO1")]),
            _db_result([MagicMock(spec=ProgramOutcome, id=po_id, po_code="PO1")]),
            _db_result(existing),
        ])

        llm = AsyncMock()
        mapper = COPOMapper(db)
        mapper.llm = llm

        r1 = await mapper.generate_mappings(sid, uid)
        r2 = await mapper.generate_mappings(sid, uid)

        assert len(r1) == len(r2) == 1
        assert r1[0].id == r2[0].id == mid
        assert r1[0].contribution_count == r2[0].contribution_count == 7
        assert r1[0].total_contributions == r2[0].total_contributions == 53
        llm.generate_structured.assert_not_called()


class TestExplicitRegenerationPreservesApproved:
    """Verifies that explicit regeneration preserves approved mappings."""

    @pytest.mark.asyncio
    async def test_colo_explicit_regenerate_preserves_approved(self):
        sid, uid = _uid(), _uid()
        co_id, lo_id, app_mid, draft_mid = _uid(), _uid(), _uid(), _uid()

        approved = LOCOMapping(
            id=app_mid,
            lo_id=lo_id,
            co_id=co_id,
            mapping_strength=3,
            status="APPROVED",
        )
        draft = LOCOMapping(
            id=draft_mid,
            lo_id=lo_id,
            co_id=_uid(),
            mapping_strength=1,
            status="DRAFT",
        )

        db = AsyncMock()
        db.execute = AsyncMock(side_effect=[
            _db_result(MagicMock(spec=Subject, id=sid, name="NLP")),
            _db_result([MagicMock(spec=CourseOutcome, id=co_id, co_code="CO1", bloom_level="Apply", supporting_units=[1])]),
            _db_result([MagicMock(spec=LearningOutcome, id=lo_id, lo_code="1.1", bloom_level="Remember")]),
            _db_result([approved, draft]),
        ])
        db.delete = AsyncMock()
        db.flush = AsyncMock()
        db.commit = AsyncMock()

        cell = MagicMock()
        cell.lo_code, cell.co_code, cell.mapping_strength, cell.rationale = "1.1", "CO1", 2, "Test"
        schema_res = MagicMock()
        schema_res.mappings = [cell]

        llm = AsyncMock()
        llm.generate_structured = AsyncMock(return_value=schema_res)

        mapper = COLOMapper(db)
        mapper.llm = llm

        # Explicit regeneration
        result = await mapper.generate_mappings(sid, uid, regenerate=True)

        # Approved mapping is preserved
        approved_in_result = [m for m in result if m.id == app_mid]
        assert len(approved_in_result) == 1
        assert approved_in_result[0].status == "APPROVED"
        assert approved_in_result[0].mapping_strength == 3
        # Draft was deleted
        db.delete.assert_called_with(draft)


class TestInstitutionalCOPOMatrixDerivation:
    """Verifies institutional derivation CO→LO→PI→PO with count normalization (Screenshot 2)."""

    @pytest.mark.asyncio
    async def test_deterministic_institutional_derivation(self):
        sid, uid = _uid(), _uid()
        co1_id, co2_id = _uid(), _uid()
        lo1_id, lo2_id, lo3_id = _uid(), _uid(), _uid()
        po1_id, po2_id, po12_id = _uid(), _uid(), _uid()
        pi1_id, pi2_id, pi12_id = _uid(), _uid(), _uid()

        # Subject, COs, POs
        subj = MagicMock(spec=Subject, id=sid, name="NLP")
        co1 = MagicMock(spec=CourseOutcome, id=co1_id, co_code="CO1")
        co2 = MagicMock(spec=CourseOutcome, id=co2_id, co_code="CO2")
        po1 = MagicMock(spec=ProgramOutcome, id=po1_id, po_code="PO1")
        po2 = MagicMock(spec=ProgramOutcome, id=po2_id, po_code="PO2")
        po12 = MagicMock(spec=ProgramOutcome, id=po12_id, po_code="PO12")

        # LOs
        lo1 = MagicMock(spec=LearningOutcome, id=lo1_id, lo_code="1.1")
        lo2 = MagicMock(spec=LearningOutcome, id=lo2_id, lo_code="1.2")
        lo3 = MagicMock(spec=LearningOutcome, id=lo3_id, lo_code="1.3")

        # CO-LO mappings: CO1 -> LO1, LO2; CO2 -> LO3
        m_co1_lo1 = MagicMock(spec=LOCOMapping, co_id=co1_id, lo_id=lo1_id, mapping_strength=2)
        m_co1_lo2 = MagicMock(spec=LOCOMapping, co_id=co1_id, lo_id=lo2_id, mapping_strength=2)
        m_co2_lo3 = MagicMock(spec=LOCOMapping, co_id=co2_id, lo_id=lo3_id, mapping_strength=2)

        # LO-PI mappings:
        # LO1 -> PI (PO1), PI (PO12)
        # LO2 -> PI (PO1), PI (PO2)
        # LO3 -> PI (PO1), PI (PO2)
        lpm1 = MagicMock(spec=LOPIMapping, lo_id=lo1_id, po_id=po1_id, mapping_level=2)
        lpm2 = MagicMock(spec=LOPIMapping, lo_id=lo1_id, po_id=po12_id, mapping_level=2)
        lpm3 = MagicMock(spec=LOPIMapping, lo_id=lo2_id, po_id=po1_id, mapping_level=2)
        lpm4 = MagicMock(spec=LOPIMapping, lo_id=lo2_id, po_id=po2_id, mapping_level=2)
        lpm5 = MagicMock(spec=LOPIMapping, lo_id=lo3_id, po_id=po1_id, mapping_level=2)
        lpm6 = MagicMock(spec=LOPIMapping, lo_id=lo3_id, po_id=po2_id, mapping_level=2)

        db = AsyncMock()
        db.execute = AsyncMock(side_effect=[
            _db_result(subj),
            _db_result([co1, co2]),
            _db_result([po1, po2, po12]),
            _db_result([]),  # No existing CO-PO mappings
            _db_result([lo1, lo2, lo3]),
            _db_result([m_co1_lo1, m_co1_lo2, m_co2_lo3]),
            _db_result([lpm1, lpm2, lpm3, lpm4, lpm5, lpm6]),
        ])
        db.flush = AsyncMock()
        db.commit = AsyncMock()

        mapper = COPOMapper(db)
        mappings = await mapper.generate_mappings(sid, uid)

        # Total contributions = 6
        # CO1 -> PO1: 2, CO1 -> PO2: 1, CO1 -> PO12: 1 (Total CO1 = 4)
        # CO2 -> PO1: 1, CO2 -> PO2: 1, CO2 -> PO12: 0 (Total CO2 = 2)
        # Total = 6
        cell_map = {(m.co_id, m.po_id): m for m in mappings}
        assert cell_map[(co1_id, po1_id)].contribution_count == 2
        assert cell_map[(co1_id, po1_id)].total_contributions == 6
        assert cell_map[(co1_id, po12_id)].contribution_count == 1
        assert cell_map[(co2_id, po1_id)].contribution_count == 1
        assert cell_map[(co2_id, po12_id)].contribution_count == 0


class TestInstitutionalKnowledgeBaseAndSchemas:
    """Verifies institutional knowledge base ingestion and schema formatting."""

    def test_parse_po_pi_mapping_pdf(self):
        pis = parse_po_pi_mapping_pdf()
        assert len(pis) >= 140  # Institutional PDF has 150 PIs
        # Check specific sample PIs from syllabus/AAP
        codes = {p["pi_code"]: p for p in pis}
        assert "1.4.1" in codes
        assert "2.1.1" in codes
        assert "12.1.1" in codes
        assert codes["1.4.1"]["bloom_level"] == "Remembering"
        assert codes["1.4.1"]["po_code"] == "PO1"

    def test_get_institutional_po_for_pi(self):
        assert get_institutional_po_for_pi("1.4.1") == "PO1"
        assert get_institutional_po_for_pi("PI 2.1.2") == "PO2"
        assert get_institutional_po_for_pi("12.1.1") == "PO12"
        assert get_institutional_po_for_pi("3.4.2") == "PO3"

    def test_colo_matrix_response_screenshot1_layout(self):
        resp = COLOMatrixResponse(
            subject_id=_uid(),
            co_list=["CO1", "CO2"],
            lo_list=["1.1", "1.2", "2.1"],
            matrix={},
            co_mapped_los={
                "CO1": ["1.1", "1.2", "2.1", "3.1", "4.1", "5.1", "6.1"],
                "CO2": ["1.3", "2.2", "3.2"],
            },
            co_rows=[
                CORowItem(
                    co_code="CO1",
                    mapped_los=["1.1", "1.2", "2.1", "3.1", "4.1", "5.1", "6.1"],
                    mapped_los_string="1.1, 1.2, 2.1, 3.1, 4.1, 5.1, 6.1",
                ),
                CORowItem(
                    co_code="CO2",
                    mapped_los=["1.3", "2.2", "3.2"],
                    mapped_los_string="1.3, 2.2, 3.2",
                ),
            ],
        )
        assert resp.co_rows[0].co_code == "CO1"
        assert resp.co_rows[0].mapped_los_string == "1.1, 1.2, 2.1, 3.1, 4.1, 5.1, 6.1"

    def test_lopi_matrix_response_pi_details_readable_section(self):
        pid = _uid()
        resp = LOPIMatrixResponse(
            subject_id=_uid(),
            lo_list=["1.1"],
            pi_list=["1.4.1"],
            po_list=["PO1"],
            matrix={},
            pi_details=[
                PIDetailItem(
                    id=pid,
                    pi_code="1.4.1",
                    po_code="PO1",
                    bloom_level="Remembering",
                    statement="Identify key concepts and tools in specialized areas.",
                )
            ],
        )
        assert len(resp.pi_details) == 1
        assert resp.pi_details[0].pi_code == "1.4.1"
        assert resp.pi_details[0].bloom_level == "Remembering"
        assert "Identify key concepts" in resp.pi_details[0].statement

    def test_copo_matrix_response_two_tier_headers_and_fractions(self):
        resp = COPOMatrixResponse(
            subject_id=_uid(),
            co_list=["CO1"],
            po_list=["PO1", "PO2"],
            po_headers=[
                POHeaderItem(po_code="PO1", label="Knowledge A"),
                POHeaderItem(po_code="PO2", label="Analysis"),
            ],
            matrix={
                "CO1": {
                    "PO1": {
                        "count": 7,
                        "total": 53,
                        "formatted": "7/53",
                        "status": "APPROVED",
                    },
                    "PO2": {
                        "count": 0,
                        "total": 53,
                        "formatted": "-",
                        "status": "DRAFT",
                    },
                }
            },
            total_contributions=53,
        )
        assert resp.po_headers[0].label == "Knowledge A"
        assert resp.matrix["CO1"]["PO1"]["formatted"] == "7/53"
        assert resp.matrix["CO1"]["PO2"]["formatted"] == "-"
