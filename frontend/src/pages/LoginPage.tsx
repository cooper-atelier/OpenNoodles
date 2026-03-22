import { useState } from 'react'
import { supabase } from '@/lib/supabase'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'

export default function LoginPage() {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [isSignUp, setIsSignUp] = useState(false)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setLoading(true)

    const { error } = isSignUp
      ? await supabase.auth.signUp({ email, password })
      : await supabase.auth.signInWithPassword({ email, password })

    if (error) {
      setError(error.message)
    }
    setLoading(false)
  }

  return (
    <div className="warm-mesh-bg grain-overlay relative flex min-h-screen items-center justify-center p-4">
      {/* Decorative floating elements */}
      <div className="pointer-events-none absolute inset-0 overflow-hidden">
        <div
          className="animate-float absolute top-[15%] left-[10%] size-2 rounded-full"
          style={{ backgroundColor: 'var(--color-tomato)', opacity: 0.15 }}
        />
        <div
          className="animate-float absolute top-[30%] right-[15%] size-3 rounded-full"
          style={{ backgroundColor: 'var(--color-tomato)', opacity: 0.1, animationDelay: '1s' }}
        />
        <div
          className="animate-float absolute bottom-[25%] left-[20%] size-2.5 rounded-full"
          style={{ backgroundColor: 'var(--color-tomato)', opacity: 0.12, animationDelay: '0.5s' }}
        />
      </div>

      <div className="animate-slide-up w-full max-w-sm">
        {/* Logo + Brand */}
        <div className="mb-8 flex flex-col items-center gap-4">
          <img
            src="/logo.jpeg"
            alt="OpenNoodles"
            className="size-20 rounded-2xl shadow-lg ring-1 ring-black/5 logo-invert"
          />
          <div className="text-center">
            <h1 className="font-display text-3xl tracking-tight" style={{ color: 'var(--color-charcoal)' }}>
              OpenNoodles
            </h1>
            <p className="mt-1 text-sm" style={{ color: 'var(--color-warm-gray)' }}>
              智能知识助手
            </p>
          </div>
        </div>

        {/* Card */}
        <div
          className="rounded-2xl border p-6 shadow-sm"
          style={{
            backgroundColor: 'var(--color-surface)',
            borderColor: 'var(--color-warm-muted)',
          }}
        >
          <h2
            className="font-display mb-6 text-center text-xl"
            style={{ color: 'var(--color-charcoal)' }}
          >
            {isSignUp ? '创建账号' : '欢迎回来'}
          </h2>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="email" className="text-xs font-medium tracking-wide uppercase" style={{ color: 'var(--color-warm-gray)' }}>
                邮箱
              </Label>
              <Input
                id="email"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
                required
                className="h-10 border-warm-muted bg-cream/50 transition-all focus:bg-white"
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="password" className="text-xs font-medium tracking-wide uppercase" style={{ color: 'var(--color-warm-gray)' }}>
                密码
              </Label>
              <Input
                id="password"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                required
                minLength={6}
                className="h-10 border-warm-muted bg-cream/50 transition-all focus:bg-white"
              />
            </div>

            {error && (
              <div
                className="rounded-lg px-3 py-2 text-sm"
                style={{
                  backgroundColor: 'rgba(220, 38, 38, 0.06)',
                  color: '#DC2626',
                  border: '1px solid rgba(220, 38, 38, 0.12)',
                }}
              >
                {error}
              </div>
            )}

            <Button
              type="submit"
              className="h-10 w-full text-sm font-medium tracking-wide"
              disabled={loading}
              style={{
                backgroundColor: loading ? 'var(--color-warm-gray-light)' : 'var(--color-tomato)',
                color: 'white',
              }}
            >
              {loading ? '加载中...' : isSignUp ? '注册' : '登录'}
            </Button>
          </form>

          <div className="mt-5 text-center">
            <span className="text-sm" style={{ color: 'var(--color-warm-gray)' }}>
              {isSignUp ? '已有账号？' : '没有账号？'}
            </span>
            <button
              type="button"
              className="ml-1 text-sm font-medium underline underline-offset-2 transition-colors hover:opacity-80"
              style={{ color: 'var(--color-tomato)' }}
              onClick={() => {
                setIsSignUp(!isSignUp)
                setError('')
              }}
            >
              {isSignUp ? '登录' : '注册'}
            </button>
          </div>
        </div>

        {/* Footer */}
        <p className="mt-6 text-center text-xs" style={{ color: 'var(--color-warm-gray-light)' }}>
          Powered by Agentic RAG
        </p>
      </div>
    </div>
  )
}
