import { useCallback, useState } from 'react'
import Sidebar from '@/components/chat/Sidebar'
import ChatArea from '@/components/chat/ChatArea'
import type { ActiveView } from '@/App'

interface ChatPageProps {
  activeView: ActiveView
  onViewChange: (view: ActiveView) => void
  onOpenSettings: () => void
}

export default function ChatPage({ activeView, onViewChange, onOpenSettings }: ChatPageProps) {
  const [selectedThreadId, setSelectedThreadId] = useState<string | null>(null)
  const [threadTitleUpdate, setThreadTitleUpdate] = useState<{ id: string; title: string } | null>(null)

  const handleTitleGenerated = useCallback((threadId: string, title: string) => {
    setThreadTitleUpdate({ id: threadId, title })
  }, [])

  return (
    <div className="flex h-screen" style={{ backgroundColor: 'var(--color-cream)' }}>
      <Sidebar
        selectedThreadId={selectedThreadId}
        onSelectThread={(id) => setSelectedThreadId(id || null)}
        onThreadCreated={(thread) => setSelectedThreadId(thread.id)}
        titleUpdate={threadTitleUpdate}
        activeView={activeView}
        onViewChange={onViewChange}
        onOpenSettings={onOpenSettings}
      />
      <ChatArea
        threadId={selectedThreadId}
        onTitleGenerated={handleTitleGenerated}
      />
    </div>
  )
}
