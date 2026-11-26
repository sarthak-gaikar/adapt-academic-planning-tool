"""
ADAPT — Institutional Knowledge Base & PI-PO Service

Authoritative ingestion and retrieval of institutional PO-Competency-PI relationships
from `backend/knowledge_base/institutional/po_pi_mapping.pdf`.
"""

import re
from pathlib import Path
from typing import Any, Dict, List, Optional
import fitz
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.logging import get_logger
from app.models.performance_indicator import PerformanceIndicator
from app.models.program_outcome import ProgramOutcome

logger = get_logger("rag.institutional_service")
settings = get_settings()

BLOOM_LEVEL_DIGITS = {
    "1": "Remembering",
    "2": "Understanding",
    "3": "Applying",
    "4": "Analyzing",
    "5": "Evaluating",
    "6": "Creating",
}

# Standard short titles for PO1-PO12 from institutional syllabus/AAP
PO_SHORT_LABELS = {
    "PO1": "Knowledge A",
    "PO2": "Analysis",
    "PO3": "Design",
    "PO4": "Investigation",
    "PO5": "Modern Tools",
    "PO6": "Society",
    "PO7": "Environment & sustainability",
    "PO8": "Ethics T",
    "PO9": "Teamwork C",
    "PO10": "Communication",
    "PO11": "Project Mgt",
    "PO12": "Lifelong learning",
}


def parse_po_pi_mapping_pdf(pdf_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Parse `po_pi_mapping.pdf` to extract all approved Performance Indicators.
    
    Each item contains:
    - po_code: str (e.g. 'PO1', 'PO12')
    - pi_code: str (e.g. '1.4.1', '12.1.1')
    - bloom_level: str (e.g. 'Remembering', 'Understanding', ...)
    - statement: str
    """
    if pdf_path is None:
        # 1. Primary: relative to this file's backend directory
        backend_dir = Path(__file__).resolve().parent.parent.parent
        file_candidate = backend_dir / "knowledge_base" / "institutional" / "po_pi_mapping.pdf"
        if file_candidate.exists():
            pdf_path = file_candidate
        else:
            base_dir = Path(settings.knowledge_base_dir).resolve()
            pdf_path = base_dir / "po_pi_mapping.pdf"
            if not pdf_path.exists():
                pdf_path = base_dir / "institutional" / "po_pi_mapping.pdf"
            if not pdf_path.exists():
                pdf_path = Path("backend/knowledge_base/institutional/po_pi_mapping.pdf").resolve()
            if not pdf_path.exists():
                pdf_path = Path("knowledge_base/institutional/po_pi_mapping.pdf").resolve()

    if not pdf_path.exists():
        logger.warning(f"Authoritative PO-PI PDF not found at: {pdf_path}")
        return []

    doc = fitz.open(str(pdf_path))
    pis: List[Dict[str, Any]] = []

    for i in range(len(doc)):
        po_num = i + 1
        po_code = f"PO{po_num}"
        text = doc[i].get_text()
        lines = text.split("\n")
        current_pi: Optional[Dict[str, Any]] = None

        for line in lines:
            line_s = line.strip()
            # Match line starting with 'PI <num>.<num>.<num>'
            m = re.match(r"^PI\s+(\d+\.\d+\.\d+)\s*(.*)", line_s)
            if m:
                if current_pi:
                    current_pi["statement"] = " ".join(current_pi["statement"].split())
                    pis.append(current_pi)

                pi_code = m.group(1)
                rest = m.group(2).strip()
                # Check for explicit Bloom taxonomy prefix e.g. 'Remembering: ...'
                bloom_m = re.match(
                    r"^(Remembering|Understanding|Applying|Analyzing|Evaluating|Creating|Responding|Valuing)[:\s]+(.*)",
                    rest,
                    re.I,
                )
                if bloom_m:
                    bloom = bloom_m.group(1).capitalize()
                    stmt = bloom_m.group(2).strip()
                else:
                    # Infer bloom from the 3rd digit of pi_code (e.g. 1.4.1 -> 1 -> Remembering)
                    parts = pi_code.split(".")
                    last_digit = parts[-1] if len(parts) >= 3 else "1"
                    bloom = BLOOM_LEVEL_DIGITS.get(last_digit, "Remembering")
                    stmt = rest

                current_pi = {
                    "po_code": po_code,
                    "pi_code": pi_code,
                    "bloom_level": bloom,
                    "statement": stmt,
                }
            elif current_pi:
                # Stop PI statement if starting a new section, competency header or footer
                if (
                    re.match(r"^\d+\.\d+\s+", line_s)
                    or "PO-Competency" in line_s
                    or "PS:" in line_s
                    or "Competency" in line_s
                ):
                    current_pi["statement"] = " ".join(current_pi["statement"].split())
                    pis.append(current_pi)
                    current_pi = None
                else:
                    current_pi["statement"] += " " + line_s

        if current_pi:
            current_pi["statement"] = " ".join(current_pi["statement"].split())
            pis.append(current_pi)

    logger.info(f"Parsed {len(pis)} authoritative PIs from {pdf_path.name}")
    return pis


async def sync_institutional_pis_to_db(db: AsyncSession, pdf_path: Optional[Path] = None) -> Dict[str, Any]:
    """Idempotently sync the approved PIs from po_pi_mapping.pdf into the database.
    
    Preserves all existing records. Adds missing PIs and updates bloom levels.
    """
    parsed_pis = parse_po_pi_mapping_pdf(pdf_path)
    if not parsed_pis:
        return {"synced": 0, "created": 0, "updated": 0}

    # Fetch POs
    po_res = await db.execute(select(ProgramOutcome).where(ProgramOutcome.is_active == True))
    pos = po_res.scalars().all()
    po_by_code = {po.po_code.upper().replace(" ", ""): po for po in pos}

    # Fetch existing PIs
    pi_res = await db.execute(select(PerformanceIndicator))
    existing_pis = pi_res.scalars().all()
    existing_by_code = {pi.pi_code.upper().replace(" ", "").replace("PI", ""): pi for pi in existing_pis}
    # Also keep exact code map
    existing_exact = {pi.pi_code: pi for pi in existing_pis}

    created = 0
    updated = 0

    for p in parsed_pis:
        po_key = p["po_code"].upper().replace(" ", "")
        po_obj = po_by_code.get(po_key)
        if not po_obj:
            logger.warning(f"Parent {p['po_code']} not found in program_outcomes table.")
            continue

        norm_code = p["pi_code"].upper().replace(" ", "").replace("PI", "")
        existing = existing_by_code.get(norm_code) or existing_exact.get(p["pi_code"])

        if existing:
            # Update bloom_level or statement if missing
            needs_update = False
            if not getattr(existing, "bloom_level", None) and p["bloom_level"]:
                existing.bloom_level = p["bloom_level"]
                needs_update = True
            if not existing.statement and p["statement"]:
                existing.statement = p["statement"]
                needs_update = True
            if needs_update:
                updated += 1
        else:
            # Create new PI record with the institutional code
            new_pi = PerformanceIndicator(
                po_id=po_obj.id,
                pi_code=p["pi_code"],
                statement=p["statement"],
                bloom_level=p["bloom_level"],
                is_active=True,
            )
            db.add(new_pi)
            existing_by_code[norm_code] = new_pi
            existing_exact[p["pi_code"]] = new_pi
            created += 1

    if created > 0 or updated > 0:
        await db.commit()

    logger.info(f"Institutional PI sync: {created} created, {updated} updated (out of {len(parsed_pis)} parsed).")
    return {"total_parsed": len(parsed_pis), "created": created, "updated": updated}


def get_institutional_po_for_pi(pi_code: str) -> Optional[str]:
    """Determine the approved parent PO for a given PI code based on institutional rules.
    
    In VIT / AICTE format:
      - '1.4.1' -> 'PO1'
      - 'PI 1.4.1' or 'PI1.4.1' -> 'PO1'
      - '12.1.1' -> 'PO12'
      - 'PI2.1' -> 'PO2'
    """
    clean = pi_code.strip().upper().replace("P.I.-", "").replace("PI", "").strip()
    match = re.match(r"^(\d+)", clean)
    if match:
        po_num = int(match.group(1))
        if 1 <= po_num <= 12:
            return f"PO{po_num}"
    return None
