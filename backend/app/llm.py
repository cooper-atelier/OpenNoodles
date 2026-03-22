from __future__ import annotations

from collections.abc import Generator
from typing import Optional
from openai import OpenAI
from langsmith import traceable

from app.config import settings
from app.tools import get_tools, SYSTEM_PROMPT, execute_tool

_client = OpenAI(base_url=settings.llm_base_url, api_key=settings.llm_api_key, timeout=120.0)


def _get_client(user_settings: Optional[dict] = None) -> tuple[OpenAI, str]:
    """Return (client, model) for the given user settings, or the global default."""
    if not user_settings:
        return _client, settings.llm_model
    return (
        OpenAI(
            base_url=user_settings["llm_base_url"],
            api_key=user_settings["llm_api_key"],
            timeout=120.0,
        ),
        user_settings["llm_model"],
    )


@traceable(name="stream_chat_completion", run_type="llm")
def stream_chat_completion(
    messages: list[dict],
    *,
    user_id: str = "",
    thread_id: str = "",
    user_settings: Optional[dict] = None,
) -> Generator[str, None, None]:
    """Stream chat completion from any OpenAI-compatible endpoint (no tools)."""
    client, model = _get_client(user_settings)
    response = client.chat.completions.create(
        model=model,
        messages=messages,
        stream=True,
    )
    for chunk in response:
        if chunk.choices and chunk.choices[0].delta.content:
            yield chunk.choices[0].delta.content


@traceable(name="stream_chat_with_tools", run_type="chain")
def stream_chat_with_tools(
    messages: list[dict],
    *,
    user_id: str = "",
    thread_id: str = "",
    user_settings: Optional[dict] = None,
) -> Generator[dict, None, None]:
    """Stream chat completion with tool calling support.

    Yields dicts:
      {"type": "token", "content": "..."}
      {"type": "tool_start", "name": "...", "args": "..."}
      {"type": "tool_result", "name": "...", "result": "...", "sources": [...]}
      {"type": "done"}
    """
    client, model = _get_client(user_settings)

    # Prepend system prompt
    full_messages = [{"role": "system", "content": SYSTEM_PROMPT}] + messages

    while True:
        response = client.chat.completions.create(
            model=model,
            messages=full_messages,
            tools=get_tools(),
            stream=True,
        )

        # Accumulate tool calls from streamed chunks
        tool_calls_acc: dict[int, dict] = {}  # index -> {id, name, arguments}
        finish_reason = None

        for chunk in response:
            choice = chunk.choices[0] if chunk.choices else None
            if not choice:
                continue

            delta = choice.delta

            # Stream content tokens
            if delta.content:
                yield {"type": "token", "content": delta.content}

            # Accumulate tool call fragments
            if delta.tool_calls:
                for tc_delta in delta.tool_calls:
                    idx = tc_delta.index
                    if idx not in tool_calls_acc:
                        tool_calls_acc[idx] = {"id": "", "name": "", "arguments": ""}
                    if tc_delta.id:
                        tool_calls_acc[idx]["id"] = tc_delta.id
                    if tc_delta.function:
                        if tc_delta.function.name:
                            tool_calls_acc[idx]["name"] = tc_delta.function.name
                        if tc_delta.function.arguments:
                            tool_calls_acc[idx]["arguments"] += tc_delta.function.arguments

            if choice.finish_reason:
                finish_reason = choice.finish_reason

        if finish_reason == "tool_calls" and tool_calls_acc:
            # Build the assistant message with tool_calls for the conversation
            assistant_tool_calls = []
            for idx in sorted(tool_calls_acc.keys()):
                tc = tool_calls_acc[idx]
                assistant_tool_calls.append({
                    "id": tc["id"],
                    "type": "function",
                    "function": {"name": tc["name"], "arguments": tc["arguments"]},
                })

            full_messages.append({
                "role": "assistant",
                "tool_calls": assistant_tool_calls,
            })

            # Execute each tool
            for tc_msg in assistant_tool_calls:
                name = tc_msg["function"]["name"]
                args = tc_msg["function"]["arguments"]

                yield {"type": "tool_start", "name": name, "args": args}

                result_str, sources = execute_tool(name, args, user_id)

                yield {"type": "tool_result", "name": name, "result": result_str[:500], "sources": sources}

                full_messages.append({
                    "role": "tool",
                    "tool_call_id": tc_msg["id"],
                    "content": result_str,
                })

            # Loop back to call LLM again with tool results
            continue
        else:
            # LLM returned content — we're done
            break


@traceable(name="generate_thread_title", run_type="llm")
def generate_thread_title(user_message: str, user_settings: Optional[dict] = None) -> str:
    """Generate a short title for a thread based on the user's first message."""
    client, model = _get_client(user_settings)
    response = client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "system",
                "content": "根据用户的消息生成一个简短的对话标题（不超过20个字）。只返回标题文本，不要加引号或其他格式。",
            },
            {"role": "user", "content": user_message},
        ],
    )
    return response.choices[0].message.content.strip()
