import uuid
from concurrent.futures import ThreadPoolExecutor

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from supabase import create_client

from app.auth import get_current_user
from app.config import settings
from app.ingestion import process_document
from app.parsing import SUPPORTED_EXTENSIONS

router = APIRouter()

_supabase = create_client(settings.supabase_url, settings.supabase_service_key)
_executor = ThreadPoolExecutor(max_workers=4)

# Ensure the "documents" storage bucket exists
try:
    _supabase.storage.get_bucket("documents")
except Exception:
    _supabase.storage.create_bucket("documents", options={"public": False})

ALLOWED_EXTENSIONS = SUPPORTED_EXTENSIONS

MIME_MAP = {
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".html": "text/html",
    ".htm": "text/html",
}
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB


@router.post("/documents/upload", status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    user_id: str = Depends(get_current_user),
):
    # Validate extension
    filename = file.filename or "untitled.txt"
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Supported formats: .txt, .md, .pdf, .docx, .html")

    # Read file content
    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="File exceeds 50MB limit")

    # Determine MIME type from extension
    mime_type = MIME_MAP.get(ext, "application/octet-stream")

    # Check for existing document with same filename (re-upload path)
    existing = (
        _supabase.table("documents")
        .select("id, storage_path")
        .eq("user_id", user_id)
        .eq("filename", filename)
        .execute()
    )

    if existing.data:
        # Re-upload: overwrite storage and update existing record
        storage_path = existing.data[0]["storage_path"]
        doc_id = existing.data[0]["id"]
        _supabase.storage.from_("documents").update(storage_path, content, {"content-type": mime_type})
        result = (
            _supabase.table("documents")
            .update({
                "status": "queued",
                "file_size": len(content),
                "error_message": None,
                "updated_at": "now()",
            })
            .eq("id", doc_id)
            .execute()
        )
        doc = result.data[0]
        _executor.submit(process_document, doc_id, user_id)
        return doc
    else:
        # First upload: generate UUID, upload, insert
        file_id = str(uuid.uuid4())
        storage_path = f"{user_id}/{file_id}{ext}"
        _supabase.storage.from_("documents").upload(storage_path, content, {"content-type": mime_type})

        result = _supabase.table("documents").insert({
            "user_id": user_id,
            "filename": filename,
            "file_size": len(content),
            "mime_type": mime_type,
            "storage_path": storage_path,
            "status": "queued",
        }).execute()

        doc = result.data[0]
        _executor.submit(process_document, doc["id"], user_id)
        return doc


@router.get("/documents")
async def list_documents(user_id: str = Depends(get_current_user)):
    result = (
        _supabase.table("documents")
        .select("id, filename, file_size, status, chunk_count, created_at, error_message, metadata")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .execute()
    )
    return result.data


@router.get("/documents/{document_id}")
async def get_document(document_id: str, user_id: str = Depends(get_current_user)):
    result = (
        _supabase.table("documents")
        .select("*")
        .eq("id", document_id)
        .eq("user_id", user_id)
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=404, detail="Document not found")
    return result.data[0]


@router.delete("/documents/{document_id}", status_code=204)
async def delete_document(document_id: str, user_id: str = Depends(get_current_user)):
    # Get document to find storage path
    doc = (
        _supabase.table("documents")
        .select("id, storage_path")
        .eq("id", document_id)
        .eq("user_id", user_id)
        .execute()
    )
    if not doc.data:
        raise HTTPException(status_code=404, detail="Document not found")

    storage_path = doc.data[0]["storage_path"]

    # Delete from Storage
    _supabase.storage.from_("documents").remove([storage_path])

    # Delete document record (CASCADE deletes chunks)
    _supabase.table("documents").delete().eq("id", document_id).execute()
