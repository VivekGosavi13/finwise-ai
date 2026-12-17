import { useState } from 'react'
import { Edit3, MinusCircle, Plus, PlusCircle, Target, Trash2 } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { useFetch } from '../hooks/useApi'
import { del, errorMessage, fieldErrors, patch, post } from '../services/api'
import { Badge, Card, ConfirmDialog, EmptyState, ErrorState, Modal, PageHeader, PageSpinner, ProgressBar, SelectInput, Spinner, TextArea, TextInput } from '../components/ui'
import { ColorPicker } from './Accounts'
import { Icon } from '../utils/icons'
import { fmtDate, todayISO } from '../utils/format'

const GOAL_ICONS = ['target', 'laptop', 'car', 'plane', 'home', 'shield', 'graduation-cap', 'gift', 'wallet', 'bike']

function GoalForm({ open, onClose, initial, onSaved }) {
  const toast = useToast()
  const blank = { name: '', description: '', target_amount: '', target_date: '', icon: 'target', color: '#FFB627' }
  const [f, setF] = useState(blank); const [errs, setErrs] = useState({}); const [busy, setBusy] = useState(false); const [key, setKey] = useState(null)
  if (open && key !== (initial?.id ?? 'new')) { setKey(initial?.id ?? 'new'); setErrs({}); setF(initial ? { ...blank, ...initial, target_date: initial.target_date || '', description: initial.description || '' } : blank) }
  if (!open && key !== null) setKey(null)
  const submit = async (e) => {
    e.preventDefault()
    const v = {}
    if (!f.name.trim()) v.name = 'Give your goal a name.'
    if (!(Number(f.target_amount) > 0)) v.target_amount = 'Enter a target greater than zero.'
    setErrs(v); if (Object.keys(v).length) return
    setBusy(true)
    const body = { name: f.name, description: f.description, target_amount: f.target_amount, target_date: f.target_date || null, icon: f.icon, color: f.color }
    try { initial ? await patch(`/goals/${initial.id}/`, body) : await post('/goals/', body); toast('Goal saved'); onSaved(); onClose() }
    catch (ex) { const fe = fieldErrors(ex); setErrs(fe); if (!Object.keys(fe).length) toast(errorMessage(ex), 'error') } finally { setBusy(false) }
  }
  return (
    <Modal open={open} onClose={onClose} title={initial ? 'Edit goal' : 'New savings goal'}>
      <form onSubmit={submit} className="space-y-4" noValidate>
        <TextInput label="Goal name" maxLength={100} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} error={errs.name} placeholder="e.g. Emergency fund" />
        <div className="grid grid-cols-2 gap-3">
          <TextInput label="Target amount" type="number" step="0.01" min="0" value={f.target_amount} onChange={(e) => setF({ ...f, target_amount: e.target.value })} error={errs.target_amount} />
          <TextInput label="Target date (optional)" type="date" value={f.target_date} onChange={(e) => setF({ ...f, target_date: e.target.value })} error={errs.target_date} />
        </div>
        <TextArea label="Description" value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} />
        <div><span className="label">Icon</span><div className="flex flex-wrap gap-1.5">{GOAL_ICONS.map((n) => <button type="button" key={n} aria-label={n} aria-pressed={f.icon === n} onClick={() => setF({ ...f, icon: n })} className={`flex h-9 w-9 items-center justify-center rounded-lg border ${f.icon === n ? 'border-accent bg-accent/15 text-accent' : 'border-line text-mute'}`}><Icon name={n} /></button>)}</div></div>
        <ColorPicker value={f.color} onChange={(color) => setF({ ...f, color })} />
        <div className="flex justify-end gap-2"><button type="button" className="btn-ghost" onClick={onClose}>Cancel</button><button className="btn-primary" disabled={busy}>{busy && <Spinner className="h-4 w-4" />}Save goal</button></div>
      </form>
    </Modal>
  )
}

function ContributionModal({ goal, onClose, onChanged }) {
  const { money } = useAuth(); const toast = useToast()
  const list = useFetch(`/goals/${goal?.id}/contributions/`, undefined, { enabled: !!goal })
  const [f, setF] = useState({ kind: 'deposit', amount: '', date: todayISO(), note: '' }); const [errs, setErrs] = useState({}); const [busy, setBusy] = useState(false)
  const add = async (e) => {
    e.preventDefault()
    if (!(Number(f.amount) > 0)) return setErrs({ amount: 'Enter an amount greater than zero.' })
    setBusy(true); setErrs({})
    try { await post(`/goals/${goal.id}/contributions/`, f); toast(f.kind === 'deposit' ? 'Contribution added' : 'Withdrawal recorded'); setF({ ...f, amount: '', note: '' }); list.reload(); onChanged() }
    catch (ex) { const fe = fieldErrors(ex); setErrs(fe); if (!Object.keys(fe).length) toast(errorMessage(ex), 'error') } finally { setBusy(false) }
  }
  const remove = async (c) => { try { await del(`/goals/${goal.id}/contributions/${c.id}/`); toast('Entry removed'); list.reload(); onChanged() } catch (ex) { toast(errorMessage(ex), 'error') } }
  return (
    <Modal open={!!goal} onClose={onClose} title={goal ? `${goal.name} · contributions` : ''} wide>
      {goal && (
        <div className="space-y-4">
          <p className="text-xs text-mute">Contributions are allocations of money you have set aside. They do not create expenses or change account balances, so nothing is counted twice.</p>
          <form onSubmit={add} className="grid gap-3 sm:grid-cols-5" noValidate>
            <SelectInput label="Action" value={f.kind} onChange={(e) => setF({ ...f, kind: e.target.value })}><option value="deposit">Add</option><option value="withdrawal">Remove</option></SelectInput>
            <TextInput label="Amount" type="number" step="0.01" min="0" value={f.amount} onChange={(e) => setF({ ...f, amount: e.target.value })} error={errs.amount} />
            <TextInput label="Date" type="date" value={f.date} onChange={(e) => setF({ ...f, date: e.target.value })} error={errs.date} />
            <TextInput label="Note" maxLength={200} value={f.note} onChange={(e) => setF({ ...f, note: e.target.value })} />
            <div className="flex items-end"><button className="btn-primary w-full" disabled={busy}>{busy && <Spinner className="h-4 w-4" />}Save</button></div>
          </form>
          {!list.data ? <Spinner /> : list.data.length === 0 ? <p className="text-sm text-mute">No contributions yet.</p> : (
            <ul className="divide-y divide-line rounded-lg border border-line">
              {list.data.map((c) => (
                <li key={c.id} className="flex items-center gap-3 px-3 py-2 text-sm">
                  <span className={c.kind === 'deposit' ? 'text-ok' : 'text-bad'}>{c.kind === 'deposit' ? '+' : '−'}{money(c.amount)}</span>
                  <span className="flex-1 truncate text-mute">{c.note || (c.kind === 'deposit' ? 'Contribution' : 'Withdrawal')}</span>
                  <span className="text-xs text-mute">{fmtDate(c.date)}</span>
                  <button aria-label="Remove entry" className="text-mute hover:text-bad" onClick={() => remove(c)}><Trash2 className="h-4 w-4" /></button>
                </li>))}
            </ul>)}
        </div>)}
    </Modal>
  )
}

export default function Goals() {
  const { money } = useAuth(); const toast = useToast()
  const { data, error, reload } = useFetch('/goals/')
  const [edit, setEdit] = useState(undefined); const [deleting, setDeleting] = useState(null); const [contrib, setContrib] = useState(null)
  if (error) return <ErrorState message={error} onRetry={reload} />
  if (!data) return <PageSpinner />
  const openContrib = contrib ? data.find((g) => g.id === contrib.id) : null
  return (
    <div>
      <PageHeader title="Savings goals" subtitle="Plan, fund and track what matters to you" actions={<button className="btn-primary" onClick={() => setEdit(null)}><Plus className="h-4 w-4" />New goal</button>} />
      {data.length === 0 ? <Card><EmptyState icon={Target} title="No goals yet" message="Create a goal such as an emergency fund, a laptop or a vacation." action={<button className="btn-primary" onClick={() => setEdit(null)}>Create goal</button>} /></Card> : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {data.map((g) => { const p = g.progress; return (
            <Card key={g.id}>
              <div className="flex items-start gap-3">
                <span className="flex h-10 w-10 items-center justify-center rounded-lg" style={{ background: `${g.color}26`, color: g.color }}><Icon name={g.icon} className="h-5 w-5" /></span>
                <div className="min-w-0 flex-1"><p className="truncate font-medium">{g.name}</p><p className="text-xs text-mute">{g.target_date ? `Target ${fmtDate(g.target_date)}` : 'No target date'}</p></div>
                {p.is_completed ? <Badge tone="ok">Completed</Badge> : p.on_track === false ? <Badge tone="warn">Behind</Badge> : p.on_track ? <Badge tone="ok">On track</Badge> : null}
              </div>
              <div className="mt-4 flex items-end justify-between"><span className="text-2xl font-semibold tabular-nums">{money(p.current_amount)}</span><span className="text-xs text-mute">of {money(g.target_amount)}</span></div>
              <div className="mt-2"><ProgressBar value={p.percent} color={g.color} height="h-2.5" /></div>
              <dl className="mt-3 grid grid-cols-2 gap-2 text-xs">
                <div><dt className="text-mute">Remaining</dt><dd className="font-medium tabular-nums">{money(p.remaining_amount)}</dd></div>
                <div><dt className="text-mute">Progress</dt><dd className="font-medium">{p.percent}%</dd></div>
                <div><dt className="text-mute">Est. completion</dt><dd className="font-medium">{p.estimated_completion ? fmtDate(p.estimated_completion, { month: 'short', year: 'numeric' }) : 'Add contributions'}</dd></div>
                <div><dt className="text-mute">Needed / month</dt><dd className="font-medium tabular-nums">{p.required_monthly ? money(p.required_monthly) : '—'}</dd></div>
              </dl>
              <div className="mt-3 flex flex-wrap gap-1.5">
                <button className="btn-primary px-2.5 py-1 text-xs" onClick={() => setContrib(g)}><PlusCircle className="h-3.5 w-3.5" />Contribute</button>
                <button className="btn-ghost px-2.5 py-1 text-xs" onClick={() => setContrib(g)}><MinusCircle className="h-3.5 w-3.5" />History</button>
                <button className="btn-ghost px-2.5 py-1 text-xs" onClick={() => setEdit(g)}><Edit3 className="h-3.5 w-3.5" />Edit</button>
                <button className="btn-danger px-2.5 py-1 text-xs" onClick={() => setDeleting(g)}><Trash2 className="h-3.5 w-3.5" /></button>
              </div>
            </Card>) })}
        </div>)}
      <GoalForm open={edit !== undefined} onClose={() => setEdit(undefined)} initial={edit} onSaved={reload} />
      <ContributionModal goal={openContrib} onClose={() => setContrib(null)} onChanged={reload} />
      <ConfirmDialog open={!!deleting} onClose={() => setDeleting(null)} message={`Delete "${deleting?.name}" and its contribution history?`} onConfirm={async () => { const g = deleting; setDeleting(null); try { await del(`/goals/${g.id}/`); toast('Goal deleted'); reload() } catch (e) { toast(errorMessage(e), 'error') } }} />
    </div>
  )
}
