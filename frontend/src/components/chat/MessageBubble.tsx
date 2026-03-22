import { useState } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkMath from 'remark-math'
import remarkGfm from 'remark-gfm'
import rehypeKatex from 'rehype-katex'
import 'katex/dist/katex.min.css'
import { Search, ChevronDown, ChevronRight, BookOpen, Globe, Database } from 'lucide-react'
import type { Message, Source } from './ChatArea'

function SourceRef({ source, index }: { source: Source; index: number }) {
  const [expanded, setExpanded] = useState(false)

  // Web source: render as clickable external link
  if (source.url) {
    const domain = (() => {
      try { return new URL(source.url).hostname } catch { return source.url }
    })()

    return (
      <a
        href={source.url}
        target="_blank"
        rel="noopener noreferrer"
        className="flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs transition-colors hover:shadow-sm no-underline"
        style={{ borderColor: 'var(--color-warm-muted)', backgroundColor: 'var(--color-surface)', color: 'inherit' }}
      >
        <Globe className="size-3" style={{ color: 'var(--color-tomato)' }} />
        <span
          className="inline-flex items-center justify-center rounded px-1.5 text-[10px] font-bold"
          style={{ backgroundColor: 'var(--color-tomato)', color: 'white' }}
        >
          {index}
        </span>
        <span className="truncate max-w-[200px]">{source.title || domain}</span>
        <span style={{ color: 'var(--color-warm-gray-light)' }}>{domain}</span>
      </a>
    )
  }

  // Document source: expandable chip
  return (
    <div
      className="cursor-pointer rounded-lg border px-2.5 py-1.5 text-xs transition-colors hover:shadow-sm"
      style={{ borderColor: 'var(--color-warm-muted)', backgroundColor: 'var(--color-surface)' }}
      onClick={() => setExpanded(!expanded)}
    >
      <div className="flex items-center gap-1.5">
        {expanded ? <ChevronDown className="size-3" /> : <ChevronRight className="size-3" />}
        <span
          className="inline-flex items-center justify-center rounded px-1.5 text-[10px] font-bold"
          style={{ backgroundColor: 'var(--color-tomato)', color: 'white' }}
        >
          {index}, {source.filename}
        </span>
        <span style={{ color: 'var(--color-warm-gray-light)' }}>
          {(source.similarity * 100).toFixed(0)}% 匹配
        </span>
      </div>
      {expanded && (
        <p className="mt-1.5 whitespace-pre-wrap text-xs leading-relaxed" style={{ color: 'var(--color-warm-gray)' }}>
          {source.content}
        </p>
      )}
    </div>
  )
}

export default function MessageBubble({
  message,
  isStreaming = false,
}: {
  message: Message
  isStreaming?: boolean
}) {
  const isUser = message.role === 'user'

  if (isUser) {
    return (
      <div className="flex justify-end">
        <div
          className="max-w-[75%] rounded-2xl rounded-br-md px-4 py-2.5 shadow-sm"
          style={{
            backgroundColor: 'var(--color-tomato)',
            color: 'white',
          }}
        >
          <p className="whitespace-pre-wrap text-sm leading-relaxed">{message.content}</p>
        </div>
      </div>
    )
  }

  // Show loading indicator when: streaming with no content yet, OR actively searching
  const showLoading = isStreaming && !message.content && !message.searching
  const showSearching = message.searching

  return (
    <div className="flex justify-start gap-2.5">
      {/* Assistant avatar */}
      <div
        className="mt-0.5 flex size-7 shrink-0 items-center justify-center rounded-full shadow-sm ring-1 ring-black/5"
        style={{ backgroundColor: 'var(--color-cream-dark)' }}
      >
        <img src="/logo.jpeg" alt="" className="logo-invert size-5 rounded-full" />
      </div>

      <div className="max-w-[80%] space-y-2">
        {/* Searching indicator */}
        {showSearching && (
          <div
            className="flex items-center gap-2 rounded-xl px-3 py-2 text-xs"
            style={{ backgroundColor: 'var(--color-warm-muted)', color: 'var(--color-warm-gray)' }}
          >
            {message.searchType === 'query_structured_data' ? (
              <>
                <Database className="size-3.5 animate-pulse" style={{ color: 'var(--color-tomato)' }} />
                正在查询数据...
              </>
            ) : message.searchType === 'web_search' ? (
              <>
                <Globe className="size-3.5 animate-pulse" style={{ color: 'var(--color-tomato)' }} />
                正在搜索网络...
              </>
            ) : (
              <>
                <Search className="size-3.5 animate-pulse" style={{ color: 'var(--color-tomato)' }} />
                正在搜索文档...
              </>
            )}
          </div>
        )}

        {/* Message content */}
        <div
          className="rounded-2xl rounded-tl-md px-4 py-2.5 shadow-sm ring-1"
          style={{
            backgroundColor: 'var(--color-surface)',
            ringColor: 'var(--color-warm-muted)',
          }}
        >
          {message.content ? (
            <div className={`prose-noodles prose prose-sm max-w-none${isStreaming ? ' streaming-cursor' : ''}`}>
              <ReactMarkdown remarkPlugins={[remarkMath, remarkGfm]} rehypePlugins={[rehypeKatex]}>{message.content}</ReactMarkdown>
            </div>
          ) : (showLoading || showSearching) ? (
            <div className="flex items-center gap-1.5 py-1">
              <span
                className="size-1.5 rounded-full animate-pulse"
                style={{ backgroundColor: 'var(--color-tomato)', animationDelay: '0ms' }}
              />
              <span
                className="size-1.5 rounded-full animate-pulse"
                style={{ backgroundColor: 'var(--color-tomato)', animationDelay: '150ms' }}
              />
              <span
                className="size-1.5 rounded-full animate-pulse"
                style={{ backgroundColor: 'var(--color-tomato)', animationDelay: '300ms' }}
              />
            </div>
          ) : null}
        </div>

        {/* Source citations — numbered references, no filenames */}
        {message.sources && message.sources.length > 0 && (
          <div className="space-y-1">
            <div className="flex items-center gap-1 px-1 text-[10px] font-medium" style={{ color: 'var(--color-warm-gray-light)' }}>
              <BookOpen className="size-3" />
              引用来源
            </div>
            <div className="flex flex-wrap gap-1.5">
              {message.sources.map((source, i) => (
                <SourceRef key={i} source={source} index={i + 1} />
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
