"""Universal CV Parser (PDF, DOCX, TXT/MD, LinkedIn paste) with ATS layout diagnostics."""

from __future__ import annotations

import io
import re
from typing import Any

import pdfplumber
from docx import Document
from pypdf import PdfReader

EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{2,3}\)?[\s.-]?)?\d{4,5}[\s.-]?\d{4}")
URL_RE = re.compile(r"(?:https?://)?(?:www\.)?(?:linkedin\.com/in/[\w-]+|github\.com/[\w-]+|[\w.-]+\.(?:dev|io|com|br)/?[\w/-]*)", re.IGNORECASE)

SECTION_PATTERNS: dict[str, list[str]] = {
    "summary": [
        r"^(?:resumo(?:\s+profissional)?|sobre(?:\s+mim)?|objetivo|perfil(?:\s+profissional)?)$",
        r"^(?:summary|professional\s+summary|executive\s+summary|about(?:\s+me)?|profile|objective)$",
    ],
    "experience": [
        r"^(?:experi[êe]ncia(?:\s+profissional)?|hist[óo]rico\s+profissional|trajet[óo]ria|atua[çc][ãa]o)$",
        r"^(?:experience|work\s+experience|professional\s+experience|employment(?:\s+history)?|career\s+history)$",
    ],
    "education": [
        r"^(?:forma[çc][ãa]o(?:\s+acad[êe]mica)?|educa[çc][ãa]o|escolaridade)$",
        r"^(?:education|academic\s+background|qualifications)$",
    ],
    "skills": [
        r"^(?:habilidades|compet[êe]ncias(?:\s+t[ée]cnicas)?|tecnologias|conhecimentos|ferramentas|stack)$",
        r"^(?:skills(?:\s*&\s*tools)?|technical\s+skills|core\s+skills|key\s+skills|core\s+competencies|technologies|tools|expertise|tech\s+stack)$",
    ],
    "projects": [
        r"^(?:projetos(?:\s+relevantes|\s+pessoais)?|portf[óo]lio)$",
        r"^(?:projects|key\s+projects|selected\s+projects|portfolio)$",
    ],
    "certifications": [
        r"^(?:certifica[çc][õo]es|cursos(?:\s+complementares)?|licen[çc]as)$",
        r"^(?:certifications|licenses(?:\s+&\s+certifications)?|courses|credentials)$",
    ],
    "languages": [
        r"^(?:idiomas|l[íi]nguas)$",
        r"^(?:languages)$",
    ],
}

PT_MARKERS = {
    "experiência", "experiencia", "formação", "formacao", "resumo", "habilidades",
    "competências", "desenvolvimento", "responsável", "gestão", "projetos", "idiomas",
    "empresa", "cargo", "atual", "atuação", "resultados", "equipe", "sistemas",
}
EN_MARKERS = {
    "experience", "education", "summary", "skills", "responsible", "developed",
    "managed", "projects", "languages", "company", "present", "results", "team",
    "engineered", "designed", "implemented", "led", "delivered", "architecture",
}


def detect_language(text: str) -> str:
    """Detect whether resume/JD text is predominantly PT-BR or EN."""
    tokens = re.findall(r"[a-zA-ZáéíóúàâêôãõçÁÉÍÓÚÀÂÊÔÃÕÇ]+", text.lower())
    if not tokens:
        return "pt-BR"
    pt_hits = sum(1 for t in tokens if t in PT_MARKERS)
    en_hits = sum(1 for t in tokens if t in EN_MARKERS)
    # Count Portuguese diacritics as extra signal
    diacritics = len(re.findall(r"[ãõçêôáéíóúà]", text.lower()))
    pt_score = pt_hits * 2 + (diacritics * 0.15)
    en_score = en_hits * 2
    return "pt-BR" if pt_score >= en_score else "en-US"


def _normalize_heading(line: str) -> str:
    cleaned = re.sub(r"^[#*\-_•:\s]+|[#*\-_:\s]+$", "", line.strip())
    return cleaned.lower()


def _match_section(line: str) -> str | None:
    norm = _normalize_heading(line)
    if not norm or len(norm) > 48:
        return None
    for section, patterns in SECTION_PATTERNS.items():
        for pat in patterns:
            if re.match(pat, norm, re.IGNORECASE):
                return section
    return None


def parse_structured_resume(raw_text: str) -> dict[str, Any]:
    """Extract clean structured fields from raw resume text for ATS scoring & export."""
    lines = [ln.rstrip() for ln in raw_text.replace("\r\n", "\n").split("\n")]
    non_empty = [ln.strip() for ln in lines if ln.strip()]

    name = non_empty[0].lstrip("# ").strip() if non_empty else ""
    if len(name) > 70 or "@" in name:
        name = ""

    header_block = "\n".join(non_empty[:8])
    emails = EMAIL_RE.findall(header_block) or EMAIL_RE.findall(raw_text)
    phones = PHONE_RE.findall(header_block)
    urls = URL_RE.findall(raw_text)

    sections: dict[str, list[str]] = {}
    current_section = "header"
    sections[current_section] = []

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        matched = _match_section(stripped)
        if matched:
            current_section = matched
            sections.setdefault(current_section, [])
            continue
        sections.setdefault(current_section, []).append(stripped)

    bullets = [
        re.sub(r"^(?:[•\-\*▪▸►–—]|\d+[.)])\s*", "", ln).strip()
        for ln in non_empty
        if re.match(r"^(?:[•\-\*▪▸►–—]|\d+[.)])\s+\S+", ln)
    ]

    words = re.findall(r"\S+", raw_text)
    return {
        "name": name,
        "email": emails[0] if emails else "",
        "phone": phones[0] if phones else "",
        "links": list(dict.fromkeys(urls[:5])),
        "language": detect_language(raw_text),
        "sections_detected": [k for k in sections if k != "header" and sections[k]],
        "sections": {k: "\n".join(v) for k, v in sections.items()},
        "bullets": bullets,
        "bullet_count": len(bullets),
        "word_count": len(words),
        "line_count": len(non_empty),
    }


def parse_pdf_bytes(data: bytes, filename: str = "resume.pdf") -> tuple[str, dict[str, Any]]:
    """Extract text and ATS layout diagnostics (tables, images, columns, pages) from PDF."""
    diagnostics: dict[str, Any] = {
        "file_type": "pdf",
        "filename": filename,
        "page_count": 0,
        "has_tables": False,
        "table_count": 0,
        "has_images": False,
        "image_count": 0,
        "suspected_multi_column": False,
        "is_scanned_image_pdf": False,
        "warnings": [],
    }
    text_parts: list[str] = []

    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            diagnostics["page_count"] = len(pdf.pages)
            multi_col_pages = 0
            for page in pdf.pages:
                page_text = page.extract_text(x_tolerance=2, y_tolerance=3) or ""
                text_parts.append(page_text)

                tables = page.find_tables() or []
                if tables:
                    diagnostics["has_tables"] = True
                    diagnostics["table_count"] += len(tables)

                if page.images:
                    diagnostics["has_images"] = True
                    diagnostics["image_count"] += len(page.images)

                # Heuristic multi-column detector: words clustered simultaneously on left and right halves
                words = page.extract_words() or []
                if len(words) > 40 and page.width:
                    mid = page.width * 0.48
                    left_lines = {round(w["top"] / 8) for w in words if w["x1"] < mid - 12}
                    right_lines = {round(w["top"] / 8) for w in words if w["x0"] > mid + 12}
                    overlap = len(left_lines & right_lines)
                    if overlap >= 10:
                        multi_col_pages += 1

            if multi_col_pages > 0:
                diagnostics["suspected_multi_column"] = True
    except Exception:
        # Fallback to pypdf text extraction
        reader = PdfReader(io.BytesIO(data))
        diagnostics["page_count"] = len(reader.pages)
        for page in reader.pages:
            text_parts.append(page.extract_text() or "")

    full_text = "\n\n".join(p.strip() for p in text_parts if p.strip()).strip()
    if len(full_text) < 80:
        diagnostics["is_scanned_image_pdf"] = True
        diagnostics["warnings"].append(
            "PDF appears to be image-based/scanned with almost no selectable text (major ATS blocker)."
        )
    if diagnostics["has_tables"]:
        diagnostics["warnings"].append(
            f"Detected {diagnostics['table_count']} table(s). Legacy ATS parsers (Workday/Taleo/Gupy) often scramble table content."
        )
    if diagnostics["suspected_multi_column"]:
        diagnostics["warnings"].append(
            "Suspected multi-column layout. Single-column layouts achieve significantly higher ATS parsing accuracy."
        )
    if diagnostics["has_images"]:
        diagnostics["warnings"].append(
            f"Detected {diagnostics['image_count']} embedded image(s)/icons. Avoid photos, skill bars, or icons in ATS resumes."
        )
    if diagnostics["page_count"] > 2:
        diagnostics["warnings"].append(
            f"Resume spans {diagnostics['page_count']} pages. Ideal ATS length is 1–2 pages."
        )

    return full_text, diagnostics


def parse_docx_bytes(data: bytes, filename: str = "resume.docx") -> tuple[str, dict[str, Any]]:
    """Extract text and ATS layout diagnostics from DOCX."""
    doc = Document(io.BytesIO(data))
    paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]

    table_texts: list[str] = []
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                table_texts.append(" | ".join(cells))

    full_text = "\n".join(paragraphs + table_texts).strip()
    image_count = len(doc.inline_shapes)

    warnings: list[str] = []
    if doc.tables:
        warnings.append(
            f"DOCX contains {len(doc.tables)} table(s). Replace layout tables with clean paragraphs/headings for safer ATS parsing."
        )
    if image_count > 0:
        warnings.append(
            f"DOCX contains {image_count} embedded image(s). Remove images/graphics for ATS submissions."
        )

    diagnostics = {
        "file_type": "docx",
        "filename": filename,
        "page_count": max(1, round(len(full_text.split()) / 420)),
        "has_tables": bool(doc.tables),
        "table_count": len(doc.tables),
        "has_images": image_count > 0,
        "image_count": image_count,
        "suspected_multi_column": False,
        "is_scanned_image_pdf": False,
        "warnings": warnings,
    }
    return full_text, diagnostics


def parse_uploaded_resume(
    data: bytes,
    filename: str,
) -> tuple[str, dict[str, Any], dict[str, Any]]:
    """Parse PDF, DOCX, TXT, or Markdown upload -> (raw_text, structured, layout_diagnostics)."""
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else "txt"
    if ext == "pdf":
        raw_text, diagnostics = parse_pdf_bytes(data, filename)
    elif ext in ("docx", "doc"):
        raw_text, diagnostics = parse_docx_bytes(data, filename)
    else:
        raw_text = data.decode("utf-8", errors="ignore").strip()
        diagnostics = {
            "file_type": ext,
            "filename": filename,
            "page_count": max(1, round(len(raw_text.split()) / 420)),
            "has_tables": False,
            "table_count": 0,
            "has_images": False,
            "image_count": 0,
            "suspected_multi_column": False,
            "is_scanned_image_pdf": False,
            "warnings": [],
        }

    structured = parse_structured_resume(raw_text)
    return raw_text, structured, diagnostics
