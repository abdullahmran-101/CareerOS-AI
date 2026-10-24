"""
Document parsing: file -> raw text -> section-tagged chunks.

This is deliberately dependency-light and deterministic where possible (see
README design philosophy: "evidence first... generation last" — the same
principle applies to plumbing, not just AI reasoning. Don't reach for an LLM
to do what a PDF/DOCX parser can do directly).

OCR for scanned/image-only PDFs is NOT implemented here yet — pypdf's
extract_text() returns an empty/near-empty string for those. That case is
detected and the document is routed to `needs_review` rather than silently
producing an empty profile (see README: Failure Handling).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from docx import Document as DocxDocument
from pypdf import PdfReader

MIN_EXTRACTABLE_CHARS = 40  # below this, assume the PDF is scanned/image-only

SECTION_HEADERS = {
    "experience": ["experience", "work experience", "employment history"],
    "education": ["education", "academic background"],
    "projects": ["projects", "personal projects", "selected projects"],
    "skills": ["skills", "technical skills", "technologies"],
    "summary": ["summary", "profile", "about"],
}


@dataclass
class ParsedChunk:
    section: str
    content: str
    order: int


class UnextractableDocumentError(Exception):
    """Raised when no usable text could be extracted (e.g. scanned PDF with
    no OCR configured yet). Caller should mark the Document as needs_review.
    """


def extract_text(file_path: str, content_type: str) -> str:
    if file_path.lower().endswith(".pdf"):
        return _extract_pdf_text(file_path)
    if file_path.lower().endswith(".docx"):
        return _extract_docx_text(file_path)
    if file_path.lower().endswith(".txt"):
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()
    raise UnextractableDocumentError(f"Unsupported file type for: {file_path}")


def _extract_pdf_text(file_path: str) -> str:
    reader = PdfReader(file_path)
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    if len(text.strip()) < MIN_EXTRACTABLE_CHARS:
        raise UnextractableDocumentError(
            "PDF appears to be scanned/image-only. OCR is not yet configured "
            "(README: Document & Computer Vision Pipeline — OCR is `Planned`)."
        )
    return text


def _extract_docx_text(file_path: str) -> str:
    doc = DocxDocument(file_path)
    return "\n".join(p.text for p in doc.paragraphs if p.text.strip())


def split_into_sections(raw_text: str) -> list[ParsedChunk]:
    """Naive but effective heuristic section splitter: scans lines for
    section-header-like text (short line, matches a known header alias) and
    buckets everything after it under that section until the next header.

    This is the deterministic stand-in for the "Layout Analysis" box in the
    README's Document & Computer Vision Pipeline diagram. A real layout
    model (or the LLM extraction step below) can replace/augment this later
    without changing the chunk storage format.
    """

    lines = [ln.strip() for ln in raw_text.splitlines()]
    chunks: list[ParsedChunk] = []
    current_section = "summary"
    buffer: list[str] = []
    order = 0

    def flush():
        nonlocal buffer, order
        content = "\n".join(buffer).strip()
        if content:
            chunks.append(ParsedChunk(section=current_section, content=content, order=order))
            order += 1
        buffer = []

    for line in lines:
        matched_section = _match_section_header(line)
        if matched_section:
            flush()
            current_section = matched_section
            continue
        if line:
            buffer.append(line)
    flush()

    return chunks


def chunk_github_repo(
    readme_text: str, dependency_names: list[str], languages: dict, signals: dict | None = None
) -> list[ParsedChunk]:
    """Repo-specific chunker (README content doesn't have CV-style section
    headers, so split_into_sections() above isn't the right tool here).
    Produces one 'readme' chunk plus one 'dependencies' chunk — coarse, but
    matches the granularity the Evidence Engine actually queries at
    (skill-name / claim-text level, not paragraph level).
    """
    chunks = []
    order = 0
    if readme_text.strip():
        chunks.append(ParsedChunk(section="readme", content=readme_text.strip(), order=order))
        order += 1
    if dependency_names:
        dep_content = "Dependencies: " + ", ".join(dependency_names)
        chunks.append(ParsedChunk(section="dependencies", content=dep_content, order=order))
        order += 1
    if languages:
        lang_content = "Languages used: " + ", ".join(languages.keys())
        chunks.append(ParsedChunk(section="languages", content=lang_content, order=order))
        order += 1
    if signals:
        # Observable repo facts as text, so Hybrid RAG can retrieve them as
        # evidence (e.g. a Dockerfile in the repo supports a "Docker" claim).
        facts = []
        if signals.get("has_dockerfile"):
            facts.append("Dockerfile present (Docker containerization)")
        if signals.get("has_k8s_manifests"):
            facts.append("Kubernetes manifests present (kubernetes deployment configuration)")
        if signals.get("has_ci"):
            facts.append("CI workflows present (GitHub Actions)")
        if signals.get("has_tests"):
            facts.append("Automated tests directory present")
        if facts:
            chunks.append(ParsedChunk(section="engineering_signals", content="Engineering signals: " + "; ".join(facts), order=order))
    return chunks


def _match_section_header(line: str) -> str | None:
    if not line or len(line) > 40:
        return None
    normalized = re.sub(r"[^a-z ]", "", line.lower()).strip()
    for section, aliases in SECTION_HEADERS.items():
        if normalized in aliases:
            return section
    return None
