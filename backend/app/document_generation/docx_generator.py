"""
ADAPT — DOCX Document Generator

Generates faculty-ready formatted Word documents (.docx) for:
1. Examination Papers (MSE & ESE) with institutional headers, sections, choices, and CO/Bloom tags
2. Answer Keys & Marking Schemes
3. Academic Activity Plans (AAP) with tables
4. Assignments & Continuous Assessments
5. Course Syllabus & Modular Specifications
6. Course Outcomes (COs) with Bloom Taxonomy Analysis
7. Unit-wise Learning Outcomes (LOs)
8. Program Outcomes & CO-PO Articulation Matrices
9. Outcome-Based Education (OBE) Traceability Matrices
10. Comprehensive Subject Question Bank
11. Complete NBA/NAAC Course Dossier (Course File)
"""

import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import docx
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

from app.config import get_settings
from app.core.exceptions import DocumentGenerationError
from app.core.logging import get_logger

logger = get_logger("docgen.docx")
settings = get_settings()

# Color constants
COLOR_NAVY = RGBColor(15, 23, 42)     # #0F172A
COLOR_SLATE = RGBColor(71, 85, 105)   # #475569
COLOR_MUTED = RGBColor(100, 116, 139) # #64748B
COLOR_WHITE = RGBColor(255, 255, 255)
HEX_HEADER_BG = "1E293B"              # Dark slate header
HEX_ROW_ALT = "F8FAFC"                # Alternate row light
HEX_BORDER = "CBD5E1"                 # Subtle border


def _set_cell_background(cell, fill_hex: str):
    """Sets background shading of a docx table cell."""
    tc_pr = cell._element.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill_hex)
    tc_pr.append(shd)


def _set_cell_padding(cell, top=100, bottom=100, left=140, right=140):
    """Sets cell internal padding (in dxa: 20 dxa = 1 pt)."""
    tc_pr = cell._element.get_or_add_tcPr()
    tc_mar = OxmlElement("w:tcMar")
    for side, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tc_mar.append(node)
    tc_pr.append(tc_mar)


def _set_cell_borders(cell, color=HEX_BORDER, sz="4", val="single"):
    """Sets standard borders for a cell."""
    tc_pr = cell._element.get_or_add_tcPr()
    tc_borders = OxmlElement("w:tcBorders")
    for edge in ("top", "left", "bottom", "right"):
        node = OxmlElement(f"w:{edge}")
        node.set(qn("w:val"), val)
        node.set(qn("w:sz"), sz)
        node.set(qn("w:space"), "0")
        node.set(qn("w:color"), color)
        tc_borders.append(node)
    tc_pr.append(tc_borders)


def _add_institution_header(
    doc: docx.Document,
    title: str,
    subtitle: Optional[str] = None,
    institution_name: Optional[str] = None,
    department: Optional[str] = None,
):
    """Adds standard institutional crest, name, department, and document title."""
    inst_name = institution_name or settings.institution_name
    dept_name = department or settings.institution_department

    p_inst = doc.add_paragraph()
    p_inst.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_inst.paragraph_format.space_before = Pt(0)
    p_inst.paragraph_format.space_after = Pt(2)

    r_inst = p_inst.add_run(f"{inst_name.upper()}\n")
    r_inst.bold = True
    r_inst.font.size = Pt(13)
    r_inst.font.color.rgb = COLOR_NAVY

    r_dept = p_inst.add_run(f"{dept_name}\n")
    r_dept.font.size = Pt(10)
    r_dept.font.color.rgb = COLOR_SLATE

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(4)
    p_title.paragraph_format.space_after = Pt(2)

    r_title = p_title.add_run(f"{title.upper()}\n")
    r_title.bold = True
    r_title.font.size = Pt(12)
    r_title.font.color.rgb = COLOR_NAVY

    if subtitle:
        r_sub = p_title.add_run(subtitle)
        r_sub.font.size = Pt(9.5)
        r_sub.font.color.rgb = COLOR_SLATE

    doc.add_paragraph().paragraph_format.space_after = Pt(4)


def _add_metadata_table(
    doc: docx.Document,
    items: List[Tuple[str, str]],
    cols: int = 2,
):
    """Adds a 2 or 4 column metadata table."""
    num_rows = (len(items) + cols - 1) // cols
    table = doc.add_table(rows=num_rows, cols=cols)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True

    idx = 0
    for r in range(num_rows):
        for c in range(cols):
            cell = table.rows[r].cells[c]
            _set_cell_padding(cell, top=60, bottom=60, left=100, right=100)
            _set_cell_borders(cell, color=HEX_BORDER, sz="4")
            _set_cell_background(cell, "F1F5F9" if r % 2 == 0 else "FFFFFF")
            if idx < len(items):
                label, val = items[idx]
                p = cell.paragraphs[0]
                p.paragraph_format.space_before = Pt(1)
                p.paragraph_format.space_after = Pt(1)
                r_lbl = p.add_run(f"{label}: ")
                r_lbl.bold = True
                r_lbl.font.size = Pt(9)
                r_lbl.font.color.rgb = COLOR_NAVY
                r_val = p.add_run(str(val))
                r_val.font.size = Pt(9)
                r_val.font.color.rgb = COLOR_SLATE
                idx += 1

    doc.add_paragraph().paragraph_format.space_after = Pt(6)


def _format_header_row(row, headers: List[str], bg_color: str = HEX_HEADER_BG):
    """Formats the top row of a table as dark header."""
    for idx, h in enumerate(headers):
        cell = row.cells[idx]
        cell.text = h
        _set_cell_background(cell, bg_color)
        _set_cell_padding(cell, top=100, bottom=100, left=120, right=120)
        _set_cell_borders(cell, color="475569", sz="4")
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
        if p.runs:
            p.runs[0].font.bold = True
            p.runs[0].font.color.rgb = COLOR_WHITE
            p.runs[0].font.size = Pt(9)


class DOCXGenerator:
    """Generates official academic DOCX documents."""

    @staticmethod
    def generate_exam_paper_docx(
        subject_name: str,
        course_code: str,
        exam_type: str,
        title: str,
        total_marks: int,
        instructions: str,
        questions: List[Dict[str, Any]],
        output_path: str,
        include_tags: bool = True,
        institution_name: Optional[str] = None,
        department: Optional[str] = None,
    ) -> str:
        try:
            doc = docx.Document()
            for sec in doc.sections:
                sec.top_margin = Inches(0.8)
                sec.bottom_margin = Inches(0.8)
                sec.left_margin = Inches(0.8)
                sec.right_margin = Inches(0.8)

            _add_institution_header(
                doc=doc,
                title=title,
                subtitle=f"{exam_type} Examination — Academic Year {settings.academic_year}",
                institution_name=institution_name,
                department=department,
            )

            time_allowed = "2 Hours" if exam_type == "MSE" else "3 Hours"
            meta_items = [
                ("Course", f"{subject_name} ({course_code})"),
                ("Max Marks", f"{total_marks} Marks"),
                ("Academic Year", f"{settings.academic_year} | Sem: {settings.current_semester}"),
                ("Time Allowed", time_allowed),
            ]
            _add_metadata_table(doc, meta_items, cols=2)

            if instructions:
                p_inst = doc.add_paragraph()
                p_inst.paragraph_format.space_before = Pt(2)
                p_inst.paragraph_format.space_after = Pt(6)
                r_ih = p_inst.add_run("Instructions: ")
                r_ih.bold = True
                r_ih.font.size = Pt(9.5)
                r_ih.font.color.rgb = COLOR_NAVY
                r_it = p_inst.add_run(instructions)
                r_it.font.size = Pt(9.0)
                r_it.italic = True
                r_it.font.color.rgb = COLOR_SLATE

            # Questions grouped by section
            sections_map: Dict[str, List[Dict[str, Any]]] = {}
            for q in questions:
                sec_name = q.get("section") or "General Section"
                if sec_name not in sections_map:
                    sections_map[sec_name] = []
                sections_map[sec_name].append(q)

            for sec_name, sec_questions in sections_map.items():
                p_sec = doc.add_paragraph()
                p_sec.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p_sec.paragraph_format.space_before = Pt(8)
                p_sec.paragraph_format.space_after = Pt(4)
                r_sec = p_sec.add_run(f"--- {sec_name.upper()} ---")
                r_sec.bold = True
                r_sec.font.size = Pt(10.5)
                r_sec.font.color.rgb = COLOR_NAVY

                for q in sec_questions:
                    q_num = q.get("sequence_order", 1)
                    q_text = q.get("question_text", "")
                    q_marks = q.get("marks", 0)
                    co = q.get("co_code") or ""
                    bloom = q.get("bloom_level") or ""

                    q_table = doc.add_table(rows=1, cols=2)
                    q_table.alignment = WD_TABLE_ALIGNMENT.CENTER
                    q_table.columns[0].width = Inches(5.8)
                    q_table.columns[1].width = Inches(1.2)

                    cell_left = q_table.rows[0].cells[0]
                    cell_right = q_table.rows[0].cells[1]
                    _set_cell_padding(cell_left, top=60, bottom=60, left=80, right=80)
                    _set_cell_padding(cell_right, top=60, bottom=60, left=80, right=80)

                    p_q = cell_left.paragraphs[0]
                    p_q.paragraph_format.space_after = Pt(2)
                    r_qn = p_q.add_run(f"Q{q_num}. ")
                    r_qn.bold = True
                    r_qn.font.size = Pt(10)
                    r_qt = p_q.add_run(q_text)
                    r_qt.font.size = Pt(9.5)

                    p_marks = cell_right.paragraphs[0]
                    p_marks.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                    p_marks.paragraph_format.space_after = Pt(2)
                    r_m = p_marks.add_run(f"[{q_marks}M]")
                    r_m.bold = True
                    r_m.font.size = Pt(10)

                    if include_tags and (co or bloom):
                        tag_str = f"\n({co} / {bloom})" if co and bloom else f"\n({co or bloom})"
                        r_tag = p_marks.add_run(tag_str)
                        r_tag.font.size = Pt(8)
                        r_tag.font.color.rgb = COLOR_MUTED

                    doc.add_paragraph().paragraph_format.space_after = Pt(2)

            p_end = doc.add_paragraph()
            p_end.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_end.paragraph_format.space_before = Pt(16)
            r_end = p_end.add_run("***** END OF EXAMINATION PAPER *****")
            r_end.font.size = Pt(9)
            r_end.font.color.rgb = COLOR_MUTED

            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            doc.save(output_path)
            return output_path
        except Exception as e:
            logger.error(f"Failed to generate exam DOCX: {e}")
            raise DocumentGenerationError(f"DOCX generation failed: {str(e)}")

    @staticmethod
    def generate_aap_docx(
        subject_name: str,
        course_code: str,
        total_weeks: int,
        total_hours: int,
        weeks_data: List[Dict[str, Any]],
        output_path: str,
        institution_name: Optional[str] = None,
        department: Optional[str] = None,
    ) -> str:
        try:
            doc = docx.Document()
            for sec in doc.sections:
                sec.orientation = WD_ORIENT.LANDSCAPE
                sec.page_width = Inches(11.0)
                sec.page_height = Inches(8.5)
                sec.top_margin = Inches(0.6)
                sec.bottom_margin = Inches(0.6)
                sec.left_margin = Inches(0.6)
                sec.right_margin = Inches(0.6)

            _add_institution_header(
                doc=doc,
                title="Academic Activity Plan (AAP) / 15-Week Lesson Delivery Schedule",
                subtitle=f"Course: {subject_name} ({course_code}) | Total Weeks: {total_weeks} | Total Hours: {total_hours}",
                institution_name=institution_name,
                department=department,
            )

            headers = ["Wk", "Unit", "Topics Planned", "Teaching Method", "CO", "Hrs", "Activity Type"]
            table = doc.add_table(rows=1, cols=len(headers))
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
            table.autofit = False

            col_widths = [Inches(0.6), Inches(0.9), Inches(4.2), Inches(1.5), Inches(0.8), Inches(0.6), Inches(1.2)]
            _format_header_row(table.rows[0], headers)

            for idx, w in enumerate(weeks_data):
                row_cells = table.add_row().cells
                row_cells[0].text = str(w.get("week_number", idx + 1))
                row_cells[1].text = f"Unit {w.get('unit_number', '')}"
                topics = w.get("topics_covered", [])
                row_cells[2].text = ", ".join(topics) if isinstance(topics, list) else str(topics)
                row_cells[3].text = str(w.get("teaching_method", "Lecture / Discussion"))
                row_cells[4].text = str(w.get("co_mapped", ""))
                row_cells[5].text = str(w.get("planned_hours", 3))
                row_cells[6].text = str(w.get("activity_type", "Lecture"))

                bg = HEX_ROW_ALT if idx % 2 == 1 else "FFFFFF"
                for c_idx, cell in enumerate(row_cells):
                    _set_cell_background(cell, bg)
                    _set_cell_padding(cell, top=60, bottom=60, left=80, right=80)
                    _set_cell_borders(cell, color=HEX_BORDER, sz="4")
                    p = cell.paragraphs[0]
                    p.paragraph_format.space_before = Pt(1)
                    p.paragraph_format.space_after = Pt(1)
                    if c_idx in (0, 1, 4, 5):
                        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    if p.runs:
                        p.runs[0].font.size = Pt(8.5)

            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            doc.save(output_path)
            return output_path
        except Exception as e:
            logger.error(f"Failed to generate AAP DOCX: {e}")
            raise DocumentGenerationError(f"AAP DOCX generation failed: {str(e)}")

    @staticmethod
    def generate_answer_key_docx(
        subject_name: str,
        exam_title: str,
        answers: List[Dict[str, Any]],
        output_path: str,
        institution_name: Optional[str] = None,
        department: Optional[str] = None,
    ) -> str:
        try:
            doc = docx.Document()
            for sec in doc.sections:
                sec.top_margin = Inches(0.8)
                sec.bottom_margin = Inches(0.8)
                sec.left_margin = Inches(0.8)
                sec.right_margin = Inches(0.8)

            _add_institution_header(
                doc=doc,
                title="Official Answer Key & Marking Scheme",
                subtitle=f"{exam_title} — {subject_name}",
                institution_name=institution_name,
                department=department,
            )

            for ans in answers:
                seq = ans.get("sequence_order", 1)
                marks = ans.get("marks", 0)
                model_ans = ans.get("model_answer", "")
                key_points = ans.get("key_points", [])
                steps = ans.get("expected_steps", [])
                scheme = ans.get("marking_scheme", "")

                p_q = doc.add_paragraph()
                p_q.paragraph_format.space_before = Pt(6)
                p_q.paragraph_format.space_after = Pt(2)
                r_q = p_q.add_run(f"Solution for Question {seq} [{marks} Marks]:")
                r_q.bold = True
                r_q.font.size = Pt(10.5)
                r_q.font.color.rgb = COLOR_NAVY

                if model_ans:
                    p_ans = doc.add_paragraph()
                    p_ans.paragraph_format.space_before = Pt(1)
                    p_ans.paragraph_format.space_after = Pt(3)
                    r_at = p_ans.add_run("Model Answer: ")
                    r_at.bold = True
                    r_at.font.size = Pt(9.5)
                    r_at.font.color.rgb = COLOR_SLATE
                    p_ans.add_run(model_ans).font.size = Pt(9.5)

                if key_points:
                    p_kp = doc.add_paragraph()
                    p_kp.paragraph_format.space_before = Pt(1)
                    p_kp.paragraph_format.space_after = Pt(2)
                    r_kph = p_kp.add_run("Key Concepts Required:\n")
                    r_kph.bold = True
                    r_kph.font.size = Pt(9)
                    r_kph.font.color.rgb = COLOR_SLATE
                    for kp in key_points:
                        p_kp.add_run(f"  • {kp}\n").font.size = Pt(8.5)

                if steps:
                    p_st = doc.add_paragraph()
                    p_st.paragraph_format.space_before = Pt(1)
                    p_st.paragraph_format.space_after = Pt(2)
                    r_sth = p_st.add_run("Step-by-Step Breakdown:\n")
                    r_sth.bold = True
                    r_sth.font.size = Pt(9)
                    r_sth.font.color.rgb = COLOR_SLATE
                    for idx, st in enumerate(steps, 1):
                        p_st.add_run(f"  {idx}. {st}\n").font.size = Pt(8.5)

                if scheme:
                    p_sc = doc.add_paragraph()
                    p_sc.paragraph_format.space_before = Pt(1)
                    p_sc.paragraph_format.space_after = Pt(4)
                    r_sch = p_sc.add_run("Marking Scheme: ")
                    r_sch.bold = True
                    r_sch.font.size = Pt(9)
                    r_sch.font.color.rgb = COLOR_SLATE
                    p_sc.add_run(str(scheme)).font.size = Pt(8.5)

                p_div = doc.add_paragraph()
                p_div.paragraph_format.space_before = Pt(2)
                p_div.paragraph_format.space_after = Pt(6)
                r_div = p_div.add_run("―" * 55)
                r_div.font.color.rgb = COLOR_MUTED

            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            doc.save(output_path)
            return output_path
        except Exception as e:
            logger.error(f"Failed to generate Answer Key DOCX: {e}")
            raise DocumentGenerationError(f"Answer Key DOCX generation failed: {str(e)}")

    @staticmethod
    def generate_assignment_docx(
        subject_name: str,
        course_code: str,
        title: str,
        total_marks: int,
        questions: List[Dict[str, Any]],
        output_path: str,
        instructions: Optional[str] = None,
        due_date: Optional[str] = None,
        include_answer_key: bool = False,
        institution_name: Optional[str] = None,
        department: Optional[str] = None,
    ) -> str:
        """Generates formatted continuous assessment assignment document."""
        try:
            doc = docx.Document()
            for sec in doc.sections:
                sec.top_margin = Inches(0.8)
                sec.bottom_margin = Inches(0.8)
                sec.left_margin = Inches(0.8)
                sec.right_margin = Inches(0.8)

            _add_institution_header(
                doc=doc,
                title=title,
                subtitle="Continuous Assessment Assignment",
                institution_name=institution_name,
                department=department,
            )

            meta_items = [
                ("Course", f"{subject_name} ({course_code})"),
                ("Total Marks", f"{total_marks} Marks"),
                ("Academic Year", f"{settings.academic_year}"),
                ("Submission Due", due_date or "As specified by Instructor"),
            ]
            _add_metadata_table(doc, meta_items, cols=2)

            if instructions:
                p_inst = doc.add_paragraph()
                p_inst.paragraph_format.space_before = Pt(2)
                p_inst.paragraph_format.space_after = Pt(6)
                r_ih = p_inst.add_run("Instructions: ")
                r_ih.bold = True
                r_ih.font.size = Pt(9.5)
                r_ih.font.color.rgb = COLOR_NAVY
                r_it = p_inst.add_run(instructions)
                r_it.font.size = Pt(9.0)
                r_it.italic = True
                r_it.font.color.rgb = COLOR_SLATE

            # Questions List
            for idx, q in enumerate(questions, 1):
                seq = q.get("sequence_order", idx)
                q_text = q.get("question_text", "")
                marks = q.get("marks", 0)
                co = q.get("co_code") or ""
                bloom = q.get("bloom_level") or ""
                ref_ans = q.get("reference_answer") or ""

                q_table = doc.add_table(rows=1, cols=2)
                q_table.alignment = WD_TABLE_ALIGNMENT.CENTER
                q_table.columns[0].width = Inches(5.8)
                q_table.columns[1].width = Inches(1.2)

                c_left = q_table.rows[0].cells[0]
                c_right = q_table.rows[0].cells[1]
                _set_cell_padding(c_left, top=60, bottom=60, left=80, right=80)
                _set_cell_padding(c_right, top=60, bottom=60, left=80, right=80)

                p_q = c_left.paragraphs[0]
                r_qn = p_q.add_run(f"Q{seq}. ")
                r_qn.bold = True
                r_qn.font.size = Pt(10)
                p_q.add_run(q_text).font.size = Pt(9.5)

                p_m = c_right.paragraphs[0]
                p_m.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                r_mk = p_m.add_run(f"[{marks}M]")
                r_mk.bold = True
                r_mk.font.size = Pt(10)

                if co or bloom:
                    tag_str = f"\n({co} / {bloom})" if co and bloom else f"\n({co or bloom})"
                    r_tag = p_m.add_run(tag_str)
                    r_tag.font.size = Pt(8)
                    r_tag.font.color.rgb = COLOR_MUTED

                if include_answer_key and ref_ans:
                    p_ans = doc.add_paragraph()
                    p_ans.paragraph_format.space_before = Pt(2)
                    p_ans.paragraph_format.space_after = Pt(4)
                    r_ath = p_ans.add_run("  Model Answer: ")
                    r_ath.bold = True
                    r_ath.font.size = Pt(8.5)
                    r_ath.font.color.rgb = COLOR_SLATE
                    p_ans.add_run(ref_ans).font.size = Pt(8.5)

                doc.add_paragraph().paragraph_format.space_after = Pt(2)

            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            doc.save(output_path)
            return output_path
        except Exception as e:
            logger.error(f"Failed to generate assignment DOCX: {e}")
            raise DocumentGenerationError(f"Assignment DOCX generation failed: {str(e)}")

    @staticmethod
    def generate_syllabus_docx(
        subject_name: str,
        course_code: str,
        units: List[Dict[str, Any]],
        output_path: str,
        credits: int = 3,
        teaching_hours: int = 45,
        semester: str = "VI",
        academic_year: Optional[str] = None,
        course_overview: Optional[str] = None,
        textbooks: Optional[List[str]] = None,
        reference_books: Optional[List[str]] = None,
        institution_name: Optional[str] = None,
        department: Optional[str] = None,
    ) -> str:
        """Generates official formatted course syllabus specification document."""
        try:
            doc = docx.Document()
            for sec in doc.sections:
                sec.top_margin = Inches(0.8)
                sec.bottom_margin = Inches(0.8)
                sec.left_margin = Inches(0.8)
                sec.right_margin = Inches(0.8)

            _add_institution_header(
                doc=doc,
                title="Course Syllabus & Modular Specification",
                subtitle=f"Curriculum Framework — Academic Year {academic_year or settings.academic_year}",
                institution_name=institution_name,
                department=department,
            )

            meta_items = [
                ("Course Title", subject_name),
                ("Course Code", course_code),
                ("Credits", f"{credits} Credits"),
                ("Teaching Hours", f"{teaching_hours} Hours"),
                ("Semester", str(semester)),
                ("Academic Year", academic_year or settings.academic_year),
            ]
            _add_metadata_table(doc, meta_items, cols=2)

            # Course Overview
            if course_overview:
                p_ov = doc.add_paragraph()
                p_ov.paragraph_format.space_before = Pt(4)
                p_ov.paragraph_format.space_after = Pt(4)
                r_ovh = p_ov.add_run("1. Course Description & Scope\n")
                r_ovh.bold = True
                r_ovh.font.size = Pt(11)
                r_ovh.font.color.rgb = COLOR_NAVY
                r_ovt = p_ov.add_run(course_overview)
                r_ovt.font.size = Pt(9.5)
                r_ovt.font.color.rgb = COLOR_SLATE

            # Modular Content Table
            p_mod = doc.add_paragraph()
            p_mod.paragraph_format.space_before = Pt(6)
            p_mod.paragraph_format.space_after = Pt(4)
            r_mh = p_mod.add_run("2. Modular Curriculum Outline\n")
            r_mh.bold = True
            r_mh.font.size = Pt(11)
            r_mh.font.color.rgb = COLOR_NAVY

            headers = ["Unit", "Module Title", "Hours", "Detailed Topics Covered"]
            table = doc.add_table(rows=1, cols=len(headers))
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
            table.autofit = False

            _format_header_row(table.rows[0], headers)

            for idx, u in enumerate(units):
                row_cells = table.add_row().cells
                row_cells[0].text = f"Unit {u.get('unit_number', idx + 1)}"
                row_cells[1].text = u.get("title", "")
                row_cells[2].text = str(u.get("hours", "-"))
                topics = u.get("topics", [])
                if isinstance(topics, list):
                    topics_str = ", ".join(topics) if topics else "Topics as specified in module blueprint."
                else:
                    topics_str = str(topics)
                row_cells[3].text = topics_str

                bg = HEX_ROW_ALT if idx % 2 == 1 else "FFFFFF"
                for c_idx, cell in enumerate(row_cells):
                    _set_cell_background(cell, bg)
                    _set_cell_padding(cell, top=60, bottom=60, left=80, right=80)
                    _set_cell_borders(cell, color=HEX_BORDER, sz="4")
                    p = cell.paragraphs[0]
                    p.paragraph_format.space_before = Pt(1)
                    p.paragraph_format.space_after = Pt(1)
                    if c_idx in (0, 2):
                        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    if p.runs:
                        p.runs[0].font.size = Pt(9)

            # References
            if textbooks or reference_books:
                doc.add_paragraph().paragraph_format.space_after = Pt(4)
                p_ref = doc.add_paragraph()
                p_ref.paragraph_format.space_before = Pt(6)
                p_ref.paragraph_format.space_after = Pt(2)
                r_rf = p_ref.add_run("3. Recommended Textbooks & Reference Literature\n")
                r_rf.bold = True
                r_rf.font.size = Pt(11)
                r_rf.font.color.rgb = COLOR_NAVY

                all_refs = (textbooks or []) + (reference_books or [])
                for b_idx, book in enumerate(all_refs, 1):
                    p_b = doc.add_paragraph()
                    p_b.paragraph_format.space_before = Pt(1)
                    p_b.paragraph_format.space_after = Pt(1)
                    r_bi = p_b.add_run(f"[{b_idx}] ")
                    r_bi.bold = True
                    r_bi.font.size = Pt(9)
                    p_b.add_run(book).font.size = Pt(9)

            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            doc.save(output_path)
            return output_path
        except Exception as e:
            logger.error(f"Failed to generate syllabus DOCX: {e}")
            raise DocumentGenerationError(f"Syllabus DOCX generation failed: {str(e)}")

    @staticmethod
    def generate_course_outcomes_docx(
        subject_name: str,
        course_code: str,
        cos: List[Dict[str, Any]],
        output_path: str,
        institution_name: Optional[str] = None,
        department: Optional[str] = None,
    ) -> str:
        """Generates Course Outcomes (CO) specification and Bloom's analysis document."""
        try:
            doc = docx.Document()
            for sec in doc.sections:
                sec.top_margin = Inches(0.8)
                sec.bottom_margin = Inches(0.8)
                sec.left_margin = Inches(0.8)
                sec.right_margin = Inches(0.8)

            _add_institution_header(
                doc=doc,
                title="Course Outcomes (CO) & Bloom Taxonomy Specification",
                subtitle="Outcome-Based Education (OBE) Curriculum Alignment",
                institution_name=institution_name,
                department=department,
            )

            meta_items = [
                ("Course Title", subject_name),
                ("Course Code", course_code),
                ("Total Outcomes", f"{len(cos)} Course Outcomes"),
                ("Academic Year", settings.academic_year),
            ]
            _add_metadata_table(doc, meta_items, cols=2)

            # Table of Course Outcomes
            p_h = doc.add_paragraph()
            p_h.paragraph_format.space_before = Pt(4)
            p_h.paragraph_format.space_after = Pt(4)
            r_h = p_h.add_run("1. Course Outcomes Articulation\n")
            r_h.bold = True
            r_h.font.size = Pt(11)
            r_h.font.color.rgb = COLOR_NAVY

            headers = ["CO Code", "Course Outcome Statement", "Bloom Level", "Units", "Rationale"]
            table = doc.add_table(rows=1, cols=len(headers))
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
            table.autofit = False

            _format_header_row(table.rows[0], headers)

            bloom_counts: Dict[str, int] = {}

            for idx, co in enumerate(cos):
                code = co.get("co_code", f"CO{idx+1}")
                stmt = co.get("statement", "")
                bloom = co.get("bloom_level", "Apply")
                units = co.get("supporting_units", [])
                rationale = co.get("rationale") or "-"

                bloom_counts[bloom] = bloom_counts.get(bloom, 0) + 1

                row_cells = table.add_row().cells
                row_cells[0].text = code
                row_cells[1].text = stmt
                row_cells[2].text = bloom
                row_cells[3].text = ", ".join(map(str, units)) if isinstance(units, list) and units else "-"
                row_cells[4].text = str(rationale)

                bg = HEX_ROW_ALT if idx % 2 == 1 else "FFFFFF"
                for c_idx, cell in enumerate(row_cells):
                    _set_cell_background(cell, bg)
                    _set_cell_padding(cell, top=60, bottom=60, left=80, right=80)
                    _set_cell_borders(cell, color=HEX_BORDER, sz="4")
                    p = cell.paragraphs[0]
                    p.paragraph_format.space_before = Pt(1)
                    p.paragraph_format.space_after = Pt(1)
                    if c_idx in (0, 2, 3):
                        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    if p.runs:
                        p.runs[0].font.size = Pt(8.5)

            # Bloom Distribution Table
            doc.add_paragraph().paragraph_format.space_after = Pt(4)
            p_dist = doc.add_paragraph()
            p_dist.paragraph_format.space_before = Pt(6)
            p_dist.paragraph_format.space_after = Pt(4)
            r_dh = p_dist.add_run("2. Cognitive Complexity Distribution (Bloom's Revised Taxonomy)\n")
            r_dh.bold = True
            r_dh.font.size = Pt(11)
            r_dh.font.color.rgb = COLOR_NAVY

            dist_headers = ["Bloom Cognitive Level", "Number of COs", "Percentage (%)", "Academic Recommendation"]
            dist_table = doc.add_table(rows=1, cols=len(dist_headers))
            dist_table.alignment = WD_TABLE_ALIGNMENT.CENTER
            _format_header_row(dist_table.rows[0], dist_headers)

            bloom_standards = [
                ("Remember (L1)", "Remember", "Foundational recall; recommended <= 10%"),
                ("Understand (L2)", "Understand", "Comprehension & conceptual clarity"),
                ("Apply (L3)", "Apply", "Primary engineering application level"),
                ("Analyze (L4)", "Analyze", "Critical analysis & architectural breakdown"),
                ("Evaluate (L5)", "Evaluate", "Higher-order assessment & judgment"),
                ("Create (L6)", "Create", "Design, synthesis & project formulation"),
            ]

            total_cos = len(cos) or 1
            for b_idx, (label, key, rec) in enumerate(bloom_standards):
                count = bloom_counts.get(key, 0)
                pct = round((count / total_cos) * 100, 1)
                row_cells = dist_table.add_row().cells
                row_cells[0].text = label
                row_cells[1].text = str(count)
                row_cells[2].text = f"{pct}%"
                row_cells[3].text = rec

                bg = HEX_ROW_ALT if b_idx % 2 == 1 else "FFFFFF"
                for c_idx, cell in enumerate(row_cells):
                    _set_cell_background(cell, bg)
                    _set_cell_padding(cell, top=60, bottom=60, left=80, right=80)
                    _set_cell_borders(cell, color=HEX_BORDER, sz="4")
                    p = cell.paragraphs[0]
                    p.paragraph_format.space_before = Pt(1)
                    p.paragraph_format.space_after = Pt(1)
                    if c_idx in (1, 2):
                        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    if p.runs:
                        p.runs[0].font.size = Pt(8.5)

            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            doc.save(output_path)
            return output_path
        except Exception as e:
            logger.error(f"Failed to generate CO DOCX: {e}")
            raise DocumentGenerationError(f"Course Outcomes DOCX generation failed: {str(e)}")

    @staticmethod
    def generate_learning_outcomes_docx(
        subject_name: str,
        course_code: str,
        los: List[Dict[str, Any]],
        output_path: str,
        institution_name: Optional[str] = None,
        department: Optional[str] = None,
    ) -> str:
        """Generates unit-wise Learning Outcomes (LO) specification document."""
        try:
            doc = docx.Document()
            for sec in doc.sections:
                sec.top_margin = Inches(0.8)
                sec.bottom_margin = Inches(0.8)
                sec.left_margin = Inches(0.8)
                sec.right_margin = Inches(0.8)

            _add_institution_header(
                doc=doc,
                title="Unit-Wise Learning Outcomes (LO) Specification",
                subtitle="Granular Lesson Objectives & Cognitive Bloom Hierarchy",
                institution_name=institution_name,
                department=department,
            )

            meta_items = [
                ("Course Title", subject_name),
                ("Course Code", course_code),
                ("Total Learning Outcomes", f"{len(los)} Learning Outcomes"),
                ("Academic Year", settings.academic_year),
            ]
            _add_metadata_table(doc, meta_items, cols=2)

            # Group LOs by unit
            unit_map: Dict[str, List[Dict[str, Any]]] = {}
            for lo in los:
                u_num = lo.get("unit_number") or lo.get("unit_id") or "General"
                u_key = f"Unit {u_num}" if str(u_num).isdigit() else str(u_num)
                if u_key not in unit_map:
                    unit_map[u_key] = []
                unit_map[u_key].append(lo)

            headers = ["LO Code", "Learning Outcome Statement", "Bloom Level", "Order", "Cognitive Rationale"]

            for u_title, unit_los in unit_map.items():
                p_u = doc.add_paragraph()
                p_u.paragraph_format.space_before = Pt(6)
                p_u.paragraph_format.space_after = Pt(3)
                r_uh = p_u.add_run(f"--- {u_title.upper()} ---")
                r_uh.bold = True
                r_uh.font.size = Pt(10.5)
                r_uh.font.color.rgb = COLOR_NAVY

                table = doc.add_table(rows=1, cols=len(headers))
                table.alignment = WD_TABLE_ALIGNMENT.CENTER
                _format_header_row(table.rows[0], headers)

                for idx, lo in enumerate(unit_los):
                    row_cells = table.add_row().cells
                    row_cells[0].text = lo.get("lo_code", f"LO{idx+1}")
                    row_cells[1].text = lo.get("statement", "")
                    row_cells[2].text = lo.get("bloom_level", "Understand")
                    row_cells[3].text = str(lo.get("bloom_order", "-"))
                    row_cells[4].text = lo.get("rationale") or "-"

                    bg = HEX_ROW_ALT if idx % 2 == 1 else "FFFFFF"
                    for c_idx, cell in enumerate(row_cells):
                        _set_cell_background(cell, bg)
                        _set_cell_padding(cell, top=60, bottom=60, left=80, right=80)
                        _set_cell_borders(cell, color=HEX_BORDER, sz="4")
                        p = cell.paragraphs[0]
                        p.paragraph_format.space_before = Pt(1)
                        p.paragraph_format.space_after = Pt(1)
                        if c_idx in (0, 2, 3):
                            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                        if p.runs:
                            p.runs[0].font.size = Pt(8.5)

                doc.add_paragraph().paragraph_format.space_after = Pt(4)

            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            doc.save(output_path)
            return output_path
        except Exception as e:
            logger.error(f"Failed to generate LO DOCX: {e}")
            raise DocumentGenerationError(f"Learning Outcomes DOCX generation failed: {str(e)}")

    @staticmethod
    def generate_copo_matrix_docx(
        subject_name: str,
        course_code: str,
        pos: List[Dict[str, Any]],
        cos: List[Dict[str, Any]],
        mappings: List[Dict[str, Any]],
        output_path: str,
        pis: Optional[List[Dict[str, Any]]] = None,
        institution_name: Optional[str] = None,
        department: Optional[str] = None,
    ) -> str:
        """Generates Program Outcomes, Performance Indicators, and CO-PO Articulation Matrix report."""
        try:
            doc = docx.Document()
            for sec in doc.sections:
                sec.orientation = WD_ORIENT.LANDSCAPE
                sec.page_width = Inches(11.0)
                sec.page_height = Inches(8.5)
                sec.top_margin = Inches(0.6)
                sec.bottom_margin = Inches(0.6)
                sec.left_margin = Inches(0.6)
                sec.right_margin = Inches(0.6)

            _add_institution_header(
                doc=doc,
                title="Program Outcomes & CO-PO Articulation Matrix Report",
                subtitle=f"Course: {subject_name} ({course_code}) — NBA Criterion 2 & 3 Compliance",
                institution_name=institution_name,
                department=department,
            )

            # Section 1: Matrix Table
            p_mh = doc.add_paragraph()
            p_mh.paragraph_format.space_before = Pt(4)
            p_mh.paragraph_format.space_after = Pt(4)
            r_mh = p_mh.add_run("1. CO-PO Correlation Matrix (Articulation Table)\n")
            r_mh.bold = True
            r_mh.font.size = Pt(11)
            r_mh.font.color.rgb = COLOR_NAVY

            po_codes = [p.get("po_code") for p in pos] or [f"PO{i}" for i in range(1, 13)]
            matrix_headers = ["CO Code"] + po_codes

            matrix_table = doc.add_table(rows=1, cols=len(matrix_headers))
            matrix_table.alignment = WD_TABLE_ALIGNMENT.CENTER
            _format_header_row(matrix_table.rows[0], matrix_headers)

            # Build mapping lookup: (co_code, po_code) -> level
            mapping_lookup: Dict[Tuple[str, str], int] = {}
            for m in mappings:
                c = m.get("co_code") or ""
                p = m.get("po_code") or ""
                lvl = m.get("approved_level")
                if lvl is None:
                    lvl = m.get("suggested_level", 0)
                mapping_lookup[(c, p)] = lvl

            col_sums: Dict[str, int] = {p: 0 for p in po_codes}
            col_counts: Dict[str, int] = {p: 0 for p in po_codes}

            for r_idx, co in enumerate(cos):
                co_code = co.get("co_code", f"CO{r_idx+1}")
                row_cells = matrix_table.add_row().cells
                row_cells[0].text = co_code

                for c_idx, po_code in enumerate(po_codes, 1):
                    lvl = mapping_lookup.get((co_code, po_code), 0)
                    row_cells[c_idx].text = str(lvl) if lvl > 0 else "-"
                    if lvl > 0:
                        col_sums[po_code] += lvl
                        col_counts[po_code] += 1

                bg = HEX_ROW_ALT if r_idx % 2 == 1 else "FFFFFF"
                for c_idx, cell in enumerate(row_cells):
                    _set_cell_background(cell, bg)
                    _set_cell_padding(cell, top=60, bottom=60, left=60, right=60)
                    _set_cell_borders(cell, color=HEX_BORDER, sz="4")
                    p = cell.paragraphs[0]
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    p.paragraph_format.space_before = Pt(1)
                    p.paragraph_format.space_after = Pt(1)
                    if p.runs:
                        p.runs[0].font.size = Pt(8.5)

            # Average row
            avg_row = matrix_table.add_row().cells
            avg_row[0].text = "Average"
            for c_idx, po_code in enumerate(po_codes, 1):
                count = col_counts[po_code]
                if count > 0:
                    avg_val = round(col_sums[po_code] / count, 2)
                    avg_row[c_idx].text = str(avg_val)
                else:
                    avg_row[c_idx].text = "-"

            for cell in avg_row:
                _set_cell_background(cell, "E2E8F0")
                _set_cell_padding(cell, top=60, bottom=60, left=60, right=60)
                _set_cell_borders(cell, color="94A3B8", sz="6")
                p = cell.paragraphs[0]
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.space_before = Pt(1)
                p.paragraph_format.space_after = Pt(1)
                if p.runs:
                    p.runs[0].font.bold = True
                    p.runs[0].font.size = Pt(8.5)

            p_note = doc.add_paragraph()
            p_note.paragraph_format.space_before = Pt(3)
            p_note.paragraph_format.space_after = Pt(8)
            r_nt = p_note.add_run("Correlation Scale: 3 = Substantial (High) | 2 = Moderate (Medium) | 1 = Slight (Low) | '-' = No Correlation")
            r_nt.font.size = Pt(8)
            r_nt.font.color.rgb = COLOR_MUTED

            # Section 2: Program Outcomes Definitions
            p_poh = doc.add_paragraph()
            p_poh.paragraph_format.space_before = Pt(4)
            p_poh.paragraph_format.space_after = Pt(4)
            r_poh = p_poh.add_run("2. Program Outcomes (POs) & Program Specific Outcomes (PSOs)\n")
            r_poh.bold = True
            r_poh.font.size = Pt(11)
            r_poh.font.color.rgb = COLOR_NAVY

            po_table = doc.add_table(rows=1, cols=3)
            po_table.alignment = WD_TABLE_ALIGNMENT.CENTER
            _format_header_row(po_table.rows[0], ["Code", "Category", "Graduate Attribute / Program Outcome Statement"])

            for idx, po in enumerate(pos):
                row_cells = po_table.add_row().cells
                row_cells[0].text = po.get("po_code", f"PO{idx+1}")
                row_cells[1].text = po.get("category", "PO")
                row_cells[2].text = po.get("statement", "")

                bg = HEX_ROW_ALT if idx % 2 == 1 else "FFFFFF"
                for c_idx, cell in enumerate(row_cells):
                    _set_cell_background(cell, bg)
                    _set_cell_padding(cell, top=60, bottom=60, left=80, right=80)
                    _set_cell_borders(cell, color=HEX_BORDER, sz="4")
                    p = cell.paragraphs[0]
                    p.paragraph_format.space_before = Pt(1)
                    p.paragraph_format.space_after = Pt(1)
                    if c_idx in (0, 1):
                        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    if p.runs:
                        p.runs[0].font.size = Pt(8.5)

            # Section 3: Mapping Justifications & Rationales
            if any(m.get("rationale") for m in mappings):
                doc.add_paragraph().paragraph_format.space_after = Pt(4)
                p_jh = doc.add_paragraph()
                p_jh.paragraph_format.space_before = Pt(6)
                p_jh.paragraph_format.space_after = Pt(4)
                r_jh = p_jh.add_run("3. Academic Mapping Justifications & Rationales\n")
                r_jh.bold = True
                r_jh.font.size = Pt(11)
                r_jh.font.color.rgb = COLOR_NAVY

                j_table = doc.add_table(rows=1, cols=4)
                j_table.alignment = WD_TABLE_ALIGNMENT.CENTER
                _format_header_row(j_table.rows[0], ["Course Outcome", "Program Outcome", "Level", "Mapping Justification"])

                just_mappings = [m for m in mappings if m.get("rationale")]
                for idx, m in enumerate(just_mappings):
                    lvl = m.get("approved_level") or m.get("suggested_level", 0)
                    row_cells = j_table.add_row().cells
                    row_cells[0].text = m.get("co_code", "")
                    row_cells[1].text = m.get("po_code", "")
                    row_cells[2].text = str(lvl)
                    row_cells[3].text = m.get("rationale", "")

                    bg = HEX_ROW_ALT if idx % 2 == 1 else "FFFFFF"
                    for c_idx, cell in enumerate(row_cells):
                        _set_cell_background(cell, bg)
                        _set_cell_padding(cell, top=60, bottom=60, left=80, right=80)
                        _set_cell_borders(cell, color=HEX_BORDER, sz="4")
                        p = cell.paragraphs[0]
                        p.paragraph_format.space_before = Pt(1)
                        p.paragraph_format.space_after = Pt(1)
                        if c_idx in (0, 1, 2):
                            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                        if p.runs:
                            p.runs[0].font.size = Pt(8.5)

            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            doc.save(output_path)
            return output_path
        except Exception as e:
            logger.error(f"Failed to generate CO-PO DOCX: {e}")
            raise DocumentGenerationError(f"CO-PO Matrix DOCX generation failed: {str(e)}")

    @staticmethod
    def generate_obe_matrix_docx(
        subject_name: str,
        course_code: str,
        traceability_rows: List[Dict[str, Any]],
        output_path: str,
        institution_name: Optional[str] = None,
        department: Optional[str] = None,
    ) -> str:
        """Generates complete CO→LO→PI→PO traceability matrix document."""
        try:
            doc = docx.Document()
            for sec in doc.sections:
                sec.orientation = WD_ORIENT.LANDSCAPE
                sec.page_width = Inches(11.0)
                sec.page_height = Inches(8.5)
                sec.top_margin = Inches(0.6)
                sec.bottom_margin = Inches(0.6)
                sec.left_margin = Inches(0.6)
                sec.right_margin = Inches(0.6)

            _add_institution_header(
                doc=doc,
                title="Comprehensive OBE Traceability Matrix (CO → LO → PI → PO)",
                subtitle=f"Course: {subject_name} ({course_code}) — Full Curriculum & Graduate Attribute Traceability",
                institution_name=institution_name,
                department=department,
            )

            headers = ["Course Outcome (CO)", "Unit", "Learning Outcome (LO)", "Bloom Level", "Mapped PI", "Mapped PO", "Strength"]
            table = doc.add_table(rows=1, cols=len(headers))
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
            _format_header_row(table.rows[0], headers)

            for idx, r in enumerate(traceability_rows):
                row_cells = table.add_row().cells
                row_cells[0].text = r.get("co_code", "")
                row_cells[1].text = f"Unit {r.get('unit_number', '-')}"
                row_cells[2].text = f"{r.get('lo_code', '')}: {r.get('lo_statement', '')}"
                row_cells[3].text = r.get("bloom_level", "")
                row_cells[4].text = r.get("pi_code", "-")
                row_cells[5].text = r.get("po_code", "-")
                row_cells[6].text = str(r.get("level", 3))

                bg = HEX_ROW_ALT if idx % 2 == 1 else "FFFFFF"
                for c_idx, cell in enumerate(row_cells):
                    _set_cell_background(cell, bg)
                    _set_cell_padding(cell, top=60, bottom=60, left=60, right=60)
                    _set_cell_borders(cell, color=HEX_BORDER, sz="4")
                    p = cell.paragraphs[0]
                    p.paragraph_format.space_before = Pt(1)
                    p.paragraph_format.space_after = Pt(1)
                    if c_idx in (0, 1, 3, 4, 5, 6):
                        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    if p.runs:
                        p.runs[0].font.size = Pt(8.0)

            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            doc.save(output_path)
            return output_path
        except Exception as e:
            logger.error(f"Failed to generate OBE Matrix DOCX: {e}")
            raise DocumentGenerationError(f"OBE Matrix DOCX generation failed: {str(e)}")

    @staticmethod
    def generate_question_bank_docx(
        subject_name: str,
        course_code: str,
        questions: List[Dict[str, Any]],
        output_path: str,
        include_answers: bool = True,
        institution_name: Optional[str] = None,
        department: Optional[str] = None,
    ) -> str:
        """Generates comprehensive subject question bank with model answers and Bloom tags."""
        try:
            doc = docx.Document()
            for sec in doc.sections:
                sec.top_margin = Inches(0.8)
                sec.bottom_margin = Inches(0.8)
                sec.left_margin = Inches(0.8)
                sec.right_margin = Inches(0.8)

            _add_institution_header(
                doc=doc,
                title="Comprehensive Subject Question Bank & Assessment Repository",
                subtitle=f"Syllabus-Aligned Question Bank with Cognitive Bloom Levels",
                institution_name=institution_name,
                department=department,
            )

            meta_items = [
                ("Course Title", subject_name),
                ("Course Code", course_code),
                ("Total Questions", f"{len(questions)} Questions"),
                ("Academic Year", settings.academic_year),
            ]
            _add_metadata_table(doc, meta_items, cols=2)

            # Group questions by unit
            unit_map: Dict[str, List[Dict[str, Any]]] = {}
            for q in questions:
                u_num = q.get("unit_number") or "General"
                u_key = f"Unit {u_num}" if str(u_num).isdigit() else str(u_num)
                if u_key not in unit_map:
                    unit_map[u_key] = []
                unit_map[u_key].append(q)

            for u_title, u_questions in unit_map.items():
                p_uh = doc.add_paragraph()
                p_uh.paragraph_format.space_before = Pt(8)
                p_uh.paragraph_format.space_after = Pt(4)
                r_uh = p_uh.add_run(f"=== {u_title.upper()} ({len(u_questions)} Questions) ===")
                r_uh.bold = True
                r_uh.font.size = Pt(11)
                r_uh.font.color.rgb = COLOR_NAVY

                for idx, q in enumerate(u_questions, 1):
                    q_text = q.get("question_text", "")
                    marks = q.get("marks", 5)
                    co = q.get("co_code") or ""
                    bloom = q.get("bloom_level") or ""
                    diff = q.get("difficulty") or "MEDIUM"
                    q_type = q.get("question_type") or "DESCRIPTIVE"
                    ref_ans = q.get("reference_answer") or ""
                    marking = q.get("marking_scheme") or ""

                    q_table = doc.add_table(rows=1, cols=2)
                    q_table.alignment = WD_TABLE_ALIGNMENT.CENTER
                    q_table.columns[0].width = Inches(5.6)
                    q_table.columns[1].width = Inches(1.4)

                    c_left = q_table.rows[0].cells[0]
                    c_right = q_table.rows[0].cells[1]
                    _set_cell_padding(c_left, top=60, bottom=60, left=80, right=80)
                    _set_cell_padding(c_right, top=60, bottom=60, left=80, right=80)

                    p_q = c_left.paragraphs[0]
                    r_qn = p_q.add_run(f"Q{idx}. ")
                    r_qn.bold = True
                    r_qn.font.size = Pt(9.5)
                    p_q.add_run(q_text).font.size = Pt(9.5)

                    p_m = c_right.paragraphs[0]
                    p_m.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                    r_mk = p_m.add_run(f"[{marks}M | {diff}]\n")
                    r_mk.bold = True
                    r_mk.font.size = Pt(9)

                    tags = []
                    if co: tags.append(co)
                    if bloom: tags.append(bloom)
                    if q_type: tags.append(q_type)
                    r_tag = p_m.add_run(f"({', '.join(tags)})")
                    r_tag.font.size = Pt(8)
                    r_tag.font.color.rgb = COLOR_MUTED

                    if include_answers and ref_ans:
                        p_ans = doc.add_paragraph()
                        p_ans.paragraph_format.space_before = Pt(2)
                        p_ans.paragraph_format.space_after = Pt(2)
                        r_ath = p_ans.add_run("  Model Solution: ")
                        r_ath.bold = True
                        r_ath.font.size = Pt(8.5)
                        r_ath.font.color.rgb = COLOR_SLATE
                        p_ans.add_run(ref_ans).font.size = Pt(8.5)

                    if include_answers and marking:
                        p_mk = doc.add_paragraph()
                        p_mk.paragraph_format.space_before = Pt(1)
                        p_mk.paragraph_format.space_after = Pt(4)
                        r_mkh = p_mk.add_run("  Marking Rubric: ")
                        r_mkh.bold = True
                        r_mkh.font.size = Pt(8.5)
                        r_mkh.font.color.rgb = COLOR_SLATE
                        p_mk.add_run(str(marking)).font.size = Pt(8.5)

                    doc.add_paragraph().paragraph_format.space_after = Pt(2)

            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            doc.save(output_path)
            return output_path
        except Exception as e:
            logger.error(f"Failed to generate Question Bank DOCX: {e}")
            raise DocumentGenerationError(f"Question Bank DOCX generation failed: {str(e)}")

    @staticmethod
    def generate_course_dossier_docx(
        subject_info: Dict[str, Any],
        output_path: str,
        syllabus_data: Optional[Dict[str, Any]] = None,
        cos_data: Optional[List[Dict[str, Any]]] = None,
        los_data: Optional[List[Dict[str, Any]]] = None,
        copo_data: Optional[Dict[str, Any]] = None,
        aap_data: Optional[Dict[str, Any]] = None,
        questions_data: Optional[List[Dict[str, Any]]] = None,
        exams_data: Optional[List[Dict[str, Any]]] = None,
        assignments_data: Optional[List[Dict[str, Any]]] = None,
        institution_name: Optional[str] = None,
        department: Optional[str] = None,
    ) -> str:
        """Generates comprehensive Master Course File / NBA-NAAC Accreditation Dossier."""
        try:
            doc = docx.Document()
            for sec in doc.sections:
                sec.top_margin = Inches(0.8)
                sec.bottom_margin = Inches(0.8)
                sec.left_margin = Inches(0.8)
                sec.right_margin = Inches(0.8)

            subject_name = subject_info.get("name", "Course")
            course_code = subject_info.get("course_code", "ITXXX")

            # Cover Page
            _add_institution_header(
                doc=doc,
                title="NBA / NAAC ACCREDITATION COURSE DOSSIER (COURSE FILE)",
                subtitle=f"Complete Course Documentation & OBE Assessment File — Academic Year {settings.academic_year}",
                institution_name=institution_name,
                department=department,
            )

            meta_items = [
                ("Course Title", subject_name),
                ("Course Code", course_code),
                ("Credits", f"{subject_info.get('credits', 3)} Credits"),
                ("Teaching Hours", f"{subject_info.get('teaching_hours', 45)} Hours"),
                ("Semester", str(subject_info.get("semester", "VI"))),
                ("Academic Year", settings.academic_year),
                ("Department", department or settings.institution_department),
                ("Document Type", "Comprehensive Master Course Dossier"),
            ]
            _add_metadata_table(doc, meta_items, cols=2)

            # Table of Contents
            p_toc = doc.add_paragraph()
            p_toc.paragraph_format.space_before = Pt(8)
            p_toc.paragraph_format.space_after = Pt(4)
            r_th = p_toc.add_run("Table of Contents / Dossier Components\n")
            r_th.bold = True
            r_th.font.size = Pt(11.5)
            r_th.font.color.rgb = COLOR_NAVY

            toc_items = [
                "Section 1: Course Overview & Modular Syllabus Outline",
                "Section 2: Course Outcomes (COs) & Bloom Taxonomy Mapping",
                "Section 3: Unit-Wise Learning Outcomes (LOs)",
                "Section 4: Program Outcomes & CO-PO Articulation Matrix",
                "Section 5: 15-Week Academic Activity Plan (AAP) / Lesson Schedule",
                "Section 6: Comprehensive Question Bank Repository",
                "Section 7: Examination Papers & Marking Schemes (MSE & ESE)",
                "Section 8: Continuous Assessment Assignments",
            ]
            for itm in toc_items:
                p_ti = doc.add_paragraph()
                p_ti.paragraph_format.space_before = Pt(1)
                p_ti.paragraph_format.space_after = Pt(1)
                r_num = p_ti.add_run("  ✔ ")
                r_num.font.color.rgb = RGBColor(16, 185, 129)
                p_ti.add_run(itm).font.size = Pt(9.5)

            doc.add_page_break()

            # Section 1: Syllabus
            p_s1 = doc.add_paragraph()
            p_s1.paragraph_format.space_before = Pt(4)
            p_s1.paragraph_format.space_after = Pt(4)
            r_s1 = p_s1.add_run("Section 1: Course Overview & Modular Syllabus\n")
            r_s1.bold = True
            r_s1.font.size = Pt(12)
            r_s1.font.color.rgb = COLOR_NAVY

            units = (syllabus_data or {}).get("units", [])
            if units:
                s_headers = ["Unit", "Module Title", "Hours", "Topics Covered"]
                s_table = doc.add_table(rows=1, cols=len(s_headers))
                s_table.alignment = WD_TABLE_ALIGNMENT.CENTER
                _format_header_row(s_table.rows[0], s_headers)
                for idx, u in enumerate(units):
                    row_cells = s_table.add_row().cells
                    row_cells[0].text = f"Unit {u.get('unit_number', idx+1)}"
                    row_cells[1].text = u.get("title", "")
                    row_cells[2].text = str(u.get("hours", "-"))
                    tp = u.get("topics", [])
                    row_cells[3].text = ", ".join(tp) if isinstance(tp, list) else str(tp)
                    bg = HEX_ROW_ALT if idx % 2 == 1 else "FFFFFF"
                    for c_idx, cell in enumerate(row_cells):
                        _set_cell_background(cell, bg)
                        _set_cell_padding(cell, top=60, bottom=60, left=80, right=80)
                        _set_cell_borders(cell, color=HEX_BORDER, sz="4")
                        p = cell.paragraphs[0]
                        p.paragraph_format.space_before = Pt(1)
                        p.paragraph_format.space_after = Pt(1)
                        if c_idx in (0, 2): p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                        if p.runs: p.runs[0].font.size = Pt(8.5)
            else:
                doc.add_paragraph("No structured syllabus units registered yet.").italic = True

            doc.add_page_break()

            # Section 2: COs
            p_s2 = doc.add_paragraph()
            p_s2.paragraph_format.space_before = Pt(4)
            p_s2.paragraph_format.space_after = Pt(4)
            r_s2 = p_s2.add_run("Section 2: Course Outcomes (COs) & Bloom Analysis\n")
            r_s2.bold = True
            r_s2.font.size = Pt(12)
            r_s2.font.color.rgb = COLOR_NAVY

            if cos_data:
                co_headers = ["CO Code", "Course Outcome Statement", "Bloom Level", "Units"]
                co_table = doc.add_table(rows=1, cols=len(co_headers))
                co_table.alignment = WD_TABLE_ALIGNMENT.CENTER
                _format_header_row(co_table.rows[0], co_headers)
                for idx, co in enumerate(cos_data):
                    row_cells = co_table.add_row().cells
                    row_cells[0].text = co.get("co_code", f"CO{idx+1}")
                    row_cells[1].text = co.get("statement", "")
                    row_cells[2].text = co.get("bloom_level", "Apply")
                    u = co.get("supporting_units", [])
                    row_cells[3].text = ", ".join(map(str, u)) if isinstance(u, list) and u else "-"
                    bg = HEX_ROW_ALT if idx % 2 == 1 else "FFFFFF"
                    for c_idx, cell in enumerate(row_cells):
                        _set_cell_background(cell, bg)
                        _set_cell_padding(cell, top=60, bottom=60, left=80, right=80)
                        _set_cell_borders(cell, color=HEX_BORDER, sz="4")
                        p = cell.paragraphs[0]
                        p.paragraph_format.space_before = Pt(1)
                        p.paragraph_format.space_after = Pt(1)
                        if c_idx in (0, 2, 3): p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                        if p.runs: p.runs[0].font.size = Pt(8.5)
            else:
                doc.add_paragraph("Course Outcomes pending generation.").italic = True

            doc.add_page_break()

            # Section 3: LOs
            p_s3 = doc.add_paragraph()
            p_s3.paragraph_format.space_before = Pt(4)
            p_s3.paragraph_format.space_after = Pt(4)
            r_s3 = p_s3.add_run("Section 3: Unit-Wise Learning Outcomes (LOs)\n")
            r_s3.bold = True
            r_s3.font.size = Pt(12)
            r_s3.font.color.rgb = COLOR_NAVY

            if los_data:
                lo_headers = ["LO Code", "Unit", "Learning Outcome Statement", "Bloom Level"]
                lo_table = doc.add_table(rows=1, cols=len(lo_headers))
                lo_table.alignment = WD_TABLE_ALIGNMENT.CENTER
                _format_header_row(lo_table.rows[0], lo_headers)
                for idx, lo in enumerate(los_data):
                    row_cells = lo_table.add_row().cells
                    row_cells[0].text = lo.get("lo_code", f"LO{idx+1}")
                    row_cells[1].text = f"Unit {lo.get('unit_number', '-')}"
                    row_cells[2].text = lo.get("statement", "")
                    row_cells[3].text = lo.get("bloom_level", "Understand")
                    bg = HEX_ROW_ALT if idx % 2 == 1 else "FFFFFF"
                    for c_idx, cell in enumerate(row_cells):
                        _set_cell_background(cell, bg)
                        _set_cell_padding(cell, top=60, bottom=60, left=80, right=80)
                        _set_cell_borders(cell, color=HEX_BORDER, sz="4")
                        p = cell.paragraphs[0]
                        p.paragraph_format.space_before = Pt(1)
                        p.paragraph_format.space_after = Pt(1)
                        if c_idx in (0, 1, 3): p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                        if p.runs: p.runs[0].font.size = Pt(8.5)
            else:
                doc.add_paragraph("Learning Outcomes pending generation.").italic = True

            doc.add_page_break()

            # Section 4: CO-PO Matrix
            p_s4 = doc.add_paragraph()
            p_s4.paragraph_format.space_before = Pt(4)
            p_s4.paragraph_format.space_after = Pt(4)
            r_s4 = p_s4.add_run("Section 4: CO-PO Articulation Matrix\n")
            r_s4.bold = True
            r_s4.font.size = Pt(12)
            r_s4.font.color.rgb = COLOR_NAVY

            pos = (copo_data or {}).get("pos", [])
            mappings = (copo_data or {}).get("mappings", [])
            if cos_data and pos:
                po_codes = [p.get("po_code") for p in pos]
                copo_headers = ["CO"] + po_codes
                m_table = doc.add_table(rows=1, cols=len(copo_headers))
                m_table.alignment = WD_TABLE_ALIGNMENT.CENTER
                _format_header_row(m_table.rows[0], copo_headers)

                lookup = {(m.get("co_code"), m.get("po_code")): m.get("approved_level") or m.get("suggested_level", 0) for m in mappings}
                for idx, co in enumerate(cos_data):
                    code = co.get("co_code", f"CO{idx+1}")
                    row_cells = m_table.add_row().cells
                    row_cells[0].text = code
                    for c_idx, po_code in enumerate(po_codes, 1):
                        lvl = lookup.get((code, po_code), 0)
                        row_cells[c_idx].text = str(lvl) if lvl > 0 else "-"
                    bg = HEX_ROW_ALT if idx % 2 == 1 else "FFFFFF"
                    for cell in row_cells:
                        _set_cell_background(cell, bg)
                        _set_cell_padding(cell, top=60, bottom=60, left=60, right=60)
                        _set_cell_borders(cell, color=HEX_BORDER, sz="4")
                        p = cell.paragraphs[0]
                        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                        p.paragraph_format.space_before = Pt(1)
                        p.paragraph_format.space_after = Pt(1)
                        if p.runs: p.runs[0].font.size = Pt(8.5)
            else:
                doc.add_paragraph("CO-PO mapping pending completion.").italic = True

            doc.add_page_break()

            # Section 5: AAP Summary
            p_s5 = doc.add_paragraph()
            p_s5.paragraph_format.space_before = Pt(4)
            p_s5.paragraph_format.space_after = Pt(4)
            r_s5 = p_s5.add_run("Section 5: Academic Activity Plan (AAP) / 15-Week Delivery Plan\n")
            r_s5.bold = True
            r_s5.font.size = Pt(12)
            r_s5.font.color.rgb = COLOR_NAVY

            weeks = (aap_data or {}).get("weeks", [])
            if weeks:
                a_headers = ["Wk", "Unit", "Topics Planned", "Teaching Method", "CO", "Hrs"]
                a_table = doc.add_table(rows=1, cols=len(a_headers))
                a_table.alignment = WD_TABLE_ALIGNMENT.CENTER
                _format_header_row(a_table.rows[0], a_headers)
                for idx, w in enumerate(weeks):
                    row_cells = a_table.add_row().cells
                    row_cells[0].text = str(w.get("week_number", idx+1))
                    row_cells[1].text = f"Unit {w.get('unit_number', '')}"
                    tp = w.get("topics_covered", [])
                    row_cells[2].text = ", ".join(tp) if isinstance(tp, list) else str(tp)
                    row_cells[3].text = str(w.get("teaching_method", "Lecture"))
                    row_cells[4].text = str(w.get("co_mapped", ""))
                    row_cells[5].text = str(w.get("planned_hours", 3))
                    bg = HEX_ROW_ALT if idx % 2 == 1 else "FFFFFF"
                    for c_idx, cell in enumerate(row_cells):
                        _set_cell_background(cell, bg)
                        _set_cell_padding(cell, top=60, bottom=60, left=60, right=60)
                        _set_cell_borders(cell, color=HEX_BORDER, sz="4")
                        p = cell.paragraphs[0]
                        p.paragraph_format.space_before = Pt(1)
                        p.paragraph_format.space_after = Pt(1)
                        if c_idx in (0, 1, 4, 5): p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                        if p.runs: p.runs[0].font.size = Pt(8.0)
            else:
                doc.add_paragraph("AAP Delivery Plan pending generation.").italic = True

            doc.add_page_break()

            # Section 6: Question Bank Summary
            p_s6 = doc.add_paragraph()
            p_s6.paragraph_format.space_before = Pt(4)
            p_s6.paragraph_format.space_after = Pt(4)
            r_s6 = p_s6.add_run(f"Section 6: Question Bank ({len(questions_data or [])} Questions)\n")
            r_s6.bold = True
            r_s6.font.size = Pt(12)
            r_s6.font.color.rgb = COLOR_NAVY

            if questions_data:
                for idx, q in enumerate(questions_data[:30], 1):  # Cap first 30 in dossier
                    p_q = doc.add_paragraph()
                    p_q.paragraph_format.space_before = Pt(2)
                    p_q.paragraph_format.space_after = Pt(2)
                    r_qn = p_q.add_run(f"Q{idx}. [{q.get('marks', 5)}M | {q.get('bloom_level', '')} | {q.get('co_code', '')}] ")
                    r_qn.bold = True
                    r_qn.font.size = Pt(9)
                    p_q.add_run(q.get("question_text", "")).font.size = Pt(9)
                if len(questions_data) > 30:
                    doc.add_paragraph(f"... and {len(questions_data) - 30} additional questions in complete question repository.").italic = True
            else:
                doc.add_paragraph("Question Bank empty.").italic = True

            doc.add_page_break()

            # Section 7: Exams Summary
            p_s7 = doc.add_paragraph()
            p_s7.paragraph_format.space_before = Pt(4)
            p_s7.paragraph_format.space_after = Pt(4)
            r_s7 = p_s7.add_run("Section 7: Examination Papers & Assessments\n")
            r_s7.bold = True
            r_s7.font.size = Pt(12)
            r_s7.font.color.rgb = COLOR_NAVY

            if exams_data:
                for ex in exams_data:
                    p_e = doc.add_paragraph()
                    p_e.paragraph_format.space_before = Pt(3)
                    p_e.paragraph_format.space_after = Pt(2)
                    r_eh = p_e.add_run(f"• {ex.get('exam_type')}: {ex.get('title')} ({ex.get('total_marks')} Marks, Status: {ex.get('status')})\n")
                    r_eh.bold = True
                    r_eh.font.size = Pt(9.5)
            else:
                doc.add_paragraph("No examinations configured yet.").italic = True

            # Section 8: Assignments Summary
            p_s8 = doc.add_paragraph()
            p_s8.paragraph_format.space_before = Pt(6)
            p_s8.paragraph_format.space_after = Pt(4)
            r_s8 = p_s8.add_run("Section 8: Continuous Assessment Assignments\n")
            r_s8.bold = True
            r_s8.font.size = Pt(12)
            r_s8.font.color.rgb = COLOR_NAVY

            if assignments_data:
                for asg in assignments_data:
                    p_a = doc.add_paragraph()
                    p_a.paragraph_format.space_before = Pt(3)
                    p_a.paragraph_format.space_after = Pt(2)
                    r_ah = p_a.add_run(f"• {asg.get('title')} ({asg.get('total_marks')} Marks, Status: {asg.get('status')})\n")
                    r_ah.bold = True
                    r_ah.font.size = Pt(9.5)
            else:
                doc.add_paragraph("No continuous assessment assignments configured yet.").italic = True

            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            doc.save(output_path)
            return output_path
        except Exception as e:
            logger.error(f"Failed to generate Course Dossier DOCX: {e}")
            raise DocumentGenerationError(f"Course Dossier DOCX generation failed: {str(e)}")
