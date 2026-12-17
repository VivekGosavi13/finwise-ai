import { useEffect, useRef, useState } from 'react'
import { AlertTriangle, Bot, CheckCircle2, Info, Send, Sparkles, User } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { useFetch } from '../hooks/useApi'
import { errorMessage, get, post } from '../services/api'
import { Badge, Card, EmptyState, PageHeader, Spinner, Tabs } from '../components/ui'
import { ScoreRing } from '../charts/Charts'
import { fmtDate, monthISO, monthLabel, shiftMonth } from '../utils/format'

const SUGGESTIONS = ['How much did I spend this month?', 'What is my biggest expense category?', 'How much did I save last month?', 'Am I spending more than I earn?', 'How can I reduce my monthly expenses?', 'Any unusual transactions?']
const SEV = { warning: [AlertTriangle, 'text-warn'], positive: [CheckCircle2, 'text-ok'], info: [Info, 'text-accent'] }

function ModeBadge({ status }) {
  if (!status) return null
  return status.mode === 'ai'
    ? <Badge tone="ok">AI mode · {status.provider}</Badge>
    : <span title={status.label}><Badge tone="warn">Rule-based fallback mode</Badge></span>
}

function Chat({ status }) {
  const { user } = useAuth(); const toast = useToast()
  const [msgs, setMsgs] = useState([]); const [text, setText] = useState(''); const [busy, setBusy] = useState(false)
  const end = useRef(null)
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }) }, [msgs, busy])
  const send = async (q) => {
    const message = (q ?? text).trim()
    if (!message || busy) return
    setText(''); setMsgs((m) => [...m, { role: 'user', text: message }]); setBusy(true)
    try { const r = await post('/ai/chat/', { message }); setMsgs((m) => [...m, { role: 'bot', ...r }]) }
    catch (e) { setMsgs((m) => [...m, { role: 'bot', text: errorMessage(e), error: true }]); if (e.response?.status !== 429) toast(errorMessage(e), 'error') }
    finally { setBusy(false) }
  }
  return (
    <Card pad={false} className="flex h-[70vh] min-h-[420px] flex-col">
      <div className="flex-1 space-y-4 overflow-y-auto p-4" aria-live="polite">
        {msgs.length === 0 && (
          <div className="flex h-full flex-col items-center justify-center gap-4 text-center">
            <Bot className="h-9 w-9 text-accent" />
            <p className="max-w-md text-sm text-mute">Ask about your own finances. Every figure is calculated from your recorded data by the backend; the AI only helps phrase the answer.</p>
            <div className="flex max-w-xl flex-wrap justify-center gap-2">{SUGGESTIONS.map((s) => <button key={s} className="btn-ghost text-xs" onClick={() => send(s)}>{s}</button>)}</div>
          </div>)}
        {msgs.map((m, i) => (
          <div key={i} className={`flex gap-2.5 ${m.role === 'user' ? 'justify-end' : ''}`}>
            {m.role === 'bot' && <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-accent/15 text-accent"><Bot className="h-4 w-4" /></span>}
            <div className={`max-w-[85%] rounded-xl px-3.5 py-2.5 text-sm ${m.role === 'user' ? 'bg-accent text-accent-fg' : m.error ? 'bg-bad/10 text-bad' : 'bg-surface2'}`}>
              <p className="whitespace-pre-wrap">{m.answer || m.text}</p>
              {m.role === 'bot' && !m.error && (
                <div className="mt-2 flex flex-wrap items-center gap-2 text-[11px] text-mute">
                  {m.mode === 'ai' ? <Badge tone="ok">AI · {m.provider}</Badge> : <Badge tone="warn">Rule-based</Badge>}
                  <span>Calculated from your data · informational, not financial advice</span>
                  {m.note && m.mode !== 'ai' && <span className="basis-full">{m.note}</span>}
                </div>)}
            </div>
            {m.role === 'user' && <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-surface2"><User className="h-4 w-4" /></span>}
          </div>))}
        {busy && <div className="flex items-center gap-2 text-sm text-mute"><Spinner className="h-4 w-4" />Analysing your data…</div>}
        <div ref={end} />
      </div>
      <form onSubmit={(e) => { e.preventDefault(); send() }} className="flex gap-2 border-t border-line p-3">
        <input aria-label="Ask a question" className="input" maxLength={500} placeholder="Ask about your spending, savings, budgets…" value={text} onChange={(e) => setText(e.target.value)} />
        <button className="btn-primary" disabled={busy || !text.trim()} aria-label="Send"><Send className="h-4 w-4" /></button>
      </form>
    </Card>
  )
}

function Insights() {
  const { money } = useAuth()
  const ins = useFetch('/ai/insights/'); const health = useFetch('/analytics/health-score/'); const anom = useFetch('/analytics/anomalies/')
  return (
    <div className="grid gap-4 lg:grid-cols-3">
      <Card title="Data-driven insights" className="lg:col-span-2" action={<Badge>computed from your records</Badge>}>
        {!ins.data ? <Spinner /> : ins.data.items.length === 0 ? <EmptyState icon={Sparkles} title="No insights yet" message="Add a few weeks of transactions and budgets to unlock personalised insights." /> : (
          <ul className="space-y-3">{ins.data.items.map((i, k) => { const [I, c] = SEV[i.severity]; return <li key={k} className="flex gap-3"><I className={`mt-0.5 h-5 w-5 shrink-0 ${c}`} /><div><p className="text-sm font-medium">{i.title}</p><p className="text-sm text-mute">{i.message}</p></div></li> })}</ul>)}
      </Card>
      <div className="space-y-4">
        <Card title="Financial health score">
          {!health.data ? <Spinner /> : (
            <>
              <div className="flex items-center gap-3"><ScoreRing score={health.data.score} size={96} /><div><p className="font-medium">{health.data.label}</p>{health.data.reference_month && <p className="text-xs text-mute">Based on {fmtDate(health.data.reference_month, { month: 'long', year: 'numeric' })}</p>}</div></div>
              <ul className="mt-3 space-y-2 text-xs">{health.data.components.map((c) => <li key={c.key}><span className="font-medium">{c.name}</span> <span className="text-mute">· weight {c.weight}% · score {c.score}</span><br /><span className="text-mute">{c.detail}</span></li>)}</ul>
              <p className="mt-3 text-[11px] text-mute">Score = weighted average of the components above. Components without data are left out and weights re-balanced.</p>
            </>)}
        </Card>
        <Card title="Worth reviewing" action={<Badge>not fraud alerts</Badge>}>
          {!anom.data ? <Spinner /> : anom.data.length === 0 ? <p className="text-sm text-mute">Nothing unusual compared with your history.</p> : (
            <ul className="space-y-2 text-sm">{anom.data.map((a) => <li key={a.id}><span className="font-medium">{money(a.amount)}</span> · {a.category} <span className="text-xs text-mute">{fmtDate(a.date)}</span><br /><span className="text-xs text-mute">{a.reason}</span></li>)}</ul>)}
        </Card>
      </div>
    </div>
  )
}

function Summary() {
  const toast = useToast()
  const [month, setMonth] = useState(monthISO())
  const saved = useFetch('/ai/monthly-summary/', { month })
  const [busy, setBusy] = useState(false)
  const generate = async () => {
    setBusy(true)
    try { const r = await post('/ai/monthly-summary/', { month }); saved.setData(r) } catch (e) { toast(errorMessage(e), 'error') } finally { setBusy(false) }
  }
  const s = saved.data
  return (
    <Card title="Monthly financial summary" action={<div className="flex items-center gap-1"><button className="btn-ghost px-2" aria-label="Previous month" onClick={() => setMonth(shiftMonth(month, -1))}>‹</button><span className="min-w-32 text-center text-sm">{monthLabel(month)}</span><button className="btn-ghost px-2" aria-label="Next month" onClick={() => setMonth(shiftMonth(month, 1))}>›</button></div>}>
      {saved.loading ? <Spinner /> : !s ? (
        <EmptyState icon={Sparkles} title="No summary generated yet" message="Create a personalised summary with income, spending, savings, patterns and targets for next month." action={<button className="btn-primary" disabled={busy} onClick={generate}>{busy && <Spinner className="h-4 w-4" />}Generate summary</button>} />
      ) : (
        <div>
          <div className="mb-3 flex flex-wrap items-center gap-2 text-xs text-mute">{s.mode === 'ai' ? <Badge tone="ok">AI · {s.provider}</Badge> : <Badge tone="warn">Rule-based summary (no AI provider)</Badge>}<span>Generated {fmtDate(s.generated_at)}</span>{s.data?.is_partial && <Badge>month in progress</Badge>}</div>
          <div className="space-y-3 text-sm">{s.narrative.split('\n\n').map((p, i) => <p key={i}>{p}</p>)}</div>
          <button className="btn-ghost mt-4" disabled={busy} onClick={generate}>{busy && <Spinner className="h-4 w-4" />}Regenerate</button>
        </div>)}
    </Card>
  )
}

export default function Assistant() {
  const [tab, setTab] = useState('chat')
  const [status, setStatus] = useState(null)
  useEffect(() => { get('/ai/status/').then(setStatus).catch(() => {}) }, [])
  return (
    <div>
      <PageHeader title="AI financial assistant" subtitle="Ask questions, get insights and monthly summaries based on your real data"
        actions={<><ModeBadge status={status} /><Tabs value={tab} onChange={setTab} tabs={[['chat', 'Ask'], ['insights', 'Insights'], ['summary', 'Monthly summary']]} /></>} />
      {status?.mode === 'fallback' && <div role="note" className="mb-4 flex gap-2 rounded-lg border border-warn/40 bg-warn/10 p-3 text-xs"><Info className="h-4 w-4 shrink-0 text-warn" /><span>{status.label} Set <code>AI_PROVIDER</code> and <code>AI_API_KEY</code> in the backend <code>.env</code> to enable natural-language phrasing by an LLM. Numbers are always computed by the backend.</span></div>}
      {tab === 'chat' && <Chat status={status} />}
      {tab === 'insights' && <Insights />}
      {tab === 'summary' && <Summary />}
    </div>
  )
}
