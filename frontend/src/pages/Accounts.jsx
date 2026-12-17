import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Archive, ArchiveRestore, Edit3, Plus, Trash2, Wallet } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { useFetch } from '../hooks/useApi'
import { del, errorMessage, fieldErrors, patch, post } from '../services/api'
import { Badge, Card, ConfirmDialog, EmptyState, ErrorState, Modal, PageHeader, PageSpinner, SelectInput, Spinner, TextInput } from '../components/ui'
import { ACCOUNT_TYPES, PALETTE } from '../utils/format'

export function ColorPicker({ value, onChange }) {
  return (
    <div><span className="label">Colour</span>
      <div className="flex flex-wrap gap-2">{PALETTE.map((c) => <button type="button" key={c} aria-label={`Colour ${c}`} aria-pressed={value === c} onClick={() => onChange(c)} className={`h-7 w-7 rounded-full border-2 ${value === c ? 'border-ink' : 'border-transparent'}`} style={{ background: c }} />)}</div>
    </div>
  )
}

function AccountForm({ open, onClose, initial, onSaved }) {
  const toast = useToast()
  const [f, setF] = useState({ name: '', type: 'current', opening_balance: '0', color: '#FFB627' })
  const [errs, setErrs] = useState({}); const [busy, setBusy] = useState(false)
  const [key, setKey] = useState(null)
  if (open && key !== (initial?.id ?? 'new')) { setKey(initial?.id ?? 'new'); setErrs({}); setF(initial ? { name: initial.name, type: initial.type, opening_balance: initial.opening_balance, color: initial.color } : { name: '', type: 'current', opening_balance: '0', color: '#FFB627' }) }
  if (!open && key !== null) setKey(null)
  const submit = async (e) => {
    e.preventDefault()
    if (!f.name.trim()) return setErrs({ name: 'Give the account a name.' })
    if (f.opening_balance === '' || Number.isNaN(Number(f.opening_balance))) return setErrs({ opening_balance: 'Enter a number.' })
    setBusy(true)
    try { initial ? await patch(`/accounts/${initial.id}/`, f) : await post('/accounts/', f); toast(initial ? 'Account updated' : 'Account created'); onSaved(); onClose() }
    catch (ex) { const fe = fieldErrors(ex); setErrs(fe); if (!Object.keys(fe).length) toast(errorMessage(ex), 'error') } finally { setBusy(false) }
  }
  return (
    <Modal open={open} onClose={onClose} title={initial ? 'Edit account' : 'New account'}>
      <form onSubmit={submit} className="space-y-4" noValidate>
        <TextInput label="Name" value={f.name} maxLength={80} onChange={(e) => setF({ ...f, name: e.target.value })} error={errs.name} />
        <SelectInput label="Type" value={f.type} onChange={(e) => setF({ ...f, type: e.target.value })}>{ACCOUNT_TYPES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</SelectInput>
        <TextInput label="Opening balance" type="number" step="0.01" value={f.opening_balance} onChange={(e) => setF({ ...f, opening_balance: e.target.value })} error={errs.opening_balance} hint={f.type === 'credit_card' ? 'Use a negative number if you already owe money on the card.' : 'Balance before any transactions you record.'} />
        <ColorPicker value={f.color} onChange={(color) => setF({ ...f, color })} />
        <div className="flex justify-end gap-2"><button type="button" className="btn-ghost" onClick={onClose}>Cancel</button><button className="btn-primary" disabled={busy}>{busy && <Spinner className="h-4 w-4" />}Save</button></div>
      </form>
    </Modal>
  )
}

export default function Accounts() {
  const { money } = useAuth()
  const toast = useToast()
  const { data, error, reload } = useFetch('/accounts/')
  const [edit, setEdit] = useState(undefined)
  const [deleting, setDeleting] = useState(null)
  const [showArchived, setShowArchived] = useState(false)

  const act = async (fn, msg) => { try { await fn(); toast(msg); reload() } catch (e) { toast(errorMessage(e), 'error') } }
  if (error) return <ErrorState message={error} onRetry={reload} />
  if (!data) return <PageSpinner />
  const active = data.filter((a) => !a.is_archived); const archived = data.filter((a) => a.is_archived)
  const total = active.reduce((s, a) => s + Number(a.balance), 0)
  const Row = ({ a }) => (
    <Card className={a.is_archived ? 'opacity-70' : ''}>
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-3"><span className="flex h-10 w-10 items-center justify-center rounded-lg" style={{ background: `${a.color}26`, color: a.color }}><Wallet className="h-5 w-5" /></span>
          <div><p className="font-medium">{a.name}</p><p className="text-xs text-mute">{ACCOUNT_TYPES.find(([k]) => k === a.type)?.[1]}</p></div></div>
        {a.is_archived && <Badge>Archived</Badge>}
      </div>
      <p className={`mt-3 text-2xl font-semibold tabular-nums ${Number(a.balance) < 0 ? 'text-bad' : ''}`}>{money(a.balance)}</p>
      <p className="text-xs text-mute">Opening balance {money(a.opening_balance)}</p>
      <div className="mt-3 flex flex-wrap gap-1.5">
        <Link to={`/transactions?account=${a.id}`} className="btn-ghost px-2.5 py-1 text-xs">Transactions</Link>
        <button className="btn-ghost px-2.5 py-1 text-xs" onClick={() => setEdit(a)}><Edit3 className="h-3.5 w-3.5" />Edit</button>
        {a.is_archived
          ? <button className="btn-ghost px-2.5 py-1 text-xs" onClick={() => act(() => post(`/accounts/${a.id}/unarchive/`), 'Account restored')}><ArchiveRestore className="h-3.5 w-3.5" />Restore</button>
          : <button className="btn-ghost px-2.5 py-1 text-xs" onClick={() => act(() => post(`/accounts/${a.id}/archive/`), 'Account archived')}><Archive className="h-3.5 w-3.5" />Archive</button>}
        <button className="btn-danger px-2.5 py-1 text-xs" onClick={() => setDeleting(a)}><Trash2 className="h-3.5 w-3.5" />Delete</button>
      </div>
    </Card>)
  return (
    <div>
      <PageHeader title="Accounts" subtitle={`Net balance across active accounts: ${money(total)}`} actions={<button className="btn-primary" onClick={() => setEdit(null)}><Plus className="h-4 w-4" />New account</button>} />
      {active.length === 0 ? <Card><EmptyState icon={Wallet} title="No accounts yet" message="Add Cash, a bank account, a wallet or a credit card to start recording transactions." action={<button className="btn-primary" onClick={() => setEdit(null)}>Add account</button>} /></Card>
        : <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">{active.map((a) => <Row key={a.id} a={a} />)}</div>}
      {archived.length > 0 && <div className="mt-6"><button className="text-sm text-accent" onClick={() => setShowArchived((s) => !s)}>{showArchived ? 'Hide' : 'Show'} archived accounts ({archived.length})</button>
        {showArchived && <div className="mt-3 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">{archived.map((a) => <Row key={a.id} a={a} />)}</div>}</div>}
      <AccountForm open={edit !== undefined} onClose={() => setEdit(undefined)} initial={edit} onSaved={reload} />
      <ConfirmDialog open={!!deleting} onClose={() => setDeleting(null)} message={`Delete "${deleting?.name}"? Accounts with transactions can only be archived.`} onConfirm={async () => { const a = deleting; setDeleting(null); await act(() => del(`/accounts/${a.id}/`), 'Account deleted') }} />
    </div>
  )
}
