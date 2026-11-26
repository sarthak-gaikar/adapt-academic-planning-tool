"""
Unit and integration tests for all document export formats in ADAPT.
"""

import os
from pathlib import Path
from uuid import uuid4
import pytest
from app.document_generation.docx_generator import DOCXGenerator


@pytest.fixture
def temp_export_dir(tmp_path):
    d = tmp_path / "exports"
    d.mkdir(parents=True, exist_ok=True)
    return d


def test_generate_syllabus_docx(temp_export_dir):
    out_path = str(temp_export_dir / "test_syllabus.docx")
    units = [
        {"unit_number": 1, "title": "Introduction to Algorithms", "hours": 8, "topics": ["Asymptotic Notations", "Divide and Conquer"]},
        {"unit_number": 2, "title": "Dynamic Programming", "hours": 9, "topics": ["LCS", "Knapsack", "Matrix Chain"]},
    ]
    res = DOCXGenerator.generate_syllabus_docx(
        subject_name="Design and Analysis of Algorithms",
        course_code="CS301",
        units=units,
        output_path=out_path,
        credits=4,
        teaching_hours=45,
        course_overview="Covers advanced algorithmic design techniques and complexity.",
        textbooks=["Cormen et al. Introduction to Algorithms"],
    )
    assert os.path.exists(res)
    assert os.path.getsize(res) > 1000


def test_generate_course_outcomes_docx(temp_export_dir):
    out_path = str(temp_export_dir / "test_cos.docx")
    cos = [
        {"co_code": "CO1", "statement": "Understand foundational algorithmic frameworks.", "bloom_level": "Understand", "supporting_units": [1], "rationale": "Base concepts"},
        {"co_code": "CO2", "statement": "Apply dynamic programming to optimization problems.", "bloom_level": "Apply", "supporting_units": [2], "rationale": "Practical application"},
        {"co_code": "CO3", "statement": "Analyze time and space complexity of graph algorithms.", "bloom_level": "Analyze", "supporting_units": [3], "rationale": "High-order reasoning"},
    ]
    res = DOCXGenerator.generate_course_outcomes_docx(
        subject_name="Design and Analysis of Algorithms",
        course_code="CS301",
        cos=cos,
        output_path=out_path,
    )
    assert os.path.exists(res)
    assert os.path.getsize(res) > 1000


def test_generate_learning_outcomes_docx(temp_export_dir):
    out_path = str(temp_export_dir / "test_los.docx")
    los = [
        {"lo_code": "LO1.1", "statement": "Define Big-O and Big-Omega bounds.", "unit_number": 1, "bloom_level": "Remember", "bloom_order": 1},
        {"lo_code": "LO1.2", "statement": "Solve recurrence relations using Master Theorem.", "unit_number": 1, "bloom_level": "Apply", "bloom_order": 3},
        {"lo_code": "LO2.1", "statement": "Formulate optimal substructure for DP.", "unit_number": 2, "bloom_level": "Analyze", "bloom_order": 4},
    ]
    res = DOCXGenerator.generate_learning_outcomes_docx(
        subject_name="Design and Analysis of Algorithms",
        course_code="CS301",
        los=los,
        output_path=out_path,
    )
    assert os.path.exists(res)
    assert os.path.getsize(res) > 1000


def test_generate_copo_matrix_docx(temp_export_dir):
    out_path = str(temp_export_dir / "test_copo.docx")
    pos = [
        {"po_code": "PO1", "statement": "Engineering Knowledge", "category": "PO"},
        {"po_code": "PO2", "statement": "Problem Analysis", "category": "PO"},
        {"po_code": "PO3", "statement": "Design/Development of Solutions", "category": "PO"},
    ]
    cos = [
        {"co_code": "CO1", "statement": "Understand foundational frameworks."},
        {"co_code": "CO2", "statement": "Apply dynamic programming."},
    ]
    mappings = [
        {"co_code": "CO1", "po_code": "PO1", "approved_level": 3, "rationale": "Strong knowledge foundation"},
        {"co_code": "CO2", "po_code": "PO2", "approved_level": 2, "rationale": "Analysis of complex subproblems"},
    ]
    res = DOCXGenerator.generate_copo_matrix_docx(
        subject_name="Design and Analysis of Algorithms",
        course_code="CS301",
        pos=pos,
        cos=cos,
        mappings=mappings,
        output_path=out_path,
    )
    assert os.path.exists(res)
    assert os.path.getsize(res) > 1000


def test_generate_obe_matrix_docx(temp_export_dir):
    out_path = str(temp_export_dir / "test_obe.docx")
    rows = [
        {
            "co_code": "CO1",
            "unit_number": 1,
            "lo_code": "LO1.1",
            "lo_statement": "Define bounds",
            "bloom_level": "Remember",
            "pi_code": "PI1.1",
            "po_code": "PO1",
            "level": 3,
        }
    ]
    res = DOCXGenerator.generate_obe_matrix_docx(
        subject_name="Design and Analysis of Algorithms",
        course_code="CS301",
        traceability_rows=rows,
        output_path=out_path,
    )
    assert os.path.exists(res)
    assert os.path.getsize(res) > 1000


def test_generate_question_bank_docx(temp_export_dir):
    out_path = str(temp_export_dir / "test_qb.docx")
    questions = [
        {
            "question_text": "Explain the concept of memoization in Dynamic Programming.",
            "marks": 5,
            "difficulty": "MEDIUM",
            "bloom_level": "Understand",
            "co_code": "CO2",
            "unit_number": 2,
            "question_type": "DESCRIPTIVE",
            "reference_answer": "Memoization is top-down caching of subproblem solutions...",
            "marking_scheme": "Definition: 2M, Example: 2M, Complexity analysis: 1M",
        }
    ]
    res = DOCXGenerator.generate_question_bank_docx(
        subject_name="Design and Analysis of Algorithms",
        course_code="CS301",
        questions=questions,
        output_path=out_path,
        include_answers=True,
    )
    assert os.path.exists(res)
    assert os.path.getsize(res) > 1000


def test_generate_assignment_docx(temp_export_dir):
    out_path = str(temp_export_dir / "test_assignment.docx")
    questions = [
        {
            "sequence_order": 1,
            "marks": 5,
            "question_text": "Determine the optimal parenthesization of a chain of 4 matrices.",
            "co_code": "CO2",
            "bloom_level": "Apply",
            "reference_answer": "Use matrix chain multiplication recurrence relation...",
        }
    ]
    res = DOCXGenerator.generate_assignment_docx(
        subject_name="Design and Analysis of Algorithms",
        course_code="CS301",
        title="Assignment 1: Dynamic Programming Applications",
        total_marks=20,
        questions=questions,
        output_path=out_path,
        include_answer_key=True,
    )
    assert os.path.exists(res)
    assert os.path.getsize(res) > 1000


def test_generate_course_dossier_docx(temp_export_dir):
    out_path = str(temp_export_dir / "test_dossier.docx")
    res = DOCXGenerator.generate_course_dossier_docx(
        subject_info={"name": "Algorithms", "course_code": "CS301", "credits": 4, "teaching_hours": 45, "semester": "V"},
        output_path=out_path,
        syllabus_data={"units": [{"unit_number": 1, "title": "Basics", "hours": 6, "topics": ["Growth of Functions"]}]},
        cos_data=[{"co_code": "CO1", "statement": "Analyze bounds", "bloom_level": "Analyze", "supporting_units": [1]}],
        los_data=[{"lo_code": "LO1.1", "statement": "Understand big-O", "bloom_level": "Understand", "unit_number": 1}],
        questions_data=[{"question_text": "What is P vs NP?", "marks": 5, "bloom_level": "Understand", "co_code": "CO1"}],
    )
    assert os.path.exists(res)
    assert os.path.getsize(res) > 1000
