import { useState } from 'react'
import { ChevronLeft, ChevronRight } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { useFetch } from '../hooks/useApi'
import { Card, ErrorState, PageHeader, PageSpinner } from '../components/ui'
import { monthISO, monthLabel, shiftMonth } from '../utils/format'

export default function Calendar() {
  const { money } = useAuth()
  const [month, setMonth] = useState(monthISO())
  const [sel, setSel] = useState(null)
  const { data, error, reload } = useFetch('/analytics/calendar/', { month })
  const [y, m] = month.split('-').map(Number)
  const first = new Date(y, m - 1, 1)
  const offset = (first.getDay() + 6) % 7 // Monday first
  const daysInMonth = new Date(y, m, 0).getDate()
  const cells = [...Array(offset).fill(null), ...Array.from({ length: daysInMonth }, (_, i) => i + 1)]
  const iso = (d) => `${month}-${String(d).padStart(2, '0')}`
  const today = new Date(); const todayIso = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(today.getDate()).padStart(2, '0')}`
  if (error) return <ErrorState message={error} onRetry={reload} />
  const days = data?.days || {}
  const detail = sel && days[sel]

  return (
    <div>
      <PageHeader title="Financial calendar" subtitle="Daily income and spending, plus scheduled payments"
        actions={<div className="flex items-center gap-1"><button className="btn-ghost px-2" aria-label="Previous month" onClick={() => { setMonth(shiftMonth(month, -1)); setSel(null) }}><ChevronLeft className="h-4 w-4" /></button><span className="min-w-36 text-center text-sm font-medium">{monthLabel(month)}</span><button className="btn-ghost px-2" aria-label="Next month" onClick={() => { setMonth(shiftMonth(month, 1)); setSel(null) }}><ChevronRight className="h-4 w-4" /></button></div>} />
      {!data ? <PageSpinner /> : (
        <div className="grid gap-4 lg:grid-cols-3">
          <Card className="lg:col-span-2" pad={false}>
            <div className="grid grid-cols-7 border-b border-line text-center text-xs text-mute">{['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].map((d) => <div key={d} className="py-2">{d}</div>)}</div>
            <div className="grid grid-cols-7">
              {cells.map((d, i) => {
                if (!d) return <div key={`e${i}`} className="min-h-16 border-b border-r border-line/50 sm:min-h-20" />
                const info = days[iso(d)]
                return (
                  <button key={d} onClick={() => setSel(iso(d))} className={`min-h-16 border-b border-r border-line/50 p-1 text-left align-top transition hover:bg-surface2 sm:min-h-20 sm:p-1.5 ${sel === iso(d) ? 'bg-accent/10' : ''}`} aria-label={`${d} ${monthLabel(month)}`}>
                    <span className={`inline-flex h-5 w-5 items-center justify-center rounded-full text-xs ${iso(d) === todayIso ? 'bg-accent text-accent-fg' : ''}`}>{d}</span>
                    {info && <div className="mt-0.5 space-y-0.5 text-[10px] leading-tight tabular-nums sm:text-xs">
                      {Number(info.income) > 0 && <div className="truncate text-ok">+{money.compact(info.income)}</div>}
                      {Number(info.expense) > 0 && <div className="truncate text-bad">−{money.compact(info.expense)}</div>}
                      {info.upcoming.length > 0 && <div className="truncate text-accent">● {info.upcoming.length} due</div>}
                    </div>}
                  </button>)
              })}
            </div>
          </Card>
          <Card title={sel ? sel : 'Select a day'}>
            {!sel ? <p className="text-sm text-mute">Choose a day to see totals and scheduled payments. Gold dots mark upcoming recurring items.</p> : !detail ? <p className="text-sm text-mute">No activity on this day.</p> : (
              <div className="space-y-3 text-sm">
                <div className="flex justify-between"><span className="text-mute">Income</span><span className="text-ok tabular-nums">{money(detail.income)}</span></div>
                <div className="flex justify-between"><span className="text-mute">Expenses</span><span className="text-bad tabular-nums">{money(detail.expense)}</span></div>
                <div className="flex justify-between"><span className="text-mute">Transactions</span><span>{detail.count}</span></div>
                {detail.upcoming.length > 0 && <div><p className="mb-1 text-xs font-medium text-mute">Scheduled</p><ul className="space-y-1">{detail.upcoming.map((u, i) => <li key={i} className="flex justify-between"><span>{u.description}</span><span className="tabular-nums">{money(u.amount)}</span></li>)}</ul></div>}
              </div>)}
          </Card>
        </div>)}
    </div>
  )
}
