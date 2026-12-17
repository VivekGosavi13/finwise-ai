import { useState } from 'react'
import { ChevronLeft, ChevronRight, Copy, Lightbulb, Plus, Trash2, Wand2 } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { useFetch } from '../hooks/useApi'
import { del, errorMessage, fieldErrors, patch, post } from '../services/api'
import { Badge, Card, ConfirmDialog, EmptyState, ErrorState, Modal, PageHeader, PageSpinner, ProgressBar, SelectInput, Spinner, TextInput } from '../components/ui'
import { CategoryBadge } from '../utils/icons'
import { monthISO, monthLabel, pctText, shiftMonth } from '../utils/format'

function BudgetForm({ open, onClose, month, categories, existing, onSaved, editing }) {
  const toast = useToast()
  const [f, setF] = useState({ category: '', amount: '' }); const [errs, setErrs] = useState({}); const [busy, setBusy] = useState(false); const [key, setKey] = useState(null)
  if (open && key !== (editing?.id ?? 'new')) { setKey(editing?.id ?? 'new'); setErrs({}); setF(editing ? { category: editing.category ?? '', amount: editing.amount } : { category: '', amount: '' }) }
  if (!open && key !== null) setKey(null)
  const used = new Set(existing.map((b) => String(b.category ?? 'overall')))
  const submit = async (e) => {
    e.preventDefault()
    if (!(Number(f.amount) > 0)) return setErrs({ amount: 'Enter an amount greater than zero.' })
    setBusy(true)
    try {
      if (editing) await patch(`/budgets/${editing.id}/`, { amount: f.amount })
      else await post('/budgets/', { month: `${month}-01`, category: f.category || null, amount: f.amount })
      toast('Budget saved'); onSaved(); onClose()
    } catch (ex) { const fe = fieldErrors(ex); setErrs(fe); if (!Object.keys(fe).length) toast(errorMessage(ex), 'error') } finally { setBusy(false) }
  }
  return (
    <Modal open={open} onClose={onClose} title={editing ? 'Edit budget' : `New budget · ${monthLabel(month)}`}>
      <form onSubmit={submit} className="space-y-4" noValidate>
        {!editing && <SelectInput label="Applies to" value={f.category} onChange={(e) => setF({ ...f, category: e.target.value })} error={errs.category}>
          <option value="" disabled={used.has('overall')}>Overall monthly limit</option>
          {categories.filter((c) => c.type === 'expense' && !used.has(String(c.id))).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</SelectInput>}
        <TextInput label="Monthly limit" type="number" step="0.01" min="0" value={f.amount} onChange={(e) => setF({ ...f, amount: e.target.value })} error={errs.amount || errs.non_field_errors} />
        <div className="flex justify-end gap-2"><button type="button" className="btn-ghost" onClick={onClose}>Cancel</button><button className="btn-primary" disabled={busy}>{busy && <Spinner className="h-4 w-4" />}Save</button></div>
      </form>
    </Modal>
  )
}

export default function Budgets() {
  const { money } = useAuth()
  const toast = useToast()
  const [month, setMonth] = useState(monthISO())
  const status = useFetch('/budgets/status/', { month })
  const recs = useFetch('/budgets/recommendations/', { month })
  const cats = useFetch('/categories/', { type: 'expense' })
  const [edit, setEdit] = useState(undefined); const [deleting, setDeleting] = useState(null); const [applying, setApplying] = useState(false)
  const reload = () => { status.reload(); recs.reload() }

  if (status.error) return <ErrorState message={status.error} onRetry={status.reload} />
  if (!status.data || !cats.data) return <PageSpinner />
  const s = status.data
  const all = [s.overall && { ...s.overall, category_name: 'Overall monthly limit', category: null, category_icon: 'wallet', category_color: '#FFB627' }, ...s.categories].filter(Boolean)
  const toneOf = (st) => (st === 'exceeded' ? 'bad' : st === 'warning' ? 'warn' : 'ok')
  const apply = async () => {
    setApplying(true)
    try {
      const items = recs.data.items.map((i) => ({ category: i.category, amount: i.suggested })).filter((i) => i.category)
      if (recs.data.overall) items.push({ category: null, amount: recs.data.overall.suggested })
      await post('/budgets/bulk/', { month, items }); toast('Recommended budgets applied'); reload()
    } catch (e) { toast(errorMessage(e), 'error') } finally { setApplying(false) }
  }
  const copyPrev = async () => { try { const r = await post('/budgets/copy-previous/', { month }); toast(`Copied ${r.created} budget(s) from last month`); reload() } catch (e) { toast(errorMessage(e), 'error') } }
  const existing = all.map((b) => ({ category: b.category }))

  return (
    <div>
      <PageHeader title="Budgets" subtitle="Set monthly limits and track how much you have used"
        actions={<>
          <div className="flex items-center gap-1"><button className="btn-ghost px-2" aria-label="Previous month" onClick={() => setMonth(shiftMonth(month, -1))}><ChevronLeft className="h-4 w-4" /></button><span className="min-w-36 text-center text-sm font-medium">{monthLabel(month)}</span><button className="btn-ghost px-2" aria-label="Next month" onClick={() => setMonth(shiftMonth(month, 1))}><ChevronRight className="h-4 w-4" /></button></div>
          <button className="btn-ghost" onClick={copyPrev}><Copy className="h-4 w-4" />Copy last month</button>
          <button className="btn-primary" onClick={() => setEdit(null)}><Plus className="h-4 w-4" />New budget</button>
        </>} />
      <div className="grid gap-4 lg:grid-cols-3">
        <div className="space-y-3 lg:col-span-2">
          {all.length === 0 ? <Card><EmptyState title="No budgets for this month" message="Create an overall limit and category limits, or apply the recommendations from your history." action={<button className="btn-primary" onClick={() => setEdit(null)}>Create budget</button>} /></Card> : all.map((b) => (
            <Card key={b.id}>
              <div className="flex items-center gap-3">
                <CategoryBadge icon={b.category_icon} color={b.category_color} />
                <div className="min-w-0 flex-1"><p className="font-medium">{b.category_name}</p><p className="text-xs text-mute">{money(b.spent)} of {money(b.amount)} · last month {money(b.previous_spent)}</p></div>
                <Badge tone={toneOf(b.status)}>{b.status === 'exceeded' ? 'Over budget' : b.status === 'warning' ? 'Near limit' : 'On track'}</Badge>
                <button className="btn-ghost px-2 py-1 text-xs" onClick={() => setEdit(b)}>Edit</button>
                <button className="rounded p-1.5 text-mute hover:text-bad" aria-label={`Delete ${b.category_name} budget`} onClick={() => setDeleting(b)}><Trash2 className="h-4 w-4" /></button>
              </div>
              <div className="mt-3"><ProgressBar value={b.percent} status={b.status} height="h-2.5" /></div>
              <div className="mt-1.5 flex justify-between text-xs"><span className="text-mute">{pctText(b.percent)} used</span><span className={Number(b.remaining) < 0 ? 'text-bad' : 'text-mute'}>{Number(b.remaining) < 0 ? `${money(Math.abs(b.remaining))} over` : `${money(b.remaining)} left`}</span></div>
            </Card>))}
          {s.unbudgeted.length > 0 && <Card title="Spending without a budget"><ul className="space-y-1.5 text-sm">{s.unbudgeted.map((u) => <li key={u.category ?? 'x'} className="flex justify-between"><span>{u.category_name}</span><span className="tabular-nums text-mute">{money(u.spent)}</span></li>)}</ul></Card>}
        </div>
        <div className="space-y-4">
          <Card title="This month vs last month">
            <p className="text-2xl font-semibold tabular-nums">{money(s.total_spent)}</p>
            <p className="text-xs text-mute">Last month: {money(s.previous_total_spent)}</p>
          </Card>
          <Card title="Recommendations" action={<Lightbulb className="h-4 w-4 text-accent" />}>
            {!recs.data || recs.data.items.length === 0 ? <p className="text-sm text-mute">Recommendations appear after at least one previous month of expenses.</p> : (
              <>
                <p className="mb-2 text-xs text-mute">Based on your average over the last {recs.data.basis_months} month(s), trimmed by 5%.</p>
                <ul className="space-y-1.5 text-sm">
                  {recs.data.overall && <li className="flex justify-between font-medium"><span>Overall</span><span className="tabular-nums">{money(recs.data.overall.suggested)}</span></li>}
                  {recs.data.items.slice(0, 8).map((i) => <li key={i.category} className="flex justify-between"><span>{i.category_name} <span className="text-xs text-mute">(avg {money(i.average_monthly)})</span></span><span className="tabular-nums">{money(i.suggested)}</span></li>)}
                </ul>
                <button className="btn-primary mt-3 w-full" disabled={applying} onClick={apply}>{applying ? <Spinner className="h-4 w-4" /> : <Wand2 className="h-4 w-4" />}Apply recommendations</button>
              </>)}
          </Card>
        </div>
      </div>
      <BudgetForm open={edit !== undefined} onClose={() => setEdit(undefined)} month={month} categories={cats.data} existing={existing} editing={edit} onSaved={reload} />
      <ConfirmDialog open={!!deleting} onClose={() => setDeleting(null)} message={`Delete the ${deleting?.category_name} budget for ${monthLabel(month)}?`} onConfirm={async () => { const b = deleting; setDeleting(null); try { await del(`/budgets/${b.id}/`); toast('Budget deleted'); reload() } catch (e) { toast(errorMessage(e), 'error') } }} />
    </div>
  )
}
