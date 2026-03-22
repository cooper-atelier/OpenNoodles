import { useCallback, useEffect, useState } from 'react'
import { useAuth } from '@/contexts/AuthContext'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Save, Loader2, CheckCircle2, X, Eye, EyeOff, ShieldAlert } from 'lucide-react'

interface SettingsData {
  llm_base_url: string
  llm_model: string
  llm_api_key_set: boolean
  llm_api_key_masked: string
  embedding_base_url: string
  embedding_model: string
  embedding_api_key_set: boolean
  embedding_api_key_masked: string
  embedding_dimension: number
}

interface SettingsModalProps {
  onClose: () => void
}

export default function SettingsModal({ onClose }: SettingsModalProps) {
  const { session, isAdmin } = useAuth()
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const [llmBaseUrl, setLlmBaseUrl] = useState('')
  const [llmModel, setLlmModel] = useState('')
  const [llmApiKey, setLlmApiKey] = useState('')
  const [llmApiKeySet, setLlmApiKeySet] = useState(false)
  const [llmApiKeyMasked, setLlmApiKeyMasked] = useState('')
  const [showLlmUrl, setShowLlmUrl] = useState(false)
  const [showLlmKey, setShowLlmKey] = useState(false)

  const [embeddingBaseUrl, setEmbeddingBaseUrl] = useState('')
  const [embeddingModel, setEmbeddingModel] = useState('')
  const [embeddingApiKey, setEmbeddingApiKey] = useState('')
  const [embeddingApiKeySet, setEmbeddingApiKeySet] = useState(false)
  const [embeddingApiKeyMasked, setEmbeddingApiKeyMasked] = useState('')
  const [showEmbeddingUrl, setShowEmbeddingUrl] = useState(false)
  const [showEmbeddingKey, setShowEmbeddingKey] = useState(false)
  const [embeddingDimension, setEmbeddingDimension] = useState(1024)

  const fetchSettings = useCallback(async () => {
    if (!session) return
    try {
      const res = await fetch('/api/settings', {
        headers: { Authorization: `Bearer ${session.access_token}` },
      })
      if (res.ok) {
        const data: SettingsData = await res.json()
        setLlmBaseUrl(data.llm_base_url)
        setLlmModel(data.llm_model)
        setLlmApiKeySet(data.llm_api_key_set)
        setLlmApiKeyMasked(data.llm_api_key_masked)
        setEmbeddingBaseUrl(data.embedding_base_url)
        setEmbeddingModel(data.embedding_model)
        setEmbeddingApiKeySet(data.embedding_api_key_set)
        setEmbeddingApiKeyMasked(data.embedding_api_key_masked)
        setEmbeddingDimension(data.embedding_dimension)
      }
    } finally {
      setLoading(false)
    }
  }, [session])

  useEffect(() => {
    fetchSettings()
  }, [fetchSettings])

  // Close on Escape key
  useEffect(() => {
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', handleKey)
    return () => window.removeEventListener('keydown', handleKey)
  }, [onClose])

  const handleSave = async () => {
    if (!session) return
    setSaving(true)
    setError(null)
    setSaved(false)

    const body: Record<string, string | number> = {
      llm_base_url: llmBaseUrl,
      llm_model: llmModel,
      embedding_base_url: embeddingBaseUrl,
      embedding_model: embeddingModel,
      embedding_dimension: embeddingDimension,
    }
    if (llmApiKey) body.llm_api_key = llmApiKey
    if (embeddingApiKey) body.embedding_api_key = embeddingApiKey

    try {
      const res = await fetch('/api/settings', {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${session.access_token}`,
        },
        body: JSON.stringify(body),
      })
      if (!res.ok) {
        const data = await res.json()
        throw new Error(data.detail || '保存失败')
      }
      const data: SettingsData = await res.json()
      setLlmApiKeySet(data.llm_api_key_set)
      setLlmApiKeyMasked(data.llm_api_key_masked)
      setEmbeddingApiKeySet(data.embedding_api_key_set)
      setEmbeddingApiKeyMasked(data.embedding_api_key_masked)
      setLlmApiKey('')
      setEmbeddingApiKey('')
      setSaved(true)
      setTimeout(() => {
        setSaved(false)
        onClose()
      }, 800)
    } catch (err: any) {
      setError(err.message || '保存失败')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center"
      style={{ backgroundColor: 'rgba(0, 0, 0, 0.4)', backdropFilter: 'blur(2px)' }}
      onClick={(e) => { if (e.target === e.currentTarget) onClose() }}
    >
      <div
        className="relative w-full max-w-xl rounded-2xl border shadow-xl"
        style={{ borderColor: 'var(--color-warm-muted)', backgroundColor: 'var(--color-cream)', maxHeight: '85vh' }}
      >
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4" style={{ borderBottom: '1px solid var(--color-warm-muted)' }}>
          <div>
            <h2 className="text-lg font-medium" style={{ color: 'var(--color-charcoal)' }}>设置</h2>
            <p className="text-sm" style={{ color: 'var(--color-warm-gray-light)' }}>配置 LLM 和嵌入模型的提供商与模型</p>
          </div>
          <Button size="icon-xs" variant="ghost" onClick={onClose}>
            <X className="size-5" style={{ color: 'var(--color-warm-gray)' }} />
          </Button>
        </div>

        {/* Body */}
        <div className="overflow-y-auto px-6 py-6" style={{ maxHeight: 'calc(85vh - 130px)' }}>
          {loading ? (
            <div className="flex items-center justify-center py-12">
              <Loader2 className="size-6 animate-spin" style={{ color: 'var(--color-warm-gray-light)' }} />
            </div>
          ) : (
            <form autoComplete="off" onSubmit={(e) => e.preventDefault()} className="space-y-8">
              {!isAdmin && (
                <div className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm" style={{ backgroundColor: 'var(--color-status-processing-bg)', color: 'var(--color-status-processing-text)' }}>
                  <ShieldAlert className="size-4 shrink-0" />
                  仅管理员可修改设置
                </div>
              )}
              {/* LLM Settings */}
              <section className="space-y-4">
                <h2 className="text-sm font-semibold uppercase tracking-wider" style={{ color: 'var(--color-warm-gray)' }}>
                  对话模型 (LLM)
                </h2>
                <div className="space-y-3 rounded-xl border p-4" style={{ borderColor: 'var(--color-warm-muted)', backgroundColor: 'var(--color-surface)' }}>
                  <div className="space-y-1.5">
                    <Label className="text-xs" style={{ color: 'var(--color-warm-gray)' }}>Base URL</Label>
                    <div className="relative">
                      <Input
                        type={showLlmUrl ? 'text' : 'password'}
                        value={llmBaseUrl}
                        onChange={(e) => setLlmBaseUrl(e.target.value)}
                        placeholder="https://api.openai.com/v1"
                        className="pr-10 text-sm"
                        autoComplete="off"
                        disabled={!isAdmin}
                      />
                      <button
                        type="button"
                        onClick={() => setShowLlmUrl(!showLlmUrl)}
                        className="absolute right-2 top-1/2 -translate-y-1/2 p-1 rounded opacity-60 hover:opacity-100"
                        tabIndex={-1}
                      >
                        {showLlmUrl ? (
                          <EyeOff className="size-4" style={{ color: 'var(--color-warm-gray-light)' }} />
                        ) : (
                          <Eye className="size-4" style={{ color: 'var(--color-warm-gray-light)' }} />
                        )}
                      </button>
                    </div>
                  </div>
                  <div className="space-y-1.5">
                    <Label className="text-xs" style={{ color: 'var(--color-warm-gray)' }}>模型名称</Label>
                    <Input
                      value={llmModel}
                      onChange={(e) => setLlmModel(e.target.value)}
                      placeholder="gpt-4o"
                      className="text-sm"
                      autoComplete="off"
                      disabled={!isAdmin}
                    />
                  </div>
                  <div className="space-y-1.5">
                    <Label className="text-xs" style={{ color: 'var(--color-warm-gray)' }}>
                      API Key {llmApiKeySet && <span className="text-green-600">(已设置: {llmApiKeyMasked})</span>}
                    </Label>
                    <div className="relative">
                      <Input
                        type={showLlmKey ? 'text' : 'password'}
                        value={llmApiKey}
                        onChange={(e) => setLlmApiKey(e.target.value)}
                        placeholder={llmApiKeySet ? '留空保持不变' : 'sk-...'}
                        className="pr-10 text-sm"
                        autoComplete="new-password"
                        disabled={!isAdmin}
                      />
                      <button
                        type="button"
                        onClick={() => setShowLlmKey(!showLlmKey)}
                        className="absolute right-2 top-1/2 -translate-y-1/2 p-1 rounded opacity-60 hover:opacity-100"
                        tabIndex={-1}
                      >
                        {showLlmKey ? (
                          <EyeOff className="size-4" style={{ color: 'var(--color-warm-gray-light)' }} />
                        ) : (
                          <Eye className="size-4" style={{ color: 'var(--color-warm-gray-light)' }} />
                        )}
                      </button>
                    </div>
                  </div>
                </div>
              </section>

              {/* Embedding Settings */}
              <section className="space-y-4">
                <h2 className="text-sm font-semibold uppercase tracking-wider" style={{ color: 'var(--color-warm-gray)' }}>
                  嵌入模型 (Embedding)
                </h2>
                <div className="space-y-3 rounded-xl border p-4" style={{ borderColor: 'var(--color-warm-muted)', backgroundColor: 'var(--color-surface)' }}>
                  <div className="space-y-1.5">
                    <Label className="text-xs" style={{ color: 'var(--color-warm-gray)' }}>Base URL</Label>
                    <div className="relative">
                      <Input
                        type={showEmbeddingUrl ? 'text' : 'password'}
                        value={embeddingBaseUrl}
                        onChange={(e) => setEmbeddingBaseUrl(e.target.value)}
                        placeholder="https://api.openai.com/v1"
                        className="pr-10 text-sm"
                        autoComplete="off"
                        disabled={!isAdmin}
                      />
                      <button
                        type="button"
                        onClick={() => setShowEmbeddingUrl(!showEmbeddingUrl)}
                        className="absolute right-2 top-1/2 -translate-y-1/2 p-1 rounded opacity-60 hover:opacity-100"
                        tabIndex={-1}
                      >
                        {showEmbeddingUrl ? (
                          <EyeOff className="size-4" style={{ color: 'var(--color-warm-gray-light)' }} />
                        ) : (
                          <Eye className="size-4" style={{ color: 'var(--color-warm-gray-light)' }} />
                        )}
                      </button>
                    </div>
                  </div>
                  <div className="space-y-1.5">
                    <Label className="text-xs" style={{ color: 'var(--color-warm-gray)' }}>模型名称</Label>
                    <Input
                      value={embeddingModel}
                      onChange={(e) => setEmbeddingModel(e.target.value)}
                      placeholder="text-embedding-3-small"
                      className="text-sm"
                      autoComplete="off"
                      disabled={!isAdmin}
                    />
                  </div>
                  <div className="space-y-1.5">
                    <Label className="text-xs" style={{ color: 'var(--color-warm-gray)' }}>
                      API Key {embeddingApiKeySet && <span className="text-green-600">(已设置: {embeddingApiKeyMasked})</span>}
                    </Label>
                    <div className="relative">
                      <Input
                        type={showEmbeddingKey ? 'text' : 'password'}
                        value={embeddingApiKey}
                        onChange={(e) => setEmbeddingApiKey(e.target.value)}
                        placeholder={embeddingApiKeySet ? '留空保持不变' : 'sk-...'}
                        className="pr-10 text-sm"
                        autoComplete="new-password"
                        disabled={!isAdmin}
                      />
                      <button
                        type="button"
                        onClick={() => setShowEmbeddingKey(!showEmbeddingKey)}
                        className="absolute right-2 top-1/2 -translate-y-1/2 p-1 rounded opacity-60 hover:opacity-100"
                        tabIndex={-1}
                      >
                        {showEmbeddingKey ? (
                          <EyeOff className="size-4" style={{ color: 'var(--color-warm-gray-light)' }} />
                        ) : (
                          <Eye className="size-4" style={{ color: 'var(--color-warm-gray-light)' }} />
                        )}
                      </button>
                    </div>
                  </div>
                  <div className="space-y-1.5">
                    <Label className="text-xs" style={{ color: 'var(--color-warm-gray)' }}>向量维度</Label>
                    <Input
                      type="number"
                      value={embeddingDimension}
                      onChange={(e) => setEmbeddingDimension(parseInt(e.target.value) || 1024)}
                      placeholder="1024"
                      className="text-sm"
                      autoComplete="off"
                      disabled={!isAdmin}
                    />
                  </div>
                </div>
              </section>

              {error && (
                <div className="rounded-lg px-3 py-2 text-sm" style={{ backgroundColor: 'var(--color-status-error-bg)', color: 'var(--color-status-error-text)' }}>
                  {error}
                </div>
              )}

              {isAdmin && (
              <Button
                type="button"
                onClick={handleSave}
                disabled={saving}
                className="gap-2"
                style={{ backgroundColor: 'var(--color-tomato)', color: 'white' }}
              >
                {saving ? (
                  <Loader2 className="size-4 animate-spin" />
                ) : saved ? (
                  <CheckCircle2 className="size-4" />
                ) : (
                  <Save className="size-4" />
                )}
                {saving ? '保存中...' : saved ? '已保存' : '保存设置'}
              </Button>
              )}
            </form>
          )}
        </div>
      </div>
    </div>
  )
}
