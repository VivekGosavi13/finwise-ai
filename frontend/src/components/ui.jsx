import { useEffect, useId, useRef } from 'react'
import { Loader2, X, Inbox, ChevronLeft, ChevronRight, AlertTriangle } from 'lucide-react'

export const Spinner = ({ className = 'h-5 w-5' }) => <Loader2 className={`animate-spin text-accent ${className}`} aria-label="Loading" />
export const PageSpinner = () => <div className="flex h-64 items-center justify-center"><Spinner className="h-7 w-7" /></div>

export function PageHeader({ title, subtitle, actions }) {
  return (
    <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
      <div>
        <h1 className="text-xl font-semibold tracking-tight sm:text-2xl">{title}</h1>
        {subtitle && <p className="mt-0.5 text-sm text-mute">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  )
}

export const Card = ({ title, action, children, className = '', pad = true }) => (
  <section className={`card ${pad ? 'p-4 sm:p-5' : ''} ${className}`}>
    {(title || action) && (
      <div className="mb-3 flex items-center justify-between gap-2">
        {title && <h2 className="text-sm font-semibold">{title}</h2>}
        {action}
      </div>
    )}
    {children}
  </section>
)

export function Field({ label, error, hint, children, id }) {
  const auto = useId()
  const fid = id || auto
  return (
    <div>
      {label && <label htmlFor={fid} className="label">{label}</label>}
      {typeof children === 'function' ? children(fid) : children}
      {hint && !error && <p className="mt-1 text-xs text-mute">{hint}</p>}
      {error && <p role="alert" className="mt-1 text-xs text-bad">{error}</p>}
    </div>
  )
}
export const TextInput = ({ label, error, hint, id, ...props }) => (
  <Field label={label} error={error} hint={hint} id={id}>{(fid) => <input id={fid} className="input" {...props} />}</Field>
)
export const SelectInput = ({ label, error, hint, children, id, ...props }) => (
  <Field label={label} error={error} hint={hint} id={id}>{(fid) => <select id={fid} className="input" {...props}>{children}</select>}</Field>
)
export const TextArea = ({ label, error, id, ...props }) => (
  <Field label={label} error={error} id={id}>{(fid) => <textarea id={fid} rows={3} className="input" {...props} />}</Field>
)

export function Modal({ open, onClose, title, children, wide = false, footer }) {
  const ref = useRef(null)
  useEffect(() => {
    if (!open) return
    const onKey = (e) => e.key === 'Escape' && onClose()
    document.addEventListener('keydown', onKey)
    const prev = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    ref.current?.querySelector('input,select,textarea,button')?.focus()
    return () => { document.removeEventListener('keydown', onKey); document.body.style.overflow = prev }
  }, [open, onClose])
  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/60 p-0 sm:items-center sm:p-4" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div ref={ref} role="dialog" aria-modal="true" aria-label={title} className={`card max-h-[92vh] w-full animate-fade-up overflow-y-auto rounded-b-none sm:rounded-b-xl ${wide ? 'sm:max-w-2xl' : 'sm:max-w-md'}`}>
        <div className="sticky top-0 z-10 flex items-center justify-between border-b border-line bg-surface px-5 py-3">
          <h2 className="font-semibold">{title}</h2>
          <button onClick={onClose} aria-label="Close" className="rounded p-1 text-mute hover:text-ink"><X className="h-5 w-5" /></button>
        </div>
        <div className="p-5">{children}</div>
        {footer && <div className="flex justify-end gap-2 border-t border-line px-5 py-3">{footer}</div>}
      </div>
    </div>
  )
}

export function ConfirmDialog({ open, title = 'Are you sure?', message, confirmLabel = 'Delete', onConfirm, onClose, busy }) {
  return (
    <Modal open={open} onClose={onClose} title={title} footer={<>
      <button className="btn-ghost" onClick={onClose}>Cancel</button>
      <button className="btn-danger" disabled={busy} onClick={onConfirm}>{busy && <Spinner className="h-4 w-4" />}{confirmLabel}</button>
    </>}>
      <div className="flex gap-3 text-sm"><AlertTriangle className="h-5 w-5 shrink-0 text-warn" /><p>{message}</p></div>
    </Modal>
  )
}

export function EmptyState({ icon: IconC = Inbox, title, message, action }) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 px-4 py-10 text-center">
      <span className="rounded-full bg-surface2 p-3 text-mute"><IconC className="h-6 w-6" /></span>
      <p className="font-medium">{title}</p>
      {message && <p className="max-w-sm text-sm text-mute">{message}</p>}
      {action}
    </div>
  )
}

export const ErrorState = ({ message, onRetry }) => (
  <div role="alert" className="card flex flex-col items-center gap-2 p-8 text-center">
    <AlertTriangle className="h-6 w-6 text-bad" />
    <p className="text-sm">{message}</p>
    {onRetry && <button className="btn-ghost" onClick={onRetry}>Try again</button>}
  </div>
)

export function ProgressBar({ value = 0, status, color, height = 'h-2' }) {
  const pct = Math.max(0, Math.min(100, Number(value) || 0))
  const bg = color || (status === 'exceeded' ? 'rgb(var(--bad))' : status === 'warning' ? 'rgb(var(--warn))' : 'rgb(var(--ok))')
  return (
    <div className={`w-full overflow-hidden rounded-full bg-surface2 ${height}`} role="progressbar" aria-valuenow={Math.round(pct)} aria-valuemin={0} aria-valuemax={100}>
      <div className="h-full rounded-full transition-all duration-500" style={{ width: `${pct}%`, background: bg }} />
    </div>
  )
}

export const Badge = ({ tone = 'mute', children }) => {
  const tones = { mute: 'bg-surface2 text-mute', ok: 'bg-ok/15 text-ok', bad: 'bg-bad/15 text-bad', warn: 'bg-warn/15 text-warn', accent: 'bg-accent/15 text-accent' }
  return <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${tones[tone]}`}>{children}</span>
}

export function Pagination({ page, count, pageSize = 20, onPage }) {
  const pages = Math.max(1, Math.ceil(count / pageSize))
  if (pages <= 1) return null
  return (
    <div className="mt-4 flex items-center justify-between text-sm text-mute">
      <span>Page {page} of {pages} · {count} items</span>
      <div className="flex gap-2">
        <button className="btn-ghost px-2" disabled={page <= 1} onClick={() => onPage(page - 1)} aria-label="Previous page"><ChevronLeft className="h-4 w-4" /></button>
        <button className="btn-ghost px-2" disabled={page >= pages} onClick={() => onPage(page + 1)} aria-label="Next page"><ChevronRight className="h-4 w-4" /></button>
      </div>
    </div>
  )
}

export const Stat = ({ label, value, sub, tone, icon: IconC }) => (
  <div className="card p-4">
    <div className="flex items-center justify-between text-xs text-mute"><span>{label}</span>{IconC && <IconC className="h-4 w-4" />}</div>
    <div className={`mt-1 text-xl font-semibold tabular-nums sm:text-2xl ${tone === 'ok' ? 'text-ok' : tone === 'bad' ? 'text-bad' : ''}`}>{value}</div>
    {sub && <div className="mt-0.5 text-xs text-mute">{sub}</div>}
  </div>
)

export const Tabs = ({ value, onChange, tabs }) => (
  <div className="inline-flex rounded-lg border border-line bg-surface2 p-0.5" role="tablist">
    {tabs.map(([k, l]) => (
      <button key={k} role="tab" aria-selected={value === k} onClick={() => onChange(k)}
        className={`rounded-md px-3 py-1.5 text-sm transition ${value === k ? 'bg-accent text-accent-fg font-medium' : 'text-mute hover:text-ink'}`}>{l}</button>
    ))}
  </div>
)
