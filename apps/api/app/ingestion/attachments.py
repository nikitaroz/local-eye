import asyncio
import os
import re
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse
from uuid import UUID

import httpx
import structlog
from docx import Document as DocxDocument
from pypdf import PdfReader
from sqlalchemy import case, delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.ingestion.hashing import content_hash
from app.models import Document, DocumentChunk, LegalItem
from app.services.upserts import upsert_document_chunk

logger = structlog.get_logger(__name__)

EXTRACTABLE_STATUSES = {"not_extracted", "failed"}
EXTRACTABLE_KINDS = {
    "proposed_ordinance",
    "recommendation_for_action",
    "staff_report",
    "supporting_attachment",
}


@dataclass(frozen=True)
class AttachmentExtractionResult:
    candidates_seen: int
    downloaded: int
    extracted: int
    skipped: int
    failed: int
    chunks_upserted: int


@dataclass(frozen=True)
class ExtractedAttachment:
    text: str
    method: str
    file_extension: str
    byte_count: int


def extension_from_url(url: str) -> str:
    path = urlparse(url).path.lower()
    suffix = Path(path).suffix
    return suffix if suffix else ""


def normalize_extracted_text(value: str) -> str:
    value = value.replace("\x00", " ")
    lines = [line.strip() for line in value.splitlines()]
    cleaned_lines: list[str] = []
    for line in lines:
        line = re.sub(r"^\d{1,3}\s+", "", line)
        line = re.sub(r"\bDraft \d{1,2}/\d{1,2}/\d{4}\s+Page \d+ of \d+\b", " ", line)
        line = re.sub(r"\bCOA Law Department\b", " ", line)
        line = re.sub(r"\bCity of Austin Council Meeting Backup:\s*[^\n]+?File ID:\s*\d{2}-\d+", " ", line)
        line = re.sub(r"[ \t]+", " ", line).strip()
        if line:
            cleaned_lines.append(line)
    normalized = "\n".join(cleaned_lines)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized)
    return normalized.strip()


def chunk_text(text: str, *, max_words: int = 320) -> list[str]:
    paragraphs = [paragraph.strip() for paragraph in re.split(r"\n\s*\n", text) if paragraph.strip()]
    if not paragraphs:
        paragraphs = [text]

    chunks: list[str] = []
    current: list[str] = []
    current_words = 0
    for paragraph in paragraphs:
        words = paragraph.split()
        if current and current_words + len(words) > max_words:
            chunks.append("\n\n".join(current))
            current = []
            current_words = 0
        if len(words) > max_words:
            for start in range(0, len(words), max_words):
                chunks.append(" ".join(words[start : start + max_words]))
            continue
        current.append(paragraph)
        current_words += len(words)
    if current:
        chunks.append("\n\n".join(current))
    return chunks


def extract_pdf_with_pdftotext(path: Path) -> str:
    completed = subprocess.run(
        ["pdftotext", "-layout", str(path), "-"],
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    return completed.stdout


def extract_pdf_with_pypdf(path: Path) -> str:
    reader = PdfReader(str(path))
    pages = [page.extract_text() or "" for page in reader.pages[:80]]
    return "\n\n".join(pages)


def extract_docx(path: Path) -> str:
    document = DocxDocument(str(path))
    return "\n\n".join(paragraph.text for paragraph in document.paragraphs if paragraph.text.strip())


def extract_with_textutil(path: Path) -> str:
    with tempfile.TemporaryDirectory() as directory:
        output = Path(directory) / "converted.txt"
        subprocess.run(
            ["textutil", "-convert", "txt", "-output", str(output), str(path)],
            check=True,
            capture_output=True,
            text=True,
            timeout=30,
        )
        return output.read_text(encoding="utf-8", errors="replace")


def extract_file(path: Path, source_url: str, byte_count: int) -> ExtractedAttachment:
    extension = extension_from_url(source_url)
    if extension == ".pdf":
        try:
            text = extract_pdf_with_pdftotext(path)
            method = "pdftotext"
        except Exception:
            text = extract_pdf_with_pypdf(path)
            method = "pypdf"
    elif extension == ".docx":
        text = extract_docx(path)
        method = "python-docx"
    elif extension == ".doc":
        text = extract_with_textutil(path)
        method = "textutil"
    else:
        raise ValueError(f"unsupported attachment extension: {extension or 'unknown'}")

    normalized = normalize_extracted_text(text)
    if len(normalized.split()) < 20:
        raise ValueError("extracted text was too short to index")
    return ExtractedAttachment(
        text=normalized,
        method=method,
        file_extension=extension,
        byte_count=byte_count,
    )


async def download_attachment(client: httpx.AsyncClient, source_url: str, max_bytes: int) -> bytes:
    async with client.stream("GET", source_url, follow_redirects=True) as response:
        response.raise_for_status()
        content_length = response.headers.get("content-length")
        if content_length and int(content_length) > max_bytes:
            raise ValueError(f"attachment too large: {content_length} bytes")
        chunks: list[bytes] = []
        total = 0
        async for chunk in response.aiter_bytes():
            total += len(chunk)
            if total > max_bytes:
                raise ValueError(f"attachment exceeded {max_bytes} bytes")
            chunks.append(chunk)
        return b"".join(chunks)


async def mark_document_failed(session: AsyncSession, document_id: UUID, error: str) -> None:
    await session.execute(
        update(Document)
        .where(Document.id == document_id)
        .values(extraction_status="failed", extraction_error=error[:500])
    )


async def store_extraction(
    session: AsyncSession,
    document: Document,
    legal_item: LegalItem | None,
    extracted: ExtractedAttachment,
) -> int:
    chunks = chunk_text(extracted.text)
    extracted_hash = content_hash(
        {
            "document_id": str(document.id),
            "source_url": document.source_url,
            "text": extracted.text,
            "method": extracted.method,
        }
    )
    await session.execute(
        update(Document)
        .where(Document.id == document.id)
        .values(
            full_text=extracted.text,
            extraction_status="extracted",
            extraction_error=None,
            content_hash=extracted_hash,
        )
    )
    await session.execute(delete(DocumentChunk).where(DocumentChunk.document_id == document.id))

    for index, text in enumerate(chunks):
        metadata = {
            "jurisdiction": "City of Austin",
            "legal_status": document.legal_status,
            "document_kind": document.document_kind,
            "source_url": document.source_url,
            "published_at": document.published_at.isoformat() if document.published_at else None,
            "effective_at": document.effective_at.isoformat() if document.effective_at else None,
            "extraction_method": extracted.method,
            "file_extension": extracted.file_extension,
            "byte_count": extracted.byte_count,
            "legal_item_id": str(document.legal_item_id) if document.legal_item_id else None,
            "legal_item_identifier": legal_item.identifier if legal_item else None,
        }
        chunk_payload = {
            "document_id": str(document.id),
            "chunk_index": index,
            "section_identifier": legal_item.identifier if legal_item else None,
            "text": text,
            "metadata": metadata,
        }
        await upsert_document_chunk(
            session,
            document_id=document.id,
            chunk_index=index,
            heading_path=[document.title],
            section_identifier=legal_item.identifier if legal_item else None,
            text=text,
            token_count=len(text.split()),
            metadata=metadata,
            content_hash=content_hash(chunk_payload),
        )
    return len(chunks)


async def select_attachment_candidates(
    session: AsyncSession, *, limit: int, retry_failed: bool, reprocess_extracted: bool
) -> list[tuple[Document, LegalItem | None]]:
    statuses = {"not_extracted"}
    if retry_failed:
        statuses.add("failed")
    if reprocess_extracted:
        statuses.add("extracted")
    stmt = (
        select(Document, LegalItem)
        .outerjoin(LegalItem, LegalItem.id == Document.legal_item_id)
        .where(Document.document_kind.in_(EXTRACTABLE_KINDS))
        .where(Document.extraction_status.in_(statuses))
        .order_by(
            case((Document.document_kind == "proposed_ordinance", 0), else_=1),
            Document.published_at.desc().nullslast(),
            Document.title.asc(),
        )
        .limit(limit)
    )
    return list((await session.execute(stmt)).all())


async def backfill_attachment_text(
    session: AsyncSession,
    *,
    limit: int = 25,
    max_bytes: int = 15_000_000,
    retry_failed: bool = False,
    reprocess_extracted: bool = False,
    commit: bool = True,
) -> AttachmentExtractionResult:
    candidates = await select_attachment_candidates(
        session,
        limit=limit,
        retry_failed=retry_failed,
        reprocess_extracted=reprocess_extracted,
    )
    counts = {"downloaded": 0, "extracted": 0, "skipped": 0, "failed": 0, "chunks": 0}

    async with httpx.AsyncClient(timeout=httpx.Timeout(45.0)) as client:
        for document, legal_item in candidates:
            extension = extension_from_url(document.source_url)
            if extension not in {".pdf", ".doc", ".docx"}:
                counts["skipped"] += 1
                await mark_document_failed(session, document.id, f"unsupported extension: {extension}")
                continue
            try:
                payload = await download_attachment(client, document.source_url, max_bytes=max_bytes)
                counts["downloaded"] += 1
                with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as temporary:
                    temporary.write(payload)
                    temporary_path = Path(temporary.name)
                try:
                    extracted = await asyncio.to_thread(
                        extract_file, temporary_path, document.source_url, len(payload)
                    )
                finally:
                    try:
                        os.unlink(temporary_path)
                    except FileNotFoundError:
                        pass
                chunk_count = await store_extraction(session, document, legal_item, extracted)
                counts["extracted"] += 1
                counts["chunks"] += chunk_count
                logger.info(
                    "attachment_extracted",
                    document_id=str(document.id),
                    title=document.title,
                    method=extracted.method,
                    chunks=chunk_count,
                )
            except Exception as exc:
                counts["failed"] += 1
                await mark_document_failed(session, document.id, str(exc) or exc.__class__.__name__)
                logger.warning(
                    "attachment_extraction_failed",
                    document_id=str(document.id),
                    title=document.title,
                    error=str(exc) or exc.__class__.__name__,
                )

            await session.flush()

    if commit:
        await session.commit()
    return AttachmentExtractionResult(
        candidates_seen=len(candidates),
        downloaded=counts["downloaded"],
        extracted=counts["extracted"],
        skipped=counts["skipped"],
        failed=counts["failed"],
        chunks_upserted=counts["chunks"],
    )
