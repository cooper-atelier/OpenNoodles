import { useEffect, useState } from 'react'
import { useAuth } from '@/contexts/AuthContext'
import { useTheme } from '@/contexts/ThemeContext'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import {
  Plus,
  MessageSquare,
  Pencil,
  Trash2,
  Check,
  X,
  LogOut,
  FileText,
  Settings,
  Sun,
  Moon,
} from 'lucide-react'
import type { ActiveView } from '@/App'

interface Thread {
  id: string
  title: string
  updated_at: string
}

interface SidebarProps {
  selectedThreadId: string | null
  onSelectThread: (id: string) => void
  onThreadCreated: (thread: Thread) => void
  titleUpdate?: { id: string; title: string } | null
  activeView: ActiveView
  onViewChange: (view: ActiveView) => void
  onOpenSettings?: () => void
}

export default function Sidebar({
  selectedThreadId,
  onSelectThread,
  onThreadCreated,
  titleUpdate,
  activeView,
  onViewChange,
  onOpenSettings,
}: SidebarProps) {
  const { session, signOut } = useAuth()
  const { theme, toggleTheme } = useTheme()
  const [threads, setThreads] = useState<Thread[]>([])
  const [editingId, setEditingId] = useState<string | null>(null)
  const [editTitle, setEditTitle] = useState('')

  useEffect(() => {
    if (session) fetchThreads()
  }, [session])

  useEffect(() => {
    if (titleUpdate) {
      setThreads((prev) =>
        prev.map((t) => (t.id === titleUpdate.id ? { ...t, title: titleUpdate.title } : t))
      )
    }
  }, [titleUpdate])

  const fetchThreads = async () => {
    if (!session) return
    try {
      const res = await fetch('/api/threads', {
        headers: { Authorization: `Bearer ${session.access_token}` },
      })
      if (res.ok) {
        const data = await res.json()
        setThreads(data)
      } else {
        console.error('获取对话列表失败:', res.status, await res.text())
      }
    } catch (err) {
      console.error('获取对话列表失败:', err)
    }
  }

  const createThread = async () => {
    if (!session) return
    try {
      const res = await fetch('/api/threads', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${session.access_token}`,
        },
        body: JSON.stringify({ title: '新对话' }),
      })
      if (res.ok) {
        const thread = await res.json()
        setThreads((prev) => [thread, ...prev])
        onSelectThread(thread.id)
        onThreadCreated(thread)
      } else {
        console.error('创建对话失败:', res.status, await res.text())
      }
    } catch (err) {
      console.error('创建对话失败:', err)
    }
  }

  const renameThread = async (id: string) => {
    if (!session || !editTitle.trim()) return
    const res = await fetch(`/api/threads/${id}`, {
      method: 'PATCH',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${session.access_token}`,
      },
      body: JSON.stringify({ title: editTitle.trim() }),
    })
    if (res.ok) {
      setThreads((prev) =>
        prev.map((t) => (t.id === id ? { ...t, title: editTitle.trim() } : t))
      )
    }
    setEditingId(null)
  }

  const deleteThread = async (id: string) => {
    if (!session) return
    await fetch(`/api/threads/${id}`, {
      method: 'DELETE',
      headers: { Authorization: `Bearer ${session.access_token}` },
    })
    setThreads((prev) => prev.filter((t) => t.id !== id))
    if (selectedThreadId === id) {
      onSelectThread('')
    }
  }

  return (
    <div className="sidebar-pattern flex h-full w-64 flex-col border-r" style={{ borderColor: 'var(--color-warm-muted)' }}>
      {/* Brand header */}
      <div className="flex items-center gap-2.5 px-4 py-4" style={{ borderBottom: '1px solid var(--color-warm-muted)' }}>
        <img src="/logo.jpeg" alt="OpenNoodles" className="logo-invert size-8 rounded-lg shadow-sm ring-1 ring-black/5" />
        <span className="font-display text-base tracking-tight" style={{ color: 'var(--color-charcoal)' }}>
          OpenNoodles
        </span>
        <button
          onClick={toggleTheme}
          className="ml-auto flex size-7 items-center justify-center rounded-lg transition-colors"
          style={{ color: 'var(--color-warm-gray)' }}
          title={theme === 'dark' ? '切换到浅色模式' : '切换到深色模式'}
        >
          {theme === 'dark' ? <Sun className="size-4" /> : <Moon className="size-4" />}
        </button>
      </div>

      {/* Navigation tabs */}
      <div className="flex gap-1 p-2" style={{ borderBottom: '1px solid var(--color-warm-muted)' }}>
        <button
          onClick={() => onViewChange('chat')}
          className="flex flex-1 items-center justify-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition-colors"
          style={{
            backgroundColor: activeView === 'chat' ? 'var(--color-warm-muted)' : 'transparent',
            color: activeView === 'chat' ? 'var(--color-charcoal)' : 'var(--color-warm-gray-light)',
          }}
        >
          <MessageSquare className="size-3.5" />
          对话
        </button>
        <button
          onClick={() => onViewChange('documents')}
          className="flex flex-1 items-center justify-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition-colors"
          style={{
            backgroundColor: activeView === 'documents' ? 'var(--color-warm-muted)' : 'transparent',
            color: activeView === 'documents' ? 'var(--color-charcoal)' : 'var(--color-warm-gray-light)',
          }}
        >
          <FileText className="size-3.5" />
          文档
        </button>
      </div>

      {/* New thread button — only show in chat view */}
      {activeView === 'chat' && (
        <div className="p-3">
          <Button
            onClick={createThread}
            className="w-full gap-2 text-sm font-medium"
            variant="outline"
            style={{
              borderColor: 'var(--color-warm-muted)',
              color: 'var(--color-charcoal)',
            }}
          >
            <Plus className="size-4" style={{ color: 'var(--color-tomato)' }} />
            新对话
          </Button>
        </div>
      )}

      {/* Thread list — only show in chat view */}
      {activeView === 'chat' && (
        <div className="flex-1 overflow-y-auto px-2">
          {threads.map((thread, index) => (
            <div
              key={thread.id}
              className="animate-slide-in-left group mb-0.5 flex cursor-pointer items-center gap-2 rounded-lg px-2.5 py-2 transition-colors"
              style={{
                animationDelay: `${index * 30}ms`,
                animationFillMode: 'backwards',
                backgroundColor: selectedThreadId === thread.id ? 'var(--color-warm-muted)' : 'transparent',
              }}
              onMouseEnter={(e) => {
                if (selectedThreadId !== thread.id) {
                  e.currentTarget.style.backgroundColor = 'var(--color-warm-muted-light)'
                }
              }}
              onMouseLeave={(e) => {
                if (selectedThreadId !== thread.id) {
                  e.currentTarget.style.backgroundColor = 'transparent'
                }
              }}
              onClick={() => onSelectThread(thread.id)}
            >
              <MessageSquare
                className="size-4 shrink-0"
                style={{ color: selectedThreadId === thread.id ? 'var(--color-tomato)' : 'var(--color-warm-gray-light)' }}
              />

              {editingId === thread.id ? (
                <div className="flex flex-1 items-center gap-1">
                  <Input
                    value={editTitle}
                    onChange={(e) => setEditTitle(e.target.value)}
                    className="h-6 text-sm"
                    autoFocus
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') renameThread(thread.id)
                      if (e.key === 'Escape') setEditingId(null)
                    }}
                    onClick={(e) => e.stopPropagation()}
                  />
                  <Button
                    size="icon-xs"
                    variant="ghost"
                    onClick={(e) => {
                      e.stopPropagation()
                      renameThread(thread.id)
                    }}
                  >
                    <Check className="size-3" style={{ color: 'var(--color-tomato)' }} />
                  </Button>
                  <Button
                    size="icon-xs"
                    variant="ghost"
                    onClick={(e) => {
                      e.stopPropagation()
                      setEditingId(null)
                    }}
                  >
                    <X className="size-3" />
                  </Button>
                </div>
              ) : (
                <>
                  <span
                    className="flex-1 truncate text-sm"
                    style={{
                      color: selectedThreadId === thread.id ? 'var(--color-charcoal)' : 'var(--color-charcoal-light)',
                      fontWeight: selectedThreadId === thread.id ? 500 : 400,
                    }}
                  >
                    {thread.title}
                  </span>
                  <div className="hidden gap-0.5 group-hover:flex">
                    <Button
                      size="icon-xs"
                      variant="ghost"
                      onClick={(e) => {
                        e.stopPropagation()
                        setEditingId(thread.id)
                        setEditTitle(thread.title)
                      }}
                    >
                      <Pencil className="size-3" style={{ color: 'var(--color-warm-gray)' }} />
                    </Button>
                    <Button
                      size="icon-xs"
                      variant="ghost"
                      onClick={(e) => {
                        e.stopPropagation()
                        deleteThread(thread.id)
                      }}
                    >
                      <Trash2 className="size-3" style={{ color: 'var(--color-warm-gray)' }} />
                    </Button>
                  </div>
                </>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Spacer when in documents view */}
      {activeView === 'documents' && <div className="flex-1" />}

      {/* Settings & Sign out */}
      <div className="p-3 space-y-1" style={{ borderTop: '1px solid var(--color-warm-muted)' }}>
        <Button
          onClick={() => onOpenSettings?.()}
          variant="ghost"
          className="w-full gap-2 text-sm justify-start"
          style={{ color: 'var(--color-warm-gray)' }}
        >
          <Settings className="size-4" />
          设置
        </Button>
        <Button
          onClick={signOut}
          variant="ghost"
          className="w-full gap-2 text-sm justify-start"
          style={{ color: 'var(--color-warm-gray)' }}
        >
          <LogOut className="size-4" />
          退出登录
        </Button>
      </div>
    </div>
  )
}
