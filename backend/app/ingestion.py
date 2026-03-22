from __future__ import annotations

import hashlib
import logging
import time

from langsmith import traceable
from supabase import create_client

from app.chunking import chunk_text
from app.config import settings
from app.embeddings import generate_embeddings
from app.metadata import extract_metadata
from app.parsing import parse_document

logger = logging.getLogger(__name__)

_supabase = create_client(settings.supabase_url, settings.supabase_service_key)

EMBEDDING_BATCH_SIZE = 50


def _update_document_status(document_id: str, status: str, **extra):
    """Update document status (triggers Supabase Realtime automatically)."""
    data = {"status": status, "updated_at": "now()", **extra}
    _supabase.table("documents").update(data).eq("id", document_id).execute()


def _log_step(step: str, start: float) -> float:
    """打印带时间戳的步骤日志，返回当前时间。"""
    now = time.time()
    elapsed = now - start
    print(f"[摄取管道] {step} — 耗时 {elapsed:.3f}s")
    logger.info(f"[摄取管道] {step} — 耗时 {elapsed:.3f}s")
    return now


@traceable(name="process_document", run_type="chain")
def process_document(document_id: str, user_id: str):
    """Full ingestion pipeline: download → chunk → embed → store."""
    pipeline_start = time.time()
    print(f"[摄取管道] 开始处理文档 {document_id}")
    try:
        t = time.time()
        _update_document_status(document_id, "processing")
        t = _log_step("更新状态为 processing", t)

        # 1. Get document record
        doc = _supabase.table("documents").select("*").eq("id", document_id).single().execute()
        storage_path = doc.data["storage_path"]
        filename = doc.data["filename"]
        t = _log_step("获取文档记录", t)

        # 2. Download file from Supabase Storage
        file_bytes = _supabase.storage.from_("documents").download(storage_path)
        text = parse_document(file_bytes, filename)
        t = _log_step(f"从存储下载文件 ({len(text)} 字符)", t)

        # 3. Compute content hash
        content_hash = hashlib.sha256(text.encode()).hexdigest()
        t = _log_step("计算内容哈希", t)

        # 3a. Hash-based dedup: skip if content unchanged
        stored_hash = doc.data.get("content_hash")
        if stored_hash and stored_hash == content_hash:
            _update_document_status(document_id, "skipped", last_processed_at="now()")
            _log_step("内容未变，跳过处理", t)
            return

        # 3b. Hash mismatch: delete old chunks before reprocessing
        if stored_hash and stored_hash != content_hash:
            _supabase.table("chunks").delete().eq("document_id", document_id).execute()
            _supabase.table("documents").update({"previous_hash": stored_hash}).eq("id", document_id).execute()
            t = _log_step("内容已变，删除旧分块", t)

        # 3c. Metadata extraction (non-blocking)
        try:
            metadata = extract_metadata(text)
            _supabase.table("documents").update({"metadata": metadata.model_dump()}).eq("id", document_id).execute()
            t = _log_step("元数据提取完成", t)
        except Exception as meta_err:
            logger.warning(f"Metadata extraction failed for {document_id}: {meta_err}")
            t = _log_step("元数据提取失败（已跳过）", t)

        # 4. Chunk
        is_markdown = not filename.lower().endswith(".txt")
        chunks = chunk_text(text, is_markdown=is_markdown)
        t = _log_step(f"文本分块完成 ({len(chunks)} 个分块)", t)

        if not chunks:
            _update_document_status(document_id, "complete", chunk_count=0, content_hash=content_hash, last_processed_at="now()")
            _log_step("无分块，标记完成", t)
            return

        # 5. Generate embeddings in batches
        all_embeddings: list[list[float]] = []
        for i in range(0, len(chunks), EMBEDDING_BATCH_SIZE):
            batch_texts = [c.content for c in chunks[i:i + EMBEDDING_BATCH_SIZE]]
            batch_num = i // EMBEDDING_BATCH_SIZE + 1
            print(f"[摄取管道] 开始生成嵌入向量 — 批次 {batch_num} ({len(batch_texts)} 个文本)")
            all_embeddings.extend(generate_embeddings(batch_texts))
            t = _log_step(f"嵌入向量生成完成 — 批次 {batch_num}", t)

        # 6. Insert chunks with embeddings
        rows = [
            {
                "document_id": document_id,
                "user_id": user_id,
                "content": chunk.content,
                "chunk_index": chunk.chunk_index,
                "embedding": emb,
                "token_count": chunk.token_count,
            }
            for chunk, emb in zip(chunks, all_embeddings)
        ]
        _supabase.table("chunks").insert(rows).execute()
        t = _log_step(f"保存 {len(rows)} 个分块到数据库", t)

        # 7. Mark complete
        _update_document_status(document_id, "complete", chunk_count=len(chunks), content_hash=content_hash, last_processed_at="now()")
        total = time.time() - pipeline_start
        print(f"[摄取管道] 文档处理完成 — 总耗时 {total:.3f}s，{len(chunks)} 个分块")
        logger.info(f"Document {document_id} ingested: {len(chunks)} chunks in {total:.3f}s")

    except Exception as e:
        total = time.time() - pipeline_start
        print(f"[摄取管道] 处理失败 — 耗时 {total:.3f}s — 错误: {e}")
        logger.exception(f"Ingestion failed for document {document_id}")
        _update_document_status(document_id, "error", error_message=str(e)[:500])
