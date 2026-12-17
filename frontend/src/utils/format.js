export const num = (v) => (v === null || v === undefined || v === '' ? 0 : Number(v))

export function makeMoney(currency = 'USD') {
  let nf
  try { nf = new Intl.NumberFormat(undefined, { style: 'currency', currency }) } catch { nf = new Intl.NumberFormat(undefined, { style: 'currency', currency: 'USD' }) }
  const compact = new Intl.NumberFormat(undefined, { notation: 'compact', maximumFractionDigits: 1 })
  const fmt = (v) => nf.format(num(v))
  fmt.compact = (v) => compact.format(num(v))
  return fmt
}

export const todayISO = () => {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}
export const monthISO = (d = new Date()) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`
export const shiftMonth = (ym, n) => {
  const [y, m] = ym.split('-').map(Number)
  const d = new Date(y, m - 1 + n, 1)
  return monthISO(d)
}
export const fmtDate = (iso, opts = { day: 'numeric', month: 'short', year: 'numeric' }) => {
  if (!iso) return ''
  const [y, m, d] = String(iso).slice(0, 10).split('-').map(Number)
  return new Date(y, m - 1, d).toLocaleDateString(undefined, opts)
}
export const monthLabel = (ym) => {
  const [y, m] = ym.split('-').map(Number)
  return new Date(y, m - 1, 1).toLocaleDateString(undefined, { month: 'long', year: 'numeric' })
}
export const pctText = (v) => (v === null || v === undefined ? '—' : `${Number(v).toFixed(1)}%`)
export const CURRENCIES = ['USD', 'EUR', 'GBP', 'INR', 'JPY', 'AUD', 'CAD', 'CHF', 'CNY', 'SGD', 'AED', 'BRL', 'MXN', 'ZAR']
export const PAYMENT_METHODS = [['cash', 'Cash'], ['card', 'Card'], ['bank_transfer', 'Bank transfer'], ['upi', 'UPI / Wallet'], ['cheque', 'Cheque'], ['other', 'Other']]
export const ACCOUNT_TYPES = [['cash', 'Cash'], ['savings', 'Savings account'], ['current', 'Current account'], ['wallet', 'Digital wallet'], ['credit_card', 'Credit card'], ['investment', 'Investment']]
export const PALETTE = ['#FFB627', '#22C55E', '#38BDF8', '#A855F7', '#EC4899', '#F97316', '#14B8A6', '#EF4444', '#6366F1', '#84CC16', '#EAB308', '#94A3B8']
