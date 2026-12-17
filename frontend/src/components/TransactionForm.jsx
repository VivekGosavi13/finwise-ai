import { useEffect, useRef, useState } from 'react'
import { del, errorMessage, fieldErrors, get, patch, post } from '../services/api'
import { ConfirmDialog, Modal, SelectInput, Spinner, TextArea, TextInput } from './ui'
import { PAYMENT_METHODS, todayISO } from '../utils/format'
import { useToast } from '../context/ToastContext'
import { useBlobUrl } from '../hooks/useApi'
import { Paperclip, Sparkles } from 'lucide-react'

const empty = () => ({ type: 'expense', amount: '', account: '', to_account: '', category: '', date: todayISO(), description: '', payment_method: 'card', notes: '' })

export function ReceiptPreview({ id }) {
  const { url, type, loading } = useBlobUrl(`/transactions/${id}/receipt/`)
  if (loading) return <Spinner />
  if (!url) return <p className="text-sm text-mute">Receipt could not be loaded.</p>
  return type === 'application/pdf'
    ? <a className="btn-ghost" href={url} target="_blank" rel="noreferrer"><Paperclip className="h-4 w-4" />Open PDF receipt</a>
    : <a href={url} target="_blank" rel="noreferrer"><img src={url} alt="Receipt" className="max-h-56 rounded-lg border border-line" /></a>
}

/** Create / edit transaction. `initial` = existing transaction (edit) or null (create). */
export default function TransactionForm({ open, onClose, initial, accounts, categories, onSaved }) {
  const toast = useToast()
  const [f, setF] = useState(empty())
  const [file, setFile] = useState(null)
  const [removeReceipt, setRemoveReceipt] = useState(false)
  const [errs, setErrs] = useState({})
  const [busy, setBusy] = useState(false)
  const [suggested, setSuggested] = useState(false)
  const fileRef = useRef(null)

  useEffect(() => {
    if (!open) return
    setErrs({}); setFile(null); setRemoveReceipt(false); setSuggested(false)
    if (initial) setF({ ...empty(), ...initial, account: initial.account, to_account: initial.to_account || '', category: initial.category || '', notes: initial.notes || '' })
    else setF({ ...empty(), account: accounts.find((a) => !a.is_archived)?.id || '' })
  }, [open, initial, accounts])

  const set = (k) => (e) => setF((s) => ({ ...s, [k]: e.target.value }))
  const cats = categories.filter((c) => c.type === f.type)
  const activeAccounts = accounts.filter((a) => !a.is_archived || a.id === initial?.account)

  const changeType = (e) => setF((s) => ({ ...s, type: e.target.value, category: '', to_account: '' }))

  const suggest = async () => {
    if (f.type === 'transfer' || f.category || !f.description.trim()) return
    try {
      const r = await get('/transactions/suggest-category/', { description: f.description, type: f.type })
      if (r.category) { setF((s) => ({ ...s, category: r.category })); setSuggested(true) }
    } catch { /* optional helper */ }
  }

  const validate = () => {
    const v = {}
    if (!(Number(f.amount) > 0)) v.amount = 'Enter an amount greater than zero.'
    if (!f.account) v.account = 'Choose an account.'
    if (f.type === 'transfer') {
      if (!f.to_account) v.to_account = 'Choose a destination account.'
      else if (String(f.to_account) === String(f.account)) v.to_account = 'Must differ from the source account.'
    } else if (!f.category) v.category = 'Choose a category.'
    if (!f.date) v.date = 'Pick a date.'
    return v
  }

  const submit = async (e) => {
    e.preventDefault()
    const v = validate(); setErrs(v); if (Object.keys(v).length) return
    setBusy(true)
    try {
      const body = new FormData()
      const payload = { type: f.type, amount: f.amount, account: f.account, date: f.date, description: f.description, payment_method: f.payment_method, notes: f.notes }
      if (f.type === 'transfer') payload.to_account = f.to_account; else payload.category = f.category
      Object.entries(payload).forEach(([k, val]) => body.append(k, val))
      if (file) body.append('receipt', file)
      if (removeReceipt) body.append('remove_receipt', 'true')
      const cfg = { headers: { 'Content-Type': 'multipart/form-data' } }
      if (initial) await patch(`/transactions/${initial.id}/`, body, cfg); else await post('/transactions/', body, cfg)
      toast(initial ? 'Transaction updated' : 'Transaction added')
      onSaved(); onClose()
    } catch (ex) { const fe = fieldErrors(ex); setErrs(fe); if (!Object.keys(fe).length || fe.detail) toast(errorMessage(ex), 'error') } finally { setBusy(false) }
  }

  return (
    <Modal open={open} onClose={onClose} title={initial ? 'Edit transaction' : 'Add transaction'} wide>
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2" noValidate>
        <div className="sm:col-span-2 inline-flex rounded-lg border border-line bg-surface2 p-0.5" role="radiogroup" aria-label="Type">
          {['expense', 'income', 'transfer'].map((t) => (
            <label key={t} className={`flex-1 cursor-pointer rounded-md px-3 py-1.5 text-center text-sm capitalize ${f.type === t ? 'bg-accent font-medium text-accent-fg' : 'text-mute'}`}>
              <input type="radio" className="sr-only" name="type" value={t} checked={f.type === t} onChange={changeType} />{t}
            </label>))}
        </div>
        <TextInput label="Amount" type="number" inputMode="decimal" step="0.01" min="0" value={f.amount} onChange={set('amount')} error={errs.amount} />
        <TextInput label="Date" type="date" value={f.date} onChange={set('date')} error={errs.date} />
        <SelectInput label={f.type === 'transfer' ? 'From account' : 'Account'} value={f.account} onChange={set('account')} error={errs.account}>
          <option value="">Select…</option>{activeAccounts.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
        </SelectInput>
        {f.type === 'transfer'
          ? <SelectInput label="To account" value={f.to_account} onChange={set('to_account')} error={errs.to_account}><option value="">Select…</option>{activeAccounts.filter((a) => String(a.id) !== String(f.account)).map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}</SelectInput>
          : <SelectInput label="Category" value={f.category} onChange={(e) => { setSuggested(false); set('category')(e) }} error={errs.category} hint={suggested ? 'Suggested from your description' : undefined}>
              <option value="">Select…</option>{cats.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </SelectInput>}
        <div className="sm:col-span-2">
          <TextInput label="Description" maxLength={200} value={f.description} onChange={set('description')} onBlur={suggest} error={errs.description} placeholder="e.g. Lunch at the cafe" />
          {f.type !== 'transfer' && !f.category && f.description && <button type="button" onClick={suggest} className="mt-1 inline-flex items-center gap-1 text-xs text-accent"><Sparkles className="h-3 w-3" />Suggest category</button>}
        </div>
        <SelectInput label="Payment method" value={f.payment_method} onChange={set('payment_method')}>{PAYMENT_METHODS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</SelectInput>
        <div>
          <label className="label" htmlFor="receipt">Receipt (optional)</label>
          <input id="receipt" ref={fileRef} type="file" accept=".pdf,.jpg,.jpeg,.png,.webp" className="input file:mr-3 file:rounded file:border-0 file:bg-accent file:px-2 file:py-1 file:text-xs file:text-accent-fg" onChange={(e) => setFile(e.target.files[0] || null)} />
          {errs.receipt && <p role="alert" className="mt-1 text-xs text-bad">{errs.receipt}</p>}
          {initial?.has_receipt && !file && (
            <div className="mt-2 space-y-1"><ReceiptPreview id={initial.id} /><label className="flex items-center gap-2 text-xs text-mute"><input type="checkbox" checked={removeReceipt} onChange={(e) => setRemoveReceipt(e.target.checked)} />Remove receipt</label></div>)}
        </div>
        <div className="sm:col-span-2"><TextArea label="Notes" value={f.notes} onChange={set('notes')} error={errs.notes} /></div>
        <div className="flex justify-end gap-2 sm:col-span-2">
          <button type="button" className="btn-ghost" onClick={onClose}>Cancel</button>
          <button type="submit" className="btn-primary" disabled={busy}>{busy && <Spinner className="h-4 w-4" />}{initial ? 'Save changes' : 'Add transaction'}</button>
        </div>
      </form>
    </Modal>
  )
}

export function DeleteTransaction({ txn, onClose, onDeleted }) {
  const toast = useToast()
  const [busy, setBusy] = useState(false)
  const go = async () => {
    setBusy(true)
    try { await del(`/transactions/${txn.id}/`); toast('Transaction deleted'); onDeleted() } catch (e) { toast(errorMessage(e), 'error') } finally { setBusy(false); onClose() }
  }
  return <ConfirmDialog open={!!txn} busy={busy} onClose={onClose} onConfirm={go} message="This transaction will be permanently deleted and balances will be recalculated." />
}
