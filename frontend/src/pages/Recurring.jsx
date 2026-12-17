import { useState } from 'react'
import { Edit3, Pause, Play, Plus, Repeat, Trash2 } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { useFetch } from '../hooks/useApi'
import { del, errorMessage, fieldErrors, patch, post } from '../services/api'
import { Badge, Card, ConfirmDialog, EmptyState, ErrorState, Modal, PageHeader, PageSpinner, SelectInput, Spinner, Stat, Tabs, TextInput } from '../components/ui'
import { fmtDate, todayISO } from '../utils/format'

const FREQ = [['daily', 'Daily'], ['weekly', 'Weekly'], ['monthly', 'Monthly'], ['yearly', 'Yearly']]

function RecurringForm({ open, onClose, initial, preset, accounts, categories, onSaved }) {
  const toast = useToast()
  const blank = { type: 'expense', amount: '', account: '', category: '', description: '', frequency: 'monthly', start_date: todayISO(), end_date: '', is_subscription: false }
  const [f, setF] = useState(blank); const [errs, setErrs] = useState({}); const [busy, setBusy] = useState(false); const [key, setKey] = useState(null)
  const k = initial?.id ?? (preset ? `p-${preset.description}` : 'new')
  if (open && key !== k) {
    setKey(k); setErrs({})
    const acc = accounts.find((a) => !a.is_archived)?.id || ''
    setF(initial ? { ...blank, ...initial, end_date: initial.end_date || '' } : { ...blank, account: acc, ...(preset || {}) })
  }
  if (!open && key !== null) setKey(null)
  const set = (n) => (e) => setF({ ...f, [n]: e.target.value })
  const submit = async (e) => {
    e.preventDefault(); const v = {}
    if (!(Number(f.amount) > 0)) v.amount = 'Enter an amount greater than zero.'
    if (!f.description.trim()) v.description = 'Describe this payment.'
    if (!f.account) v.account = 'Choose an account.'
    if (!f.category) v.category = 'Choose a category.'
    if (f.end_date && f.end_date < f.start_date) v.end_date = 'End date must be after the start date.'
    setErrs(v); if (Object.keys(v).length) return
    setBusy(true)
    const body = { type: f.type, amount: f.amount, account: f.account, category: f.category, description: f.description, frequency: f.frequency, start_date: f.start_date, end_date: f.end_date || null, is_subscription: f.type === 'expense' && f.is_subscription }
    try { initial ? await patch(`/recurring/${initial.id}/`, body) : await post('/recurring/', body); toast('Schedule saved'); onSaved(); onClose() }
    catch (ex) { const fe = fieldErrors(ex); setErrs(fe); if (!Object.keys(fe).length) toast(errorMessage(ex), 'error') } finally { setBusy(false) }
  }
  return (
    <Modal open={open} onClose={onClose} title={initial ? 'Edit recurring schedule' : 'New recurring transaction'} wide>
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2" noValidate>
        <SelectInput label="Type" value={f.type} onChange={(e) => setF({ ...f, type: e.target.value, category: '' })}><option value="expense">Expense</option><option value="income">Income</option></SelectInput>
        <TextInput label="Amount" type="number" step="0.01" min="0" value={f.amount} onChange={set('amount')} error={errs.amount} />
        <div className="sm:col-span-2"><TextInput label="Description" maxLength={200} value={f.description} onChange={set('description')} error={errs.description} placeholder="e.g. Netflix, Rent, Salary" /></div>
        <SelectInput label="Account" value={f.account} onChange={set('account')} error={errs.account}><option value="">Select…</option>{accounts.filter((a) => !a.is_archived || a.id === f.account).map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}</SelectInput>
        <SelectInput label="Category" value={f.category} onChange={set('category')} error={errs.category}><option value="">Select…</option>{categories.filter((c) => c.type === f.type).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</SelectInput>
        <SelectInput label="Repeats" value={f.frequency} onChange={set('frequency')}>{FREQ.map(([k2, l]) => <option key={k2} value={k2}>{l}</option>)}</SelectInput>
        <TextInput label="Start date" type="date" value={f.start_date} onChange={set('start_date')} error={errs.start_date} hint="Past dates create the missed occurrences once." />
        <TextInput label="End date (optional)" type="date" value={f.end_date} onChange={set('end_date')} error={errs.end_date} />
        {f.type === 'expense' && <label className="flex items-center gap-2 self-end text-sm"><input type="checkbox" checked={f.is_subscription} onChange={(e) => setF({ ...f, is_subscription: e.target.checked })} />Track as a subscription</label>}
        <div className="flex justify-end gap-2 sm:col-span-2"><button type="button" className="btn-ghost" onClick={onClose}>Cancel</button><button className="btn-primary" disabled={busy}>{busy && <Spinner className="h-4 w-4" />}Save</button></div>
      </form>
    </Modal>
  )
}

export default function Recurring() {
  const { money } = useAuth(); const toast = useToast()
  const [tab, setTab] = useState('schedules')
  const rec = useFetch('/recurring/'); const subs = useFetch('/subscriptions/'); const upcoming = useFetch('/recurring/upcoming/', { days: 30 })
  const accounts = useFetch('/accounts/'); const cats = useFetch('/categories/')
  const [edit, setEdit] = useState(undefined); const [preset, setPreset] = useState(null); const [deleting, setDeleting] = useState(null)
  const reload = () => { rec.reload(); subs.reload(); upcoming.reload() }
  const act = async (fn, msg) => { try { await fn(); toast(msg); reload() } catch (e) { toast(errorMessage(e), 'error') } }
  if (rec.error) return <ErrorState message={rec.error} onRetry={rec.reload} />
  if (!rec.data || !accounts.data || !cats.data) return <PageSpinner />
  const sd = subs.data
  const track = (s) => { setPreset({ description: s.description, amount: s.amount, category: s.category, account: s.account, is_subscription: true }); setEdit(null) }

  return (
    <div>
      <PageHeader title="Recurring & subscriptions" subtitle="Automatic transactions are generated once per due date; duplicates are impossible."
        actions={<><Tabs value={tab} onChange={setTab} tabs={[['schedules', 'Schedules'], ['subs', 'Subscriptions'], ['upcoming', 'Upcoming']]} /><button className="btn-primary" onClick={() => { setPreset(null); setEdit(null) }}><Plus className="h-4 w-4" />New</button></>} />

      {tab === 'schedules' && (rec.data.length === 0 ? <Card><EmptyState icon={Repeat} title="No recurring transactions" message="Add salary, rent, bills or subscriptions once and FinWise records them automatically." action={<button className="btn-primary" onClick={() => setEdit(null)}>Add schedule</button>} /></Card> : (
        <div className="grid gap-3 lg:grid-cols-2">
          {rec.data.map((r) => (
            <Card key={r.id}>
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0"><p className="truncate font-medium">{r.description}</p><p className="text-xs text-mute">{r.category_name} · {r.account_name} · {FREQ.find(([k]) => k === r.frequency)[1]}</p></div>
                <div className="text-right"><p className={`font-semibold tabular-nums ${r.type === 'income' ? 'text-ok' : ''}`}>{r.type === 'income' ? '+' : ''}{money(r.amount)}</p><div className="mt-1 flex justify-end gap-1">{r.is_subscription && <Badge tone="accent">subscription</Badge>}<Badge tone={r.is_active ? 'ok' : 'mute'}>{r.is_active ? 'Active' : r.next_run_date ? 'Paused' : 'Ended'}</Badge></div></div>
              </div>
              <p className="mt-2 text-xs text-mute">{r.next_run_date ? `Next: ${fmtDate(r.next_run_date)}` : 'No upcoming occurrences'}{r.last_generated ? ` · Last: ${fmtDate(r.last_generated)}` : ''}</p>
              <div className="mt-3 flex gap-1.5">
                {r.is_active ? <button className="btn-ghost px-2.5 py-1 text-xs" onClick={() => act(() => post(`/recurring/${r.id}/pause/`), 'Paused')}><Pause className="h-3.5 w-3.5" />Pause</button>
                  : r.next_run_date && <button className="btn-ghost px-2.5 py-1 text-xs" onClick={() => act(() => post(`/recurring/${r.id}/resume/`), 'Resumed (missed dates skipped)')}><Play className="h-3.5 w-3.5" />Resume</button>}
                <button className="btn-ghost px-2.5 py-1 text-xs" onClick={() => { setPreset(null); setEdit(r) }}><Edit3 className="h-3.5 w-3.5" />Edit</button>
                <button className="btn-danger px-2.5 py-1 text-xs" onClick={() => setDeleting(r)}><Trash2 className="h-3.5 w-3.5" /></button>
              </div>
            </Card>))}
        </div>))}

      {tab === 'subs' && sd && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3"><Stat label="Monthly cost" value={money(sd.monthly_total)} /><Stat label="Yearly cost" value={money(sd.yearly_total)} /><Stat label="Active subscriptions" value={sd.items.filter((i) => i.is_active).length} /></div>
          <Card title="Tracked subscriptions">
            {sd.items.length === 0 ? <p className="text-sm text-mute">Mark a recurring expense as a subscription to see it here.</p> : (
              <ul className="divide-y divide-line">{sd.items.map((i) => <li key={i.id} className="flex items-center justify-between gap-3 py-2.5 text-sm"><span className="min-w-0"><span className="block truncate font-medium">{i.description}</span><span className="text-xs text-mute">{i.frequency} · {i.next_run_date ? `next ${fmtDate(i.next_run_date)}` : 'inactive'}</span></span><span className="tabular-nums">{money(i.monthly_equivalent)}<span className="text-xs text-mute">/mo</span></span></li>)}</ul>)}
          </Card>
          <Card title="Detected recurring expenses you are not tracking yet">
            {sd.suggestions.length === 0 ? <p className="text-sm text-mute">Nothing detected. Expenses that repeat monthly for 3+ months will appear here.</p> : (
              <ul className="divide-y divide-line">{sd.suggestions.map((s, i) => <li key={i} className="flex items-center justify-between gap-3 py-2.5 text-sm"><span><span className="font-medium">{s.description}</span><span className="block text-xs text-mute">Seen in {s.months_seen} months · about {money(s.amount)}</span></span><button className="btn-ghost px-2.5 py-1 text-xs" onClick={() => track(s)}>Track</button></li>)}</ul>)}
          </Card>
        </div>)}

      {tab === 'upcoming' && (
        <Card title="Next 30 days">{!upcoming.data ? <Spinner /> : upcoming.data.length === 0 ? <p className="text-sm text-mute">No scheduled payments in the next 30 days.</p> : (
          <ul className="divide-y divide-line">{upcoming.data.map((u, i) => <li key={i} className="flex items-center justify-between py-2.5 text-sm"><span><span className="font-medium">{u.description}</span><span className="block text-xs text-mute">{fmtDate(u.date, { weekday: 'short', day: 'numeric', month: 'short' })} · {u.account}</span></span><span className={`tabular-nums ${u.type === 'income' ? 'text-ok' : ''}`}>{u.type === 'income' ? '+' : ''}{money(u.amount)}</span></li>)}</ul>)}
        </Card>)}

      <RecurringForm open={edit !== undefined || !!preset} onClose={() => { setEdit(undefined); setPreset(null) }} initial={edit || undefined} preset={preset} accounts={accounts.data} categories={cats.data} onSaved={reload} />
      <ConfirmDialog open={!!deleting} onClose={() => setDeleting(null)} message={`Delete the "${deleting?.description}" schedule? Transactions it already created are kept.`} onConfirm={async () => { const r = deleting; setDeleting(null); await act(() => del(`/recurring/${r.id}/`), 'Schedule deleted') }} />
    </div>
  )
}
