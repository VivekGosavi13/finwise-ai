import { useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { Bell, CheckCheck, Trash2 } from 'lucide-react'
import { useToast } from '../context/ToastContext'
import { useFetch } from '../hooks/useApi'
import { del, errorMessage, patch, post } from '../services/api'
import { Badge, Card, EmptyState, ErrorState, PageHeader, PageSpinner } from '../components/ui'
import { fmtDate } from '../utils/format'

const TONE = { danger: 'bad', warning: 'warn', success: 'ok', info: 'accent' }

export default function Notifications() {
  const toast = useToast(); const nav = useNavigate()
  const { data, error, reload } = useFetch('/notifications/', { page_size: 50 })
  useEffect(() => { post('/notifications/refresh/').then(reload).catch(() => {}) }, []) // eslint-disable-line
  const act = async (fn) => { try { await fn(); reload() } catch (e) { toast(errorMessage(e), 'error') } }
  if (error) return <ErrorState message={error} onRetry={reload} />
  if (!data) return <PageSpinner />
  const unread = data.results.filter((n) => !n.is_read).length
  return (
    <div>
      <PageHeader title="Notifications" subtitle={unread ? `${unread} unread` : 'You are all caught up'}
        actions={<><button className="btn-ghost" disabled={!unread} onClick={() => act(() => post('/notifications/mark-all-read/'))}><CheckCheck className="h-4 w-4" />Mark all read</button><button className="btn-ghost" disabled={!data.results.length} onClick={() => act(() => del('/notifications/clear/'))}><Trash2 className="h-4 w-4" />Clear</button></>} />
      <Card pad={false}>
        {data.results.length === 0 ? <EmptyState icon={Bell} title="No notifications" message="Budget alerts, upcoming bills, low balances and goal milestones will appear here." /> : (
          <ul className="divide-y divide-line">
            {data.results.map((n) => (
              <li key={n.id} className={`flex items-start gap-3 px-4 py-3 ${n.is_read ? 'opacity-70' : ''}`}>
                <span className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${n.is_read ? 'bg-line' : 'bg-accent'}`} />
                <button className="min-w-0 flex-1 text-left" onClick={() => { if (!n.is_read) act(() => patch(`/notifications/${n.id}/`, { is_read: true })); if (n.link) nav(n.link) }}>
                  <p className="text-sm font-medium">{n.title} <Badge tone={TONE[n.severity] || 'mute'}>{n.severity}</Badge></p>
                  <p className="text-sm text-mute">{n.message}</p><p className="mt-0.5 text-xs text-mute">{fmtDate(n.created_at)}</p>
                </button>
                <button aria-label="Delete notification" className="text-mute hover:text-bad" onClick={() => act(() => del(`/notifications/${n.id}/`))}><Trash2 className="h-4 w-4" /></button>
              </li>))}
          </ul>)}
      </Card>
    </div>
  )
}
