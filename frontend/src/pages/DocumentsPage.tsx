import { useCallback, useEffect, useRef, useState } from 'react'
import { useAuth } from '@/contexts/AuthContext'
import { supabase } from '@/lib/supabase'
import Sidebar from '@/components/chat/Sidebar'
import { Button } from '@/components/ui/button'
import { Upload, FileText, Trash2, AlertCircle, CheckCircle2, Loader2, Clock } from 'lucide-react'
import type { ActiveView } from '@/App'

interface DocumentMetadata {
  title?: string
  author?: string
  date?: string
  document_type?: string
  topics?: string[]
  language?: string
  summary?: string
}

interface Document {
  id: string
  filename: string
  file_size: number
  status: 'queued' | 'processing' | 'complete' | 'error' | 'skipped'
  chunk_count: number
  created_at: string
  error_message: string | null
  metadata: DocumentMetadata | null
}

interface DocumentsPageProps {
  activeView: ActiveView
  onViewChange: (view: ActiveView) => void
  onOpenSettings: () => void
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

function StatusBadge({ status, error }: { status: Document['status']; error: string | null }) {
  switch (status) {
    case 'queued':
      return (
        <span className="inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium" style={{ backgroundColor: 'var(--color-warm-muted)', color: 'var(--color-warm-gray)' }}>
          <Clock className="size-3" /> 排队中
        </span>
      )
    case 'processing':
      return (
        <span className="inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium" style={{ backgroundColor: 'var(--color-status-processing-bg)', color: 'var(--color-status-processing-text)' }}>
          <Loader2 className="size-3 animate-spin" /> 处理中
        </span>
      )
    case 'complete':
      return (
        <span className="inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium" style={{ backgroundColor: 'var(--color-status-complete-bg)', color: 'var(--color-status-complete-text)' }}>
          <CheckCircle2 className="size-3" /> 完成
        </span>
      )
    case 'error':
      return (
        <span className="inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium" title={error || ''} style={{ backgroundColor: 'var(--color-status-error-bg)', color: 'var(--color-status-error-text)' }}>
          <AlertCircle className="size-3" /> 失败
        </span>
      )
    case 'skipped':
      return (
        <span className="inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium" style={{ backgroundColor: 'var(--color-status-skipped-bg)', color: 'var(--color-status-skipped-text)' }}>
          <CheckCircle2 className="size-3" /> 已是最新
        </span>
      )
  }
}

export default function DocumentsPage({ activeView, onViewChange, onOpenSettings }: DocumentsPageProps) {
  const { session } = useAuth()
  const [documents, setDocuments] = useState<Document[]>([])
  const [uploading, setUploading] = useState(false)
  const [dragOver, setDragOver] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)

  const fetchDocuments = useCallback(async () => {
    if (!session) return
    const res = await fetch('/api/documents', {
      headers: { Authorization: `Bearer ${session.access_token}` },
    })
    if (res.ok) setDocuments(await res.json())
  }, [session])

  useEffect(() => {
    fetchDocuments()
  }, [fetchDocuments])

  // Poll every 3s while any document is still queued/processing
  useEffect(() => {
    const hasInProgress = documents.some(
      (d) => d.status === 'queued' || d.status === 'processing'
    )
    if (!hasInProgress) return

    const interval = setInterval(fetchDocuments, 3000)
    return () => clearInterval(interval)
  }, [documents, fetchDocuments])

  // Supabase Realtime subscription for document status updates
  useEffect(() => {
    if (!session) return

    const channel = supabase
      .channel('documents-status')
      .on(
        'postgres_changes',
        {
          event: 'UPDATE',
          schema: 'public',
          table: 'documents',
          filter: `user_id=eq.${session.user.id}`,
        },
        (payload) => {
          const updated = payload.new as Document
          setDocuments((prev) =>
            prev.map((d) => (d.id === updated.id ? { ...d, ...updated } : d))
          )
        }
      )
      .subscribe()

    return () => {
      supabase.removeChannel(channel)
    }
  }, [session])

  const uploadFile = async (file: File) => {
    if (!session) return
    setError(null)

    const ext = file.name.split('.').pop()?.toLowerCase()
    if (ext !== 'txt' && ext !== 'md' && ext !== 'pdf' && ext !== 'docx' && ext !== 'html' && ext !== 'htm') {
      setError('支持的格式：.txt, .md, .pdf, .docx, .html')
      return
    }

    setUploading(true)
    try {
      const formData = new FormData()
      formData.append('file', file)

      const res = await fetch('/api/documents/upload', {
        method: 'POST',
        headers: { Authorization: `Bearer ${session.access_token}` },
        body: formData,
      })

      if (!res.ok) {
        const data = await res.json()
        throw new Error(data.detail || 'Upload failed')
      }

      const doc = await res.json()
      setDocuments((prev) => {
        const idx = prev.findIndex((d) => d.id === doc.id)
        if (idx >= 0) {
          const updated = [...prev]
          updated[idx] = doc
          return updated
        }
        return [doc, ...prev]
      })
    } catch (err: any) {
      setError(err.message || '上传失败')
    } finally {
      setUploading(false)
    }
  }

  const deleteDocument = async (id: string) => {
    if (!session || !confirm('确定要删除这个文档吗？')) return
    await fetch(`/api/documents/${id}`, {
      method: 'DELETE',
      headers: { Authorization: `Bearer ${session.access_token}` },
    })
    setDocuments((prev) => prev.filter((d) => d.id !== id))
  }

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault()
    setDragOver(false)
    const file = e.dataTransfer.files[0]
    if (file) uploadFile(file)
  }

  return (
    <div className="flex h-screen" style={{ backgroundColor: 'var(--color-cream)' }}>
      <Sidebar
        selectedThreadId={null}
        onSelectThread={() => {}}
        onThreadCreated={() => {}}
        activeView={activeView}
        onViewChange={onViewChange}
        onOpenSettings={onOpenSettings}
      />

      <div className="flex flex-1 flex-col overflow-hidden">
        {/* Header */}
        <div className="px-6 py-4" style={{ borderBottom: '1px solid var(--color-warm-muted)' }}>
          <h1 className="text-lg font-medium" style={{ color: 'var(--color-charcoal)' }}>文档管理</h1>
          <p className="text-sm" style={{ color: 'var(--color-warm-gray-light)' }}>上传文档，让 AI 助手可以搜索和引用</p>
        </div>

        <div className="flex-1 overflow-y-auto px-6 py-4">
          <div className="mx-auto max-w-2xl space-y-6">
            {/* Upload zone */}
            <div
              className="flex cursor-pointer flex-col items-center gap-3 rounded-xl border-2 border-dashed p-8 transition-colors"
              style={{
                borderColor: dragOver ? 'var(--color-tomato)' : 'var(--color-warm-muted)',
                backgroundColor: dragOver ? 'rgba(229, 72, 77, 0.05)' : 'var(--color-surface)',
              }}
              onDragOver={(e) => { e.preventDefault(); setDragOver(true) }}
              onDragLeave={() => setDragOver(false)}
              onDrop={handleDrop}
              onClick={() => fileInputRef.current?.click()}
            >
              <Upload className="size-8" style={{ color: dragOver ? 'var(--color-tomato)' : 'var(--color-warm-gray-light)' }} />
              <div className="text-center">
                <p className="text-sm font-medium" style={{ color: 'var(--color-charcoal)' }}>
                  {uploading ? '上传中...' : '拖拽文件到这里，或点击选择'}
                </p>
                <p className="mt-1 text-xs" style={{ color: 'var(--color-warm-gray-light)' }}>
                  支持 .txt、.md、.pdf、.docx、.html 文件，最大 50MB
                </p>
              </div>
              <input
                ref={fileInputRef}
                type="file"
                accept=".txt,.md,.pdf,.docx,.html,.htm"
                className="hidden"
                onChange={(e) => {
                  const file = e.target.files?.[0]
                  if (file) uploadFile(file)
                  e.target.value = ''
                }}
              />
            </div>

            {error && (
              <div className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm" style={{ backgroundColor: 'var(--color-status-error-bg)', color: 'var(--color-status-error-text)' }}>
                <AlertCircle className="size-4 shrink-0" />
                {error}
              </div>
            )}

            {/* Document list */}
            {documents.length > 0 && (
              <div className="space-y-2">
                {documents.map((doc) => (
                  <div
                    key={doc.id}
                    className="flex items-center gap-3 rounded-xl border px-4 py-3 transition-colors"
                    style={{ borderColor: 'var(--color-warm-muted)', backgroundColor: 'var(--color-surface)' }}
                  >
                    <FileText className="size-5 shrink-0" style={{ color: 'var(--color-tomato)' }} />
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-sm font-medium" style={{ color: 'var(--color-charcoal)' }}>
                        {doc.filename}
                      </p>
                      <p className="text-xs" style={{ color: 'var(--color-warm-gray-light)' }}>
                        {formatFileSize(doc.file_size)}
                        {doc.status === 'complete' && ` · ${doc.chunk_count} 个分块`}
                        {doc.error_message && ` · ${doc.error_message}`}
                      </p>
                      {doc.status === 'complete' && doc.metadata && (
                        <div className="mt-1 flex flex-wrap gap-1">
                          {doc.metadata.document_type && (
                            <span className="inline-block rounded px-1.5 py-0.5 text-[10px] font-medium" style={{ backgroundColor: 'var(--color-warm-muted)', color: 'var(--color-warm-gray)' }}>
                              {doc.metadata.document_type}
                            </span>
                          )}
                          {doc.metadata.language && (
                            <span className="inline-block rounded px-1.5 py-0.5 text-[10px] font-medium" style={{ backgroundColor: 'var(--color-warm-muted)', color: 'var(--color-warm-gray)' }}>
                              {doc.metadata.language}
                            </span>
                          )}
                          {doc.metadata.topics?.slice(0, 3).map((topic) => (
                            <span key={topic} className="inline-block rounded px-1.5 py-0.5 text-[10px] font-medium" style={{ backgroundColor: 'var(--color-status-skipped-bg)', color: 'var(--color-status-skipped-text)' }}>
                              {topic}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                    <StatusBadge status={doc.status} error={doc.error_message} />
                    <Button
                      size="icon-xs"
                      variant="ghost"
                      onClick={() => deleteDocument(doc.id)}
                    >
                      <Trash2 className="size-4" style={{ color: 'var(--color-warm-gray)' }} />
                    </Button>
                  </div>
                ))}
              </div>
            )}

            {documents.length === 0 && !uploading && (
              <div className="flex flex-col items-center gap-2 py-12">
                <FileText className="size-10 opacity-20" />
                <p className="text-sm" style={{ color: 'var(--color-warm-gray-light)' }}>
                  还没有上传任何文档
                </p>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
