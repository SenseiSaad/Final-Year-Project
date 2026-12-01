"""Workspace use-cases: uploads, document search and grounded chat."""

import hashlib
import os

from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone

from . import providers
from .audit import append_audit
from . import usage
from .models import AIMessage, DocumentChunk, DocumentVersion, WorkspaceDocument
from .policies import AccessScope, accessible_documents
from .shares import shared_document_ids
from .retrieval import (
    embed_document_chunks,
    index_signature,
    signature_note,
    ALLOWED_EXTENSIONS,
    MAX_TEXT_CHARACTERS,
    MIME_BY_EXTENSION,
    UNSUPPORTED_MESSAGE,
    extract_text,
    permitted_chunks,
    rank_chunks,
    snippet,
    split_chunks,
)



def _configured_upload_bytes():
    """The same per-file limit the landing page quotes (config.toml, uploads.max_file_mb)."""
    try:
        from core.config import load_config

        return int(float(load_config()["uploads"]["max_file_mb"]) * 1024 * 1024)
    except Exception:
        return 50 * 1024 * 1024


def _env_int(name, default):
    try:
        return max(1, int(os.environ.get(name, default)))
    except (TypeError, ValueError):
        return default


def max_upload_bytes():
    return _env_int("DOCUTRUST_MAX_UPLOAD_BYTES", _configured_upload_bytes())


def _size_message(limit):
    return f"The file is larger than the {limit / (1024 * 1024):.1f} MB limit.".replace(".0 MB", " MB")


def store_document(*, actor, uploaded_file, title, department, access_mode, grants):
    """Validate and extract first; persist the file, chunks and audit event together."""
    filename = os.path.basename(uploaded_file.name or "upload")[:255]
    ext = os.path.splitext(filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(UNSUPPORTED_MESSAGE)
    limit = max_upload_bytes()
    if uploaded_file.size > limit:
        raise ValueError(_size_message(limit))
    content = uploaded_file.read(limit + 1)
    if len(content) > limit:
        raise ValueError(_size_message(limit))
    try:
        usage.check_upload(actor.persona.workspace, len(content), owner=actor.persona)
    except usage.LimitReached as exc:
        raise ValueError(str(exc)) from None
    pages = extract_text(filename, content)
    if sum(len(text or "") for _page, text in pages) > MAX_TEXT_CHARACTERS:
        raise ValueError("This file holds more text than one document may (about 3 million characters). Split it into smaller files.")
    chunks = split_chunks(pages)
    if not chunks:
        raise ValueError("No readable text was found in this file.")
    from .abuse import INJECTION

    # Text that tries to steer the assistant is kept (it may be quoted on purpose) but the Owner is told it is there
    planted = any(INJECTION.search(text or "") for _page, text in pages)

    document = WorkspaceDocument(
            workspace_id=actor.workspace_id,
        title=(title or "").strip()[:200] or os.path.splitext(filename)[0][:200] or "Untitled",
        original_filename=filename,
        mime_type=MIME_BY_EXTENSION[ext],
        size_bytes=len(content),
        sha256=hashlib.sha256(content).hexdigest(),
        index_signature=index_signature(),
        indexed_at=timezone.now(),
        owner=actor.persona,
        owner_label=actor.label,
        department=department,
        access_mode=access_mode,
    )
    stored_name = None
    try:
        with transaction.atomic():
            document.file.save(filename, ContentFile(content), save=False)
            stored_name = document.file.name
            document.save()
            DocumentChunk.objects.bulk_create(
                DocumentChunk(document=document, index=i, text=text, page_number=page)
                for i, text, page in chunks
            )
            document.role_grants.set(grants["roles"])
            document.department_grants.set(grants["departments"])
            document.persona_grants.set(grants["personas"])
            append_audit(actor, "document.upload", "document", document.pk, {
                "title": document.title,
                "filename": filename,
                "size_bytes": document.size_bytes,
                "sha256": document.sha256,
                "chunks": len(chunks),
                "department": department.name if department else "Company-wide",
                "access_mode": access_mode,
            })
            if planted:
                append_audit(actor, "abuse.injection_in_document", "document", document.pk, {"title": document.title})
    except Exception:
        if stored_name:
            document.file.storage.delete(stored_name)
        raise
    if not embed_document_chunks(document):
        document.index_signature = index_signature(embedded=False)
        document.save(update_fields=["index_signature"])
    return document


def reindex_document(actor, document):
    """Read the stored file again and rebuild its passages with the current settings."""
    try:
        with document.file.open("rb") as handle:
            content = handle.read()
    except (FileNotFoundError, ValueError, OSError):
        raise ValueError("The stored file could not be found.") from None
    chunks = split_chunks(extract_text(document.original_filename, content))
    if not chunks:
        raise ValueError("No readable text was found in this file.")
    before = document.chunks.count()
    note = signature_note(document.index_signature)
    with transaction.atomic():
        document.chunks.all().delete()
        DocumentChunk.objects.bulk_create(
            DocumentChunk(document=document, index=i, text=text, page_number=page) for i, text, page in chunks
        )
        document.index_signature = index_signature()
        document.indexed_at = timezone.now()
        document.save(update_fields=["index_signature", "indexed_at", "updated_at"])
    if not embed_document_chunks(document):
        document.index_signature = index_signature(embedded=False)
        document.save(update_fields=["index_signature"])
    with transaction.atomic():
        append_audit(actor, "document.reindex", "document", document.pk, {
            "title": document.title, "chunks_before": before, "chunks_after": len(chunks), "reason": note or "Requested by hand.",
        })
    return len(chunks)


def new_version(actor, document, uploaded_file, note=""):
    """Replace a document's file with a newer one. The old file is kept as an earlier version and the passages are rebuilt."""
    filename = os.path.basename(uploaded_file.name or "upload")[:255]
    ext = os.path.splitext(filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(UNSUPPORTED_MESSAGE)
    limit = max_upload_bytes()
    content = uploaded_file.read(limit + 1)
    if len(content) > limit:
        raise ValueError(_size_message(limit))
    try:
        usage.check_upload(actor.persona.workspace, len(content), replacing=False, new_document=False)
    except usage.LimitReached as exc:
        raise ValueError(str(exc)) from None
    chunks = split_chunks(extract_text(filename, content))
    if not chunks:
        raise ValueError("No readable text was found in this file.")
    old_number = document.version_number
    with transaction.atomic():
        DocumentVersion.objects.create(
            document=document, number=old_number, file=document.file.name, original_filename=document.original_filename,
            mime_type=document.mime_type, size_bytes=document.size_bytes, sha256=document.sha256,
            created_by_label=document.owner_label, note=note[:200], uploaded_at=document.updated_at,
        )
        document.chunks.all().delete()
        document.file = None
        document.file.save(filename, ContentFile(content), save=False)
        document.original_filename, document.mime_type = filename, MIME_BY_EXTENSION[ext]
        document.size_bytes, document.sha256 = len(content), hashlib.sha256(content).hexdigest()
        document.version_number = old_number + 1
        document.index_signature, document.indexed_at = index_signature(), timezone.now()
        document.save()
        DocumentChunk.objects.bulk_create(DocumentChunk(document=document, index=i, text=text, page_number=page) for i, text, page in chunks)
        append_audit(actor, "document.version", "document", document.pk, {"title": document.title, "from": old_number, "to": old_number + 1, "filename": filename, "chunks": len(chunks)})
    if not embed_document_chunks(document):
        document.index_signature = index_signature(embedded=False)
        document.save(update_fields=["index_signature"])
    return document


def delete_document(actor, document):
    details = {"title": document.title, "filename": document.original_filename}
    storage, name = document.file.storage, document.file.name
    old_names = [v.file.name for v in document.versions.all() if v.file]
    with transaction.atomic():
        pk = document.pk
        document.delete()
        append_audit(actor, "document.delete", "document", pk, details)
    for stored in [name, *old_names]:
        if stored:
            storage.delete(stored)


def search_documents(actor, query, limit=10):
    """Content search across documents the actor may open."""
    docs = {d.pk: d for d in accessible_documents(actor)}
    ranked = rank_chunks(permitted_chunks(list(docs)), query, limit=limit * 3)
    results, seen = [], set()
    for score, chunk in ranked:
        if chunk.document_id in seen:
            continue
        seen.add(chunk.document_id)
        results.append({
            "document_id": chunk.document_id,
            "title": chunk.document.title,
            "page": chunk.page_number,
            "snippet": snippet(chunk.text),
            "score": round(score, 3),
        })
        if len(results) >= limit:
            break
    append_audit(actor, "document.search", "search", "", {
        "query": query[:500],
        "results": [r["title"] for r in results],
    })
    return results


def is_refusal(text):
    return text.lower().lstrip().startswith("i could not find that answer")


def citation(index, chunk):
    return {
        "source": index,
        "document_id": chunk.document_id,
        "title": chunk.document.title,
        "page": chunk.page_number,
        "snippet": snippet(chunk.text),
    }


def prepare_ask(actor, question, provider, model):
    """Find the permitted passages for a question. Nothing is written yet."""
    docs = list(accessible_documents(actor))
    shared = shared_document_ids(actor.persona)
    # One passage keeps the 135M local model inside the demo's reply budget.
    limit = 1 if provider == "local" else 5
    ranked = rank_chunks(permitted_chunks([d.pk for d in docs] + shared), question, limit=limit)
    sources = [chunk for _score, chunk in ranked]
    audit = {
        "question": question,
        "provider": provider,
        "model": model,
        "sources": [{"document_id": c.document_id, "title": c.document.title} for c in sources],
    }
    if sources and providers._config(provider)["kind"] == "cloud":
        # The passages are about to leave the server: record that, separately from the question itself
        append_audit(actor, "ai.cloud_send", "chat", "", {
            "task": "doc_qa", "provider": provider, "model": model,
            "characters": sum(len(c.text) for c in sources) + len(question), "documents": len({c.document_id for c in sources}),
        })
    return sources, audit


def audit_failure(actor, thread, audit, outcome):
    append_audit(actor, "chat.question", "chat", thread.pk, {**audit, "outcome": outcome})


def finish_ask(actor, thread, question, provider, model, sources, text, audit, first_token_ms=None):
    """Turn the model's text (or the lack of sources) into a stored answer or refusal."""
    answer, citations, status = providers.REFUSAL_MESSAGE, [], AIMessage.Status.REFUSED
    if sources and text is not None and not is_refusal(text):
        answer, status = text, AIMessage.Status.ANSWERED
        citations = [citation(i, chunk) for i, chunk in enumerate(sources, start=1)]
    with transaction.atomic():
        first = not thread.messages.exists()
        user_message = AIMessage.objects.create(thread=thread, kind=AIMessage.Kind.USER, content=question)
        reply = AIMessage.objects.create(
            thread=thread, kind=AIMessage.Kind.ASSISTANT, content=answer, status=status,
            citations=citations, provider=provider, model=model, first_token_ms=first_token_ms,
        )
        thread.provider, thread.model = provider, model
        if first:
            thread.title = " ".join(question.split())[:80]
        thread.save()
        append_audit(actor, "chat.question", "chat", thread.pk, {
            **audit, "outcome": status.value, "cited": [c["title"] for c in citations],
        })
    return user_message, reply


def ask(actor, thread, question, provider, model):
    """Retrieve from permitted documents, answer with the chosen provider, persist and audit."""
    sources, audit = prepare_ask(actor, question, provider, model)
    text = None
    if sources:
        try:
            text = providers.generate_answer(provider, model, question, sources)
        except providers.ProviderUnavailable:
            audit_failure(actor, thread, audit, "provider_unavailable")
            raise
        except providers.ProviderFailure:
            audit_failure(actor, thread, audit, "provider_error")
            raise
    return finish_ask(actor, thread, question, provider, model, sources, text, audit)
