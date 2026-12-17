import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { ArrowDownUp, ChevronDown, Download, Edit3, Filter, Plus, Search, Trash2, Upload } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { useDebounced, useFetch } from '../hooks/useApi'
import { downloadFile, errorMessage, post } from '../services/api'
import { Badge, Card, EmptyState, ErrorState, Modal, PageHeader, Pagination, PageSpinner, SelectInput, Spinner } from '../components/ui'
import TransactionForm, { DeleteTransaction, ReceiptPreview } from '../components/TransactionForm'
import { CategoryBadge } from '../utils/icons'
import { fmtDate, PAYMENT_METHODS } from '../utils/format'

const ORDERS = [['-date', 'Newest first'], ['date', 'Oldest first'], ['-amount', 'Amount: high to low'], ['amount', 'Amount: low to high']]

function ImportModal({ open, onClose, accounts, onDone }) {
  const toast = useToast()
  const [file, setFile] = useState(null)
  const [account, setAccount] = useState('')
  const [preview, setPreview] = useState(null)
  const [busy, setBusy] = useState(false)
  useEffect(() => { if (open) { setFile(null); setPreview(null); setAccount(accounts.find((a) => !a.is_archived)?.id || '') } }, [open, accounts])

  const send = async (dry) => {
    if (!file) return toast('Choose a CSV file first.', 'error')
    setBusy(true)
    try {
      const body = new FormData(); body.append('file', file); body.append('account', account); body.append('dry_run', dry ? 'true' : 'false')
      const r = await post('/transactions/import/', body, { headers: { 'Content-Type': 'multipart/form-data' } })
      if (dry) setPreview(r); else { toast(`Imported ${r.created} transaction(s); skipped ${r.duplicates} duplicate(s).`); onDone(); onClose() }
    } catch (e) { toast(errorMessage(e), 'error') } finally { setBusy(false) }
  }
  return (
    <Modal open={open} onClose={onClose} title="Import transactions from CSV" wide>
      <div className="space-y-4 text-sm">
        <p className="text-mute">Required columns: <code>date</code>, <code>amount</code>. Optional: <code>description</code>, <code>type</code> (income/expense), <code>category</code>, <code>account</code>, <code>payment_method</code>, <code>notes</code>. Without a <code>type</code> column, negative amounts are expenses and positive amounts are income. Rows already in your data are skipped.</p>
        <SelectInput label="Default account" value={account} onChange={(e) => setAccount(e.target.value)}>{accounts.filter((a) => !a.is_archived).map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}</SelectInput>
        <div><label className="label" htmlFor="csvf">CSV file (max 2 MB)</label><input id="csvf" type="file" accept=".csv,text/csv" className="input" onChange={(e) => { setFile(e.target.files[0] || null); setPreview(null) }} /></div>
        {preview && (
          <div className="rounded-lg border border-line p-3">
            <p><b>{preview.created}</b> new · <b>{preview.duplicates}</b> duplicates skipped · <b className={preview.error_count ? 'text-bad' : ''}>{preview.error_count}</b> errors · {preview.auto_categorized} auto-categorised</p>
            {preview.preview.length > 0 && <ul className="mt-2 space-y-1 text-xs text-mute">{preview.preview.map((p, i) => <li key={i}>{p.date} · {p.description || '(no description)'} · {p.type} {p.amount} · {p.category}</li>)}</ul>}
            {preview.errors.length > 0 && <ul className="mt-2 space-y-1 text-xs text-bad">{preview.errors.slice(0, 8).map((e, i) => <li key={i}>Row {e.row}: {e.error}</li>)}</ul>}
          </div>)}
        <div className="flex justify-end gap-2">
          <button className="btn-ghost" onClick={onClose}>Cancel</button>
          <button className="btn-ghost" disabled={busy || !file} onClick={() => send(true)}>{busy && <Spinner className="h-4 w-4" />}Preview</button>
          <button className="btn-primary" disabled={busy || !file || (preview && preview.created === 0)} onClick={() => send(false)}>Import</button>
        </div>
      </div>
    </Modal>
  )
}

export default function Transactions() {
  const { money } = useAuth()
  const toast = useToast()
  const [sp, setSp] = useSearchParams()
  const [page, setPage] = useState(1)
  const [filters, setFilters] = useState({ search: '', type: '', category: '', account: sp.get('account') || '', date_from: '', date_to: '', ordering: '-date' })
  const [showFilters, setShowFilters] = useState(!!sp.get('account'))
  const [formOpen, setFormOpen] = useState(sp.get('new') === '1')
  const [editing, setEditing] = useState(null)
  const [deleting, setDeleting] = useState(null)
  const [viewing, setViewing] = useState(null)
  const [importOpen, setImportOpen] = useState(false)
  const search = useDebounced(filters.search)

  const accounts = useFetch('/accounts/')
  const categories = useFetch('/categories/')
  const params = { page, page_size: 15, ...Object.fromEntries(Object.entries({ ...filters, search }).filter(([, v]) => v !== '')) }
  const list = useFetch('/transactions/', params)
  const summary = useFetch('/transactions/summary/', { ...params, page: undefined, page_size: undefined, ordering: undefined })

  useEffect(() => { setPage(1) }, [search, filters.type, filters.category, filters.account, filters.date_from, filters.date_to, filters.ordering])
  useEffect(() => { if (sp.get('new')) { sp.delete('new'); setSp(sp, { replace: true }) } }, []) // eslint-disable-line
  const refresh = () => { list.reload(); summary.reload(); accounts.reload() }
  const setF = (k) => (e) => setFilters((s) => ({ ...s, [k]: e.target.value }))
  const activeFilters = ['type', 'category', 'account', 'date_from', 'date_to'].filter((k) => filters[k]).length

  const exportCsv = async () => {
    try { await downloadFile('/reports/export/', { file_format: 'csv', scope: 'transactions' }, 'finwise-transactions.csv') } catch (e) { toast(errorMessage(e), 'error') }
  }

  if (!accounts.data || !categories.data) return accounts.error ? <ErrorState message={accounts.error} onRetry={accounts.reload} /> : <PageSpinner />
  const noAccounts = accounts.data.filter((a) => !a.is_archived).length === 0

  return (
    <div>
      <PageHeader title="Transactions" subtitle="Income, expenses and transfers across your accounts"
        actions={<>
          <button className="btn-ghost" onClick={() => setImportOpen(true)} disabled={noAccounts}><Upload className="h-4 w-4" />Import CSV</button>
          <button className="btn-ghost" onClick={exportCsv}><Download className="h-4 w-4" />Export</button>
          <button className="btn-primary" onClick={() => { setEditing(null); setFormOpen(true) }} disabled={noAccounts}><Plus className="h-4 w-4" />Add</button>
        </>} />
      {noAccounts && <Card className="mb-4"><EmptyState title="Create an account first" message="Transactions belong to an account such as Cash or a bank account." action={<a href="/accounts" className="btn-primary">Go to accounts</a>} /></Card>}

      <Card pad={false} className="mb-4">
        <div className="flex flex-wrap items-center gap-2 p-3">
          <div className="relative min-w-48 flex-1"><Search className="absolute left-3 top-2.5 h-4 w-4 text-mute" /><input aria-label="Search transactions" className="input pl-9" placeholder="Search description, notes, category…" value={filters.search} onChange={setF('search')} /></div>
          <div className="flex items-center gap-1.5"><ArrowDownUp className="h-4 w-4 text-mute" /><select aria-label="Sort" className="input w-auto" value={filters.ordering} onChange={setF('ordering')}>{ORDERS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></div>
          <button className="btn-ghost" onClick={() => setShowFilters((s) => !s)} aria-expanded={showFilters}><Filter className="h-4 w-4" />Filters{activeFilters > 0 && <Badge tone="accent">{activeFilters}</Badge>}<ChevronDown className={`h-4 w-4 transition ${showFilters ? 'rotate-180' : ''}`} /></button>
        </div>
        {showFilters && (
          <div className="grid gap-3 border-t border-line p-3 sm:grid-cols-2 lg:grid-cols-5">
            <SelectInput label="Type" value={filters.type} onChange={setF('type')}><option value="">All</option><option value="income">Income</option><option value="expense">Expense</option><option value="transfer">Transfer</option></SelectInput>
            <SelectInput label="Category" value={filters.category} onChange={setF('category')}><option value="">All</option>{categories.data.map((c) => <option key={c.id} value={c.id}>{c.name} ({c.type})</option>)}</SelectInput>
            <SelectInput label="Account" value={filters.account} onChange={setF('account')}><option value="">All</option>{accounts.data.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}</SelectInput>
            <div><label className="label" htmlFor="df">From</label><input id="df" type="date" className="input" value={filters.date_from} onChange={setF('date_from')} /></div>
            <div><label className="label" htmlFor="dt">To</label><input id="dt" type="date" className="input" value={filters.date_to} onChange={setF('date_to')} /></div>
            <div className="sm:col-span-2 lg:col-span-5"><button className="text-xs text-accent" onClick={() => setFilters({ search: '', type: '', category: '', account: '', date_from: '', date_to: '', ordering: '-date' })}>Clear all filters</button></div>
          </div>)}
        {summary.data && <div className="flex flex-wrap gap-x-6 gap-y-1 border-t border-line px-4 py-2 text-xs text-mute"><span>{summary.data.count} matching</span><span>Income <b className="text-ok">{money(summary.data.income)}</b></span><span>Expenses <b className="text-bad">{money(summary.data.expense)}</b></span><span>Net <b className="text-ink">{money(summary.data.net)}</b></span></div>}
      </Card>

      {list.error ? <ErrorState message={list.error} onRetry={list.reload} /> : !list.data ? <PageSpinner /> : (
        <Card pad={false}>
          {list.data.results.length === 0 ? <EmptyState title="No transactions found" message={activeFilters || filters.search ? 'Try changing or clearing your filters.' : 'Add your first transaction or import a CSV file.'} /> : (
            <ul className="divide-y divide-line">
              {list.data.results.map((t) => (
                <li key={t.id} className="flex items-center gap-3 px-4 py-3 hover:bg-surface2/50">
                  <button className="flex min-w-0 flex-1 items-center gap-3 text-left" onClick={() => setViewing(t)} aria-label={`View ${t.description || t.category_name || 'transfer'}`}>
                    <CategoryBadge icon={t.type === 'transfer' ? 'repeat' : t.category_icon} color={t.category_color || '#94A3B8'} />
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-medium">{t.description || t.category_name || 'Transfer'}{t.recurring && <span className="ml-2"><Badge>recurring</Badge></span>}{t.has_receipt && <span className="ml-1 text-xs text-mute">📎</span>}</span>
                      <span className="block truncate text-xs text-mute">{t.type === 'transfer' ? `${t.account_name} → ${t.to_account_name}` : `${t.category_name} · ${t.account_name}`} · {fmtDate(t.date)}</span>
                    </span>
                    <span className={`text-sm font-semibold tabular-nums ${t.type === 'income' ? 'text-ok' : t.type === 'expense' ? 'text-bad' : 'text-mute'}`}>{t.type === 'income' ? '+' : t.type === 'expense' ? '−' : ''}{money(t.amount)}</span>
                  </button>
                  <div className="flex gap-1">
                    <button className="rounded p-1.5 text-mute hover:bg-surface2 hover:text-ink" aria-label="Edit" onClick={() => { setEditing(t); setFormOpen(true) }}><Edit3 className="h-4 w-4" /></button>
                    <button className="rounded p-1.5 text-mute hover:bg-bad/10 hover:text-bad" aria-label="Delete" onClick={() => setDeleting(t)}><Trash2 className="h-4 w-4" /></button>
                  </div>
                </li>))}
            </ul>)}
          <div className="px-4 pb-4"><Pagination page={page} count={list.data.count} pageSize={15} onPage={setPage} /></div>
        </Card>)}

      <TransactionForm open={formOpen} onClose={() => setFormOpen(false)} initial={editing} accounts={accounts.data} categories={categories.data} onSaved={refresh} />
      <DeleteTransaction txn={deleting} onClose={() => setDeleting(null)} onDeleted={refresh} />
      <ImportModal open={importOpen} onClose={() => setImportOpen(false)} accounts={accounts.data} onDone={refresh} />
      <Modal open={!!viewing} onClose={() => setViewing(null)} title="Transaction details">
        {viewing && (
          <dl className="space-y-2 text-sm">
            {[['Type', viewing.type], ['Amount', money(viewing.amount)], ['Date', fmtDate(viewing.date)], ['Account', viewing.account_name + (viewing.to_account_name ? ` → ${viewing.to_account_name}` : '')], ['Category', viewing.category_name || '—'],
              ['Description', viewing.description || '—'], ['Payment method', PAYMENT_METHODS.find(([k]) => k === viewing.payment_method)?.[1]], ['Notes', viewing.notes || '—'], ['Created', fmtDate(viewing.created_at)]].map(([k, v]) => (
              <div key={k} className="flex justify-between gap-4"><dt className="text-mute">{k}</dt><dd className="text-right capitalize">{v}</dd></div>))}
            {viewing.has_receipt && <div className="pt-2"><ReceiptPreview id={viewing.id} /></div>}
          </dl>)}
      </Modal>
    </div>
  )
}
