import { useState } from 'react'
import { AuthProvider, useAuth } from '@/contexts/AuthContext'
import { ThemeProvider } from '@/contexts/ThemeContext'
import LoginPage from '@/pages/LoginPage'
import ChatPage from '@/pages/ChatPage'
import DocumentsPage from '@/pages/DocumentsPage'
import SettingsModal from '@/pages/SettingsPage'
import './index.css'

export type ActiveView = 'chat' | 'documents'

function AppContent() {
  const { session, loading } = useAuth()
  const [activeView, setActiveView] = useState<ActiveView>('chat')
  const [settingsOpen, setSettingsOpen] = useState(false)

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center" style={{ backgroundColor: 'var(--color-cream)' }}>
        <div className="flex flex-col items-center gap-3">
          <img
            src="/logo.jpeg"
            alt="OpenNoodles"
            className="animate-pulse-warm logo-invert size-12 rounded-xl"
          />
          <p className="text-sm" style={{ color: 'var(--color-warm-gray)' }}>
            加载中...
          </p>
        </div>
      </div>
    )
  }

  if (!session) return <LoginPage />

  return (
    <>
      {activeView === 'chat' ? (
        <ChatPage activeView={activeView} onViewChange={setActiveView} onOpenSettings={() => setSettingsOpen(true)} />
      ) : (
        <DocumentsPage activeView={activeView} onViewChange={setActiveView} onOpenSettings={() => setSettingsOpen(true)} />
      )}
      {settingsOpen && <SettingsModal onClose={() => setSettingsOpen(false)} />}
    </>
  )
}

export default function App() {
  return (
    <ThemeProvider>
      <AuthProvider>
        <AppContent />
      </AuthProvider>
    </ThemeProvider>
  )
}
