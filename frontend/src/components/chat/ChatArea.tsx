import { useEffect, useRef, useState } from 'react'
import { useAuth } from '@/contexts/AuthContext'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import { Send } from 'lucide-react'
import MessageBubble from './MessageBubble'

export interface Source {
  filename?: string
  content: string
  similarity: number
  url?: string
  title?: string
}

export interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  sources?: Source[]
  searching?: boolean
  searchType?: string
}

interface ChatAreaProps {
  threadId: string | null
  onTitleGenerated?: (threadId: string, title: string) => void
}

export default function ChatArea({ threadId, onTitleGenerated }: ChatAreaProps) {
  const { session } = useAuth()
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [streaming, setStreaming] = useState(false)
  const [streamingId, setStreamingId] = useState<string | null>(null)
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!threadId || !session) return
    fetchMessages()
  }, [threadId, session])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const fetchMessages = async () => {
    if (!threadId || !session) return
    const res = await fetch(`/api/threads/${threadId}/messages`, {
      headers: { Authorization: `Bearer ${session.access_token}` },
    })
    if (res.ok) {
      const data = await res.json()
      // Map DB messages to our Message interface, including persisted sources
      const mapped: Message[] = data.map((m: any) => ({
        id: m.id,
        role: m.role,
        content: m.content,
        sources: m.sources || undefined,
      }))
      setMessages(mapped)
    }
  }

  const sendMessage = async () => {
    if (!input.trim() || !threadId || !session || streaming) return

    const userMessage: Message = {
      id: crypto.randomUUID(),
      role: 'user',
      content: input.trim(),
    }
    setMessages((prev) => [...prev, userMessage])
    setInput('')
    setStreaming(true)

    const assistantId = crypto.randomUUID()
    setStreamingId(assistantId)
    setMessages((prev) => [
      ...prev,
      { id: assistantId, role: 'assistant', content: '' },
    ])

    try {
      const res = await fetch(`/api/threads/${threadId}/messages`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${session.access_token}`,
        },
        body: JSON.stringify({ content: userMessage.content }),
      })

      if (!res.ok) throw new Error('Failed to send message')

      const reader = res.body?.getReader()
      const decoder = new TextDecoder()

      if (!reader) throw new Error('No reader')

      let buffer = ''
      while (true) {
        const { done, value } = await reader.read()
        if (done) break

        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() || ''

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            try {
              const data = JSON.parse(line.slice(6))
              if (data.token) {
                setMessages((prev) =>
                  prev.map((m) =>
                    m.id === assistantId
                      ? { ...m, content: m.content + data.token, searching: false }
                      : m
                  )
                )
              }
              if (data.tool_start) {
                setMessages((prev) =>
                  prev.map((m) =>
                    m.id === assistantId
                      ? { ...m, searching: true, searchType: data.tool_start }
                      : m
                  )
                )
              }
              if (data.tool_result) {
                // Keep searching=true — the loading indicator stays until tokens arrive
                setMessages((prev) =>
                  prev.map((m) =>
                    m.id === assistantId
                      ? { ...m, sources: [...(m.sources || []), ...(data.sources || [])] }
                      : m
                  )
                )
              }
              if (data.final_sources) {
                // Replace sources with deduplicated final set from backend
                setMessages((prev) =>
                  prev.map((m) =>
                    m.id === assistantId
                      ? { ...m, sources: data.final_sources }
                      : m
                  )
                )
              }
              if (data.title && threadId) {
                onTitleGenerated?.(threadId, data.title)
              }
            } catch {
              // skip non-JSON lines
            }
          }
        }
      }
    } catch (err) {
      console.error('Stream error:', err)
    } finally {
      setStreaming(false)
      setStreamingId(null)
    }
  }

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      sendMessage()
    }
  }

  if (!threadId) {
    return (
      <div className="flex flex-1 flex-col items-center justify-center gap-4">
        <img
          src="/logo.jpeg"
          alt="OpenNoodles"
          className="animate-float logo-invert size-16 rounded-2xl opacity-40"
        />
        <p className="text-sm" style={{ color: 'var(--color-warm-gray-light)' }}>
          选择或创建一个对话开始聊天
        </p>
      </div>
    )
  }

  return (
    <div className="flex flex-1 flex-col" style={{ backgroundColor: 'var(--color-cream)' }}>
      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-6 py-4">
        <div className="mx-auto max-w-2xl space-y-4">
          {messages.map((msg) => (
            <MessageBubble
              key={msg.id}
              message={msg}
              isStreaming={msg.id === streamingId}
            />
          ))}
          <div ref={bottomRef} />
        </div>
      </div>

      {/* Input area */}
      <div className="px-6 pb-4">
        <div
          className="mx-auto flex max-w-2xl gap-2 rounded-xl border p-2 shadow-sm transition-shadow focus-within:shadow-md"
          style={{
            backgroundColor: 'var(--color-surface)',
            borderColor: 'var(--color-warm-muted)',
          }}
        >
          <Textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="输入消息..."
            className="min-h-[44px] max-h-[200px] resize-none border-0 bg-transparent shadow-none focus-visible:ring-0"
            rows={1}
          />
          <Button
            onClick={sendMessage}
            disabled={!input.trim() || streaming}
            size="icon"
            className="shrink-0 self-end rounded-lg transition-all"
            style={{
              backgroundColor: !input.trim() || streaming ? 'var(--color-warm-muted)' : 'var(--color-tomato)',
              color: !input.trim() || streaming ? 'var(--color-warm-gray-light)' : 'white',
            }}
          >
            <Send className="size-4" />
          </Button>
        </div>
        <p className="mt-2 text-center text-xs" style={{ color: 'var(--color-warm-gray-light)' }}>
          OpenNoodles 可能会犯错，请核实重要信息
        </p>
      </div>
    </div>
  )
}
