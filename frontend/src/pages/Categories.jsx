import { useState } from 'react'
import { Edit3, Plus, Trash2 } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { useFetch } from '../hooks/useApi'
import { del, errorMessage, fieldErrors, get, patch, post } from '../services/api'
import { Badge, Card, ErrorState, Modal, PageHeader, PageSpinner, SelectInput, Spinner, Tabs, TextInput, ConfirmDialog } from '../components/ui'
import { ColorPicker } from './Accounts'
import { CategoryBadge, Icon, ICON_NAMES } from '../utils/icons'
import { monthISO } from '../utils/format'

function CategoryForm({ open, onClose, initial, type, onSaved }) {
  const toast = useToast()
  const [f, setF] = useState({ name: '', icon: 'tag', color: '#FFB627' })
  const [errs, setErrs] = useState({}); const [busy, setBusy] = useState(false); const [key, setKey] = useState(null)
  if (open && key !== (initial?.id ?? 'new')) { setKey(initial?.id ?? 'new'); setErrs({}); setF(initial ? { name: initial.name, icon: initial.icon, color: initial.color } : { name: '', icon: 'tag', color: '#FFB627' }) }
  if (!open && key !== null) setKey(null)
  const submit = async (e) => {
    e.preventDefault()
    if (!f.name.trim()) return setErrs({ name: 'Enter a name.' })
    setBusy(true)
    try { initial ? await patch(`/categories/${initial.id}/`, f) : await post('/categories/', { ...f, type }); toast('Category saved'); onSaved(); onClose() }
    catch (ex) { const fe = fieldErrors(ex); setErrs(fe); if (!Object.keys(fe).length) toast(errorMessage(ex), 'error') } finally { setBusy(false) }
  }
  return (
    <Modal open={open} onClose={onClose} title={initial ? 'Edit category' : `New ${type} category`}>
      <form onSubmit={submit} className="space-y-4" noValidate>
        <TextInput label="Name" maxLength={60} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} error={errs.name} />
        <div><span className="label">Icon</span><div className="grid grid-cols-8 gap-1.5">{ICON_NAMES.map((n) => <button type="button" key={n} aria-label={n} aria-pressed={f.icon === n} onClick={() => setF({ ...f, icon: n })} className={`flex h-9 items-center justify-center rounded-lg border ${f.icon === n ? 'border-accent bg-accent/15 text-accent' : 'border-line text-mute'}`}><Icon name={n} /></button>)}</div></div>
        <ColorPicker value={f.color} onChange={(color) => setF({ ...f, color })} />
        <div className="flex justify-end gap-2"><button type="button" className="btn-ghost" onClick={onClose}>Cancel</button><button className="btn-primary" disabled={busy}>{busy && <Spinner className="h-4 w-4" />}Save</button></div>
      </form>
    </Modal>
  )
}

export default function Categories() {
  const { money } = useAuth()
  const toast = useToast()
  const [type, setType] = useState('expense')
  const { data, error, reload } = useFetch('/categories/')
  const month = monthISO()
  const spend = useFetch('/dashboard/analytics/', { period: 'month' })
  const [edit, setEdit] = useState(undefined)
  const [deleting, setDeleting] = useState(null)
  const [target, setTarget] = useState('')
  const [busy, setBusy] = useState(false)

  if (error) return <ErrorState message={error} onRetry={reload} />
  if (!data) return <PageSpinner />
  const list = data.filter((c) => c.type === type)
  const spent = Object.fromEntries((spend.data?.categories || []).map((c) => [c.category, c.total]))

  const remove = async () => {
    setBusy(true)
    try {
      await del(`/categories/${deleting.id}/`, target ? { params: { reassign_to: target } } : undefined)
      toast('Category deleted'); setDeleting(null); setTarget(''); reload()
    } catch (e) {
      if (e.response?.status === 409 && e.response.data?.error?.code === 'in_use') { setTarget(list.find((c) => c.id !== deleting.id && c.name === 'Other')?.id || '') ; toast(e.response.data.error.message, 'error') }
      else { toast(errorMessage(e), 'error'); setDeleting(null) }
    } finally { setBusy(false) }
  }
  return (
    <div>
      <PageHeader title="Categories" subtitle="Organise income and spending. Spending shown is for the current month." actions={<><Tabs value={type} onChange={setType} tabs={[['expense', 'Expense'], ['income', 'Income']]} /><button className="btn-primary" onClick={() => setEdit(null)}><Plus className="h-4 w-4" />New</button></>} />
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {list.map((c) => (
          <Card key={c.id}>
            <div className="flex items-center gap-3">
              <CategoryBadge icon={c.icon} color={c.color} size="h-10 w-10" />
              <div className="min-w-0 flex-1"><p className="truncate font-medium">{c.name} {c.is_default && <Badge>default</Badge>}</p><p className="text-xs text-mute">{c.transaction_count} transaction(s){type === 'expense' && spent[c.id] ? ` · ${money(spent[c.id])} this month` : ''}</p></div>
              <button className="rounded p-1.5 text-mute hover:bg-surface2 hover:text-ink" aria-label={`Edit ${c.name}`} onClick={() => setEdit(c)}><Edit3 className="h-4 w-4" /></button>
              {!c.is_default && <button className="rounded p-1.5 text-mute hover:bg-bad/10 hover:text-bad" aria-label={`Delete ${c.name}`} onClick={() => { setTarget(''); setDeleting(c) }}><Trash2 className="h-4 w-4" /></button>}
            </div>
          </Card>))}
      </div>
      <CategoryForm open={edit !== undefined} onClose={() => setEdit(undefined)} initial={edit} type={type} onSaved={reload} />
      <Modal open={!!deleting} onClose={() => setDeleting(null)} title={`Delete "${deleting?.name}"`} footer={<><button className="btn-ghost" onClick={() => setDeleting(null)}>Cancel</button><button className="btn-danger" disabled={busy} onClick={remove}>{busy && <Spinner className="h-4 w-4" />}Delete</button></>}>
        <p className="mb-3 text-sm">{deleting?.transaction_count ? `${deleting.transaction_count} transaction(s) use this category. Choose where to move them:` : 'This category is not used by any transactions.'}</p>
        {deleting?.transaction_count > 0 && <SelectInput label="Move to" value={target} onChange={(e) => setTarget(e.target.value)}><option value="">Select…</option>{list.filter((c) => c.id !== deleting.id).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</SelectInput>}
      </Modal>
    </div>
  )
}
