import asyncio
import json
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse
from supabase import create_client
from langsmith import traceable

from app.auth import get_current_user
from app.config import settings
from app.llm import stream_chat_with_tools, generate_thread_title
from app.routes.settings import get_global_settings

router = APIRouter()

_supabase = create_client(settings.supabase_url, settings.supabase_service_key)


class CreateThreadRequest(BaseModel):
    title: str = "New Chat"


class UpdateThreadRequest(BaseModel):
    title: str


class SendMessageRequest(BaseModel):
    content: str


# --- Thread endpoints ---


@router.get("/threads")
async def list_threads(user_id: str = Depends(get_current_user)):
    result = (
        _supabase.table("threads")
        .select("*")
        .eq("user_id", user_id)
        .order("updated_at", desc=True)
        .execute()
    )
    return result.data


@router.post("/threads", status_code=201)
async def create_thread(
    body: CreateThreadRequest, user_id: str = Depends(get_current_user)
):
    result = (
        _supabase.table("threads")
        .insert({"user_id": user_id, "title": body.title})
        .execute()
    )
    return result.data[0]


@router.patch("/threads/{thread_id}")
async def update_thread(
    thread_id: str,
    body: UpdateThreadRequest,
    user_id: str = Depends(get_current_user),
):
    result = (
        _supabase.table("threads")
        .update({"title": body.title})
        .eq("id", thread_id)
        .eq("user_id", user_id)
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=404, detail="Thread not found")
    return result.data[0]


@router.delete("/threads/{thread_id}", status_code=204)
async def delete_thread(
    thread_id: str, user_id: str = Depends(get_current_user)
):
    _supabase.table("threads").delete().eq("id", thread_id).eq(
        "user_id", user_id
    ).execute()


# --- Message endpoints ---


@router.get("/threads/{thread_id}/messages")
async def list_messages(
    thread_id: str, user_id: str = Depends(get_current_user)
):
    # Verify thread belongs to user
    thread = (
        _supabase.table("threads")
        .select("id")
        .eq("id", thread_id)
        .eq("user_id", user_id)
        .execute()
    )
    if not thread.data:
        raise HTTPException(status_code=404, detail="Thread not found")

    result = (
        _supabase.table("messages")
        .select("*")
        .eq("thread_id", thread_id)
        .order("created_at")
        .execute()
    )
    return result.data


@router.post("/threads/{thread_id}/messages")
@traceable(name="send_message", run_type="chain")
async def send_message(
    thread_id: str,
    body: SendMessageRequest,
    user_id: str = Depends(get_current_user),
):
    # Verify thread belongs to user
    thread = (
        _supabase.table("threads")
        .select("id, title")
        .eq("id", thread_id)
        .eq("user_id", user_id)
        .execute()
    )
    if not thread.data:
        raise HTTPException(status_code=404, detail="Thread not found")

    is_first_message = thread.data[0].get("title") in ("新对话", "New Chat")

    # Save user message
    _supabase.table("messages").insert(
        {
            "thread_id": thread_id,
            "user_id": user_id,
            "role": "user",
            "content": body.content,
        }
    ).execute()

    # Fetch conversation history
    history = (
        _supabase.table("messages")
        .select("role, content")
        .eq("thread_id", thread_id)
        .order("created_at")
        .limit(settings.memory_window)
        .execute()
    )

    messages = [{"role": m["role"], "content": m["content"]} for m in history.data]

    # Load global LLM settings (falls back to .env defaults)
    user_llm_settings = get_global_settings()

    async def event_generator():
        full_response = ""
        all_sources: list[dict] = []
        loop = asyncio.get_event_loop()
        queue: asyncio.Queue[Optional[dict]] = asyncio.Queue()

        def _run_sync():
            try:
                for event in stream_chat_with_tools(
                    messages, user_id=user_id, thread_id=thread_id,
                    user_settings=user_llm_settings,
                ):
                    loop.call_soon_threadsafe(queue.put_nowait, event)
            finally:
                loop.call_soon_threadsafe(queue.put_nowait, None)

        task = loop.run_in_executor(None, _run_sync)

        while True:
            event = await queue.get()
            if event is None:
                break
            if event["type"] == "token":
                full_response += event["content"]
                yield {"data": json.dumps({"token": event["content"]})}
            elif event["type"] == "tool_start":
                yield {"data": json.dumps({"tool_start": event["name"], "args": event["args"]})}
            elif event["type"] == "tool_result":
                sources = event.get("sources") or []
                all_sources.extend(sources)
                yield {"data": json.dumps({"tool_result": event["name"], "sources": sources})}

        await task  # propagate any exceptions

        # Deduplicate sources by document: keep highest similarity per filename
        deduped = _deduplicate_sources(all_sources)

        # Save assistant message with sources
        insert_data = {
            "thread_id": thread_id,
            "user_id": user_id,
            "role": "assistant",
            "content": full_response,
        }
        if deduped:
            insert_data["sources"] = deduped
        _supabase.table("messages").insert(insert_data).execute()

        # Send final deduplicated sources so frontend can update
        if deduped:
            yield {"data": json.dumps({"final_sources": deduped})}

        # Update thread timestamp
        _supabase.table("threads").update(
            {"updated_at": "now()"}
        ).eq("id", thread_id).execute()

        # Auto-generate title from first message
        if is_first_message:
            title = generate_thread_title(body.content, user_settings=user_llm_settings)
            _supabase.table("threads").update(
                {"title": title}
            ).eq("id", thread_id).execute()
            yield {"data": json.dumps({"title": title})}

        yield {"data": json.dumps({"done": True})}

    return EventSourceResponse(event_generator())


def _deduplicate_sources(sources: list[dict]) -> list[dict]:
    """Deduplicate sources: keep best chunk per document, preserve order by similarity."""
    if not sources:
        return []

    # Group by filename, keep highest similarity
    best_by_file: dict[str, dict] = {}
    for s in sources:
        fname = s.get("filename", "unknown")
        existing = best_by_file.get(fname)
        if not existing or s.get("similarity", 0) > existing.get("similarity", 0):
            best_by_file[fname] = s

    # Sort by similarity descending
    deduped = sorted(best_by_file.values(), key=lambda x: x.get("similarity", 0), reverse=True)
    return deduped
