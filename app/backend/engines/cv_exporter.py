"""ATS-Safe PDF (ReportLab) and DOCX (python-docx) Resume Exporters."""

from __future__ import annotations

import io
import re
from xml.sax.saxutils import escape

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4, LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer


def _md_inline_to_rl(text: str) -> str:
    """Convert inline markdown (**bold**, *italic*) safely to ReportLab XML markup."""
    safe = escape(text)
    safe = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", safe)
    safe = re.sub(r"\*(.+?)\*", r"<i>\1</i>", safe)
    safe = re.sub(r"`(.+?)`", r"<font name='Courier'>\1</font>", safe)
    return safe


def _strip_md(text: str) -> str:
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"\*(.+?)\*", r"\1", text)
    text = re.sub(r"`(.+?)`", r"\1", text)
    return text.strip()


def _parse_blocks(markdown_text: str) -> list[tuple[str, str]]:
    """Classify markdown/plain resume lines into clean semantic blocks."""
    blocks: list[tuple[str, str]] = []
    lines = [ln.rstrip() for ln in markdown_text.replace("\r\n", "\n").split("\n")]
    saw_title = False

    for idx, raw in enumerate(lines):
        s = raw.strip()
        if not s:
            continue
        if s.startswith("# "):
            blocks.append(("h1", s[2:].strip()))
            saw_title = True
        elif s.startswith("## "):
            blocks.append(("h2", s[3:].strip()))
        elif s.startswith("### "):
            blocks.append(("h3", s[4:].strip()))
        elif re.match(r"^[-*•▪▸]\s+", s):
            blocks.append(("bullet", re.sub(r"^[-*•▪▸]\s+", "", s).strip()))
        elif re.match(r"^---+$", s):
            continue
        elif not saw_title and idx == 0 and len(s) < 65:
            blocks.append(("h1", s))
            saw_title = True
        elif saw_title and idx <= 2 and ("@" in s or "|" in s or "linkedin" in s.lower()):
            blocks.append(("contact", s))
        elif s.isupper() and 3 <= len(s) <= 40:
            blocks.append(("h2", s.title()))
        else:
            blocks.append(("p", s))
    return blocks


def export_resume_pdf(
    markdown_text: str,
    template: str = "modern_indigo",
    page_size: str = "A4",
) -> bytes:
    """Generate a single-column, 100% selectable, ATS-compliant PDF."""
    buf = io.BytesIO()
    psize = LETTER if page_size.upper() == "LETTER" else A4

    doc = SimpleDocTemplate(
        buf,
        pagesize=psize,
        leftMargin=42,
        rightMargin=42,
        topMargin=36,
        bottomMargin=36,
        title="ATS Optimized Resume",
    )

    accent = (
        colors.HexColor("#3730A3")
        if template == "modern_indigo"
        else colors.HexColor("#0F172A")
    )
    sub_color = colors.HexColor("#475569")
    body_color = colors.HexColor("#1E293B")
    rule_color = (
        colors.HexColor("#C7D2FE")
        if template == "modern_indigo"
        else colors.HexColor("#CBD5E1")
    )

    base = getSampleStyleSheet()
    styles = {
        "h1": ParagraphStyle(
            "CVName",
            parent=base["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=19,
            leading=23,
            textColor=accent,
            spaceAfter=3,
            alignment=TA_LEFT,
        ),
        "contact": ParagraphStyle(
            "CVContact",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.2,
            leading=13,
            textColor=sub_color,
            spaceAfter=8,
        ),
        "h2": ParagraphStyle(
            "CVSection",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=11,
            leading=14,
            textColor=accent,
            spaceBefore=10,
            spaceAfter=3,
        ),
        "h3": ParagraphStyle(
            "CVRole",
            parent=base["Heading3"],
            fontName="Helvetica-Bold",
            fontSize=10,
            leading=13.5,
            textColor=body_color,
            spaceBefore=6,
            spaceAfter=2,
        ),
        "p": ParagraphStyle(
            "CVBody",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.6,
            leading=13.6,
            textColor=body_color,
            spaceAfter=3.5,
        ),
        "bullet": ParagraphStyle(
            "CVBullet",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=13.4,
            textColor=body_color,
            leftIndent=14,
            firstLineIndent=-8,
            spaceAfter=2.5,
        ),
    }

    story: list = []
    for kind, text in _parse_blocks(markdown_text):
        if kind == "h1":
            story.append(Paragraph(_md_inline_to_rl(text), styles["h1"]))
        elif kind == "contact":
            story.append(Paragraph(_md_inline_to_rl(text), styles["contact"]))
            story.append(HRFlowable(width="100%", thickness=1.0, color=rule_color, spaceAfter=6))
        elif kind == "h2":
            story.append(Paragraph(_md_inline_to_rl(text.upper()), styles["h2"]))
            story.append(HRFlowable(width="100%", thickness=0.7, color=rule_color, spaceAfter=4))
        elif kind == "h3":
            story.append(Paragraph(_md_inline_to_rl(text), styles["h3"]))
        elif kind == "bullet":
            story.append(Paragraph(f"•&nbsp; {_md_inline_to_rl(text)}", styles["bullet"]))
        else:
            story.append(Paragraph(_md_inline_to_rl(text), styles["p"]))

    if not story:
        story.append(Paragraph(escape(markdown_text or "Resume"), styles["p"]))
    story.append(Spacer(1, 4))
    doc.build(story)
    return buf.getvalue()


def _add_formatted_runs(paragraph, text: str, font_size: float, color_rgb: RGBColor) -> None:
    parts = re.split(r"(\*\*.*?\*\*)", text)
    for part in parts:
        if not part:
            continue
        is_bold = part.startswith("**") and part.endswith("**") and len(part) > 4
        clean = part[2:-2] if is_bold else part
        run = paragraph.add_run(_strip_md(clean))
        run.bold = is_bold
        run.font.name = "Calibri"
        run.font.size = Pt(font_size)
        run.font.color.rgb = color_rgb


def export_resume_docx(
    markdown_text: str,
    template: str = "modern_indigo",
) -> bytes:
    """Generate a clean, native-style, zero-table ATS-compliant DOCX file."""
    doc = Document()
    for section in doc.sections:
        section.top_margin = Inches(0.6)
        section.bottom_margin = Inches(0.6)
        section.left_margin = Inches(0.65)
        section.right_margin = Inches(0.65)

    accent = RGBColor(55, 48, 163) if template == "modern_indigo" else RGBColor(15, 23, 42)
    body_rgb = RGBColor(30, 41, 59)
    muted_rgb = RGBColor(71, 85, 105)

    for kind, text in _parse_blocks(markdown_text):
        if kind == "h1":
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_after = Pt(2)
            r = p.add_run(_strip_md(text))
            r.bold = True
            r.font.name = "Calibri"
            r.font.size = Pt(18)
            r.font.color.rgb = accent
        elif kind == "contact":
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(8)
            r = p.add_run(_strip_md(text))
            r.font.name = "Calibri"
            r.font.size = Pt(9.5)
            r.font.color.rgb = muted_rgb
        elif kind == "h2":
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(10)
            p.paragraph_format.space_after = Pt(3)
            r = p.add_run(_strip_md(text).upper())
            r.bold = True
            r.font.name = "Calibri"
            r.font.size = Pt(11)
            r.font.color.rgb = accent
        elif kind == "h3":
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(6)
            p.paragraph_format.space_after = Pt(2)
            r = p.add_run(_strip_md(text))
            r.bold = True
            r.font.name = "Calibri"
            r.font.size = Pt(10.5)
            r.font.color.rgb = body_rgb
        elif kind == "bullet":
            p = doc.add_paragraph(style="List Bullet")
            p.paragraph_format.space_after = Pt(2)
            _add_formatted_runs(p, text, 10.0, body_rgb)
        else:
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(3)
            _add_formatted_runs(p, text, 10.0, body_rgb)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
