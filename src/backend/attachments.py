"""Lire le texte des documents déposés dans sa bibliothèque : PDF et Word."""

import html
import re
import zipfile
from pathlib import Path

MAX_TEXT_CHARS = 120_000          # au-delà, le texte est coupé (un petit modèle sature)
MAX_DOCX_XML_BYTES = 8 * 1024 * 1024


def pdf_text(path: Path) -> str:
    try:
        from pypdf import PdfReader
    except ImportError:
        return "[Lecture PDF indisponible : bibliothèque pypdf absente]"
    reader = PdfReader(str(path))
    pages = []
    used = 0
    for i, page in enumerate(reader.pages, 1):
        try:
            text = page.extract_text() or ""
            remaining = MAX_TEXT_CHARS - used
            pages.append(f"--- Page {i} ---\n{text[:remaining]}")
            used += len(text)
            if used >= MAX_TEXT_CHARS:
                pages.append("[… lecture PDF arrêtée à la limite de texte]")
                break
        except Exception:
            pages.append(f"--- Page {i} --- (illisible)")
    return "\n".join(pages)


def docx_text(path: Path) -> str:
    with zipfile.ZipFile(path) as z:
        info = z.getinfo("word/document.xml")
        if info.file_size > MAX_DOCX_XML_BYTES:
            raise ValueError("Document Word trop volumineux après décompression (8 Mio maximum).")
        with z.open(info) as stream:
            raw = stream.read(MAX_DOCX_XML_BYTES + 1)
        if len(raw) > MAX_DOCX_XML_BYTES:
            raise ValueError("Document Word trop volumineux après décompression.")
        xml = raw.decode("utf-8", errors="replace")
    xml = re.sub(r"</w:p>", "\n", xml)
    xml = re.sub(r"<w:tab/>", "\t", xml)
    xml = re.sub(r"<[^>]+>", "", xml)
    return html.unescape(xml)
