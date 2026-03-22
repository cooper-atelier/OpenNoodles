# Progress

Track your progress. Update this file as you complete modules - Claude Code reads this to understand where you are in the project.

## Convention
- `[ ]` = Not started
- `[-]` = In progress
- `[x]` = Completed

## Modules

### Module 1: App Shell + Auth + Chat + LLM + Observability
- [x] Project scaffolding (frontend: Vite + React + TS + Tailwind + shadcn/ui, backend: FastAPI + venv)
- [x] Supabase schema + RLS (threads, messages tables with full RLS policies)
- [x] Auth (backend JWT verification + frontend auth context, login/signup page)
- [x] Chat backend (SSE streaming, thread CRUD, message endpoints, LLM integration)
- [x] Chat frontend (Sidebar, ChatArea, MessageBubble, SSE client)
- [x] LangSmith observability (@traceable decorators on LLM calls)

### Module 2: Document Ingestion + RAG Retrieval
- [x] Database schema (documents + chunks tables, pgvector, RLS, match_chunks function)
- [x] Backend config (embedding endpoint, retrieval, chunking settings)
- [x] Embedding client (OpenAI-compatible, LangSmith traced)
- [x] Chunking module (recursive character splitter, markdown-aware)
- [x] Ingestion pipeline (download → chunk → embed → store, background thread)
- [x] Document management API (upload, list, get, delete endpoints)
- [x] Retrieval function (vector similarity search via pgvector RPC)
- [x] Chat tool calling (agentic loop with retrieve_documents tool, SSE tool events)
- [x] Frontend navigation (Chat/Documents view switching)
- [x] Documents page (drag-and-drop upload, status badges, Realtime subscription, delete)
- [x] Chat source citations (searching indicator, collapsible source chips)

### Module 3: Record Manager (Deduplication)
- [x] SQL migration (previous_hash, last_processed_at columns, 'skipped' status)
- [x] Upload route dedup (detect existing doc by user_id + filename, reuse record on re-upload)
- [x] Ingestion hash comparison (skip unchanged content, delete old chunks on change)
- [x] Frontend skipped status badge + re-upload visual duplicate fix
- [x] Record manager tests (6 tests covering upload dedup + ingestion hash logic)

### Module 4: Metadata Extraction + Chunking Fix
- [x] Chunking parameter fix (chunk_size 512→256, chunk_overlap 50→25 for better embedding alignment)
- [x] SQL migration (metadata JSONB column, GIN index, match_chunks filter_document_ids param)
- [x] Metadata extraction module (LLM-driven structured extraction with Pydantic model)
- [x] Ingestion pipeline integration (non-blocking metadata extraction between hash check and chunking)
- [x] Metadata-filtered retrieval (two-step: JSONB containment query → filtered vector search)
- [x] Tool definition update (metadata_filters param, updated system prompt)
- [x] Documents API (metadata included in list response)
- [x] Frontend metadata badges (document_type, language, topics on completed document cards)
- [x] Tests (10 new tests: 5 metadata, 2 ingestion, 2 retrieval, 1 tools)

### Module 5: Multi-format Support + UI Enhancements
- [x] Docling dependency (document converter for PDF, DOCX, HTML)
- [x] Parsing module (format-agnostic parse_document with lazy docling init)
- [x] Backend routes updated (expanded allowed types, MIME mapping)
- [x] Ingestion pipeline updated (uses parse_document, markdown chunking for rich formats)
- [x] Frontend DocumentsPage (accepts .pdf, .docx, .html, .htm uploads)
- [x] LaTeX rendering in chat (remark-math + rehype-katex)
- [x] Markdown tables in chat (remark-gfm plugin)
- [x] Citation format updated ([index, filename] with match percentage)
- [x] Settings UI security (fully masked base URLs with show/hide toggle)
- [x] Tests (7 parsing + 2 route + 2 ingestion = 11 new tests)

### Module 6: Hybrid Search + RRF Fusion + Reranking
- [x] SQL migration (fts tsvector column, GIN index, auto-populate trigger, match_chunks_fts RPC)
- [x] Config settings (hybrid_search_enabled, rrf_k, bm25/vector weights, bm25_match_count, rerank settings)
- [x] Reranking module (LLM-based chunk reranking with Pydantic models, feature-flagged off)
- [x] Retrieval refactor (keyword_search, rrf_fuse pure function, hybrid orchestration in retrieve_documents)
- [x] Tools module update (score field in format string and sources dict)
- [x] Tests (6 retrieval + 3 rerank = 9 new tests)

### Module 7: Text-to-SQL Tool + Web Search Fallback
- [x] SQL migration (execute_readonly_query RPC with transaction_read_only + statement_timeout)
- [x] Config settings (text_to_sql_enabled, text_to_sql_max_rows, web_search_enabled, web_search_api_key, web_search_max_results)
- [x] Text-to-SQL module (generate_sql via LLM, validate_sql with sqlparse, execute_structured_query RPC flow)
- [x] Web search module (Tavily API integration with httpx, source formatting)
- [x] Tools module update (3 tool definitions, get_tools() dynamic builder, updated system prompt, dispatcher)
- [x] LLM module update (uses get_tools() for dynamic tool list)
- [x] Frontend updates (Source interface with url/title, tool-specific search indicators, web source links)
- [x] Tests (11 text-to-sql + 4 web search + 5 tools = 20 new tests)

### Testing
- [x] Pytest test suite (148 tests across 18 files covering all backend modules)
- [x] Test infrastructure (conftest.py with shared fixtures, env mocking, Supabase/OpenAI mocks)
- [x] CLAUDE.md updated with testing instructions for future development
