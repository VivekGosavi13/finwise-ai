import { useState } from 'react'
import { Download, FileText } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { useFetch } from '../hooks/useApi'
import { downloadFile, errorMessage } from '../services/api'
import { Badge, Card, EmptyState, ErrorState, PageHeader, PageSpinner, ProgressBar, Stat, Tabs } from '../components/ui'
import { CashFlowChart, CategoryDonut, HorizontalBars, TrendChart } from '../charts/Charts'
import { monthISO, monthLabel, pctText, shiftMonth } from '../utils/format'

export default function Reports() {
  const { money } = useAuth(); const toast = useToast()
  const [tab, setTab] = useState('monthly')
  const [month, setMonth] = useState(monthISO()); const [year, setYear] = useState(new Date().getFullYear())
  const monthly = useFetch('/reports/monthly/', { month }, { enabled: tab === 'monthly' })
  const yearly = useFetch('/reports/yearly/', { year }, { enabled: tab === 'yearly' })
  const trends = useFetch('/dashboard/analytics/', { period: 'year' }, { enabled: tab === 'trends' })
  const [busy, setBusy] = useState('')
  const exp = async (fmt) => {
    setBusy(fmt)
    try { await downloadFile('/reports/export/', { file_format: fmt, scope: tab, ...(tab === 'monthly' ? { month } : { year }) }, `finwise-${tab}.${fmt}`) } catch (e) { toast(errorMessage(e), 'error') } finally { setBusy('') }
  }
  const active = tab === 'monthly' ? monthly : tab === 'yearly' ? yearly : trends
  const d = tab === 'monthly' ? monthly.data : yearly.data
  const delta = (cur, prev) => { const c = Number(cur), p = Number(prev); return p ? `${c >= p ? '+' : ''}${(((c - p) / p) * 100).toFixed(1)}% vs previous` : undefined }

  return (
    <div>
      <PageHeader title="Reports & analytics" subtitle="Calculated from your recorded transactions"
        actions={<>
          <Tabs value={tab} onChange={setTab} tabs={[['monthly', 'Monthly'], ['yearly', 'Yearly'], ['trends', 'Trends']]} />
          {tab !== 'trends' && <><button className="btn-ghost" disabled={!!busy} onClick={() => exp('csv')}><Download className="h-4 w-4" />CSV</button><button className="btn-ghost" disabled={!!busy} onClick={() => exp('pdf')}><FileText className="h-4 w-4" />PDF</button></>}
        </>} />
      {tab === 'monthly' && <div className="mb-4 flex items-center gap-2"><button className="btn-ghost px-2.5" onClick={() => setMonth(shiftMonth(month, -1))}>‹</button><span className="min-w-36 text-center text-sm font-medium">{monthLabel(month)}</span><button className="btn-ghost px-2.5" onClick={() => setMonth(shiftMonth(month, 1))}>›</button></div>}
      {tab === 'yearly' && <div className="mb-4 flex items-center gap-2"><button className="btn-ghost px-2.5" onClick={() => setYear(year - 1)}>‹</button><span className="min-w-20 text-center text-sm font-medium">{year}</span><button className="btn-ghost px-2.5" onClick={() => setYear(year + 1)}>›</button></div>}
      {active.error ? <ErrorState message={active.error} onRetry={active.reload} /> : !active.data ? <PageSpinner /> : tab === 'trends' ? (
        <div className="grid gap-4 lg:grid-cols-2">
          <Card title="Income vs expenses (12 months)" className="lg:col-span-2"><CashFlowChart data={trends.data.monthly_trend} money={money} /></Card>
          <Card title="Net worth trend"><TrendChart data={trends.data.net_worth_trend} money={money} area lines={[{ key: 'net_worth', name: 'Net worth', color: '#FFB627' }]} /></Card>
          <Card title="Monthly net savings"><TrendChart data={trends.data.monthly_trend} money={money} lines={[{ key: 'net', name: 'Net', color: '#22C55E' }]} /></Card>
          <Card title="Emergency fund" className="lg:col-span-2">
            {trends.data.emergency_fund.months_covered === null ? <p className="text-sm text-mute">Record a few months of expenses to calculate your emergency fund coverage.</p> : (
              <div className="grid gap-4 sm:grid-cols-4">
                <Stat label="Avg monthly expenses" value={money(trends.data.emergency_fund.average_monthly_expense)} />
                <Stat label={`Target (${trends.data.emergency_fund.target_months} months)`} value={money(trends.data.emergency_fund.target_amount)} />
                <Stat label="Liquid balance" value={money(trends.data.emergency_fund.liquid_balance)} />
                <Stat label="Months covered" value={trends.data.emergency_fund.months_covered} sub={Number(trends.data.emergency_fund.shortfall) > 0 ? `${money(trends.data.emergency_fund.shortfall)} short of target` : 'Target reached'} tone={Number(trends.data.emergency_fund.shortfall) > 0 ? undefined : 'ok'} />
              </div>)}
          </Card>
        </div>
      ) : d && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Stat label="Income" value={money(d.totals.income)} tone="ok" sub={delta(d.totals.income, d.previous_totals.income)} />
            <Stat label="Expenses" value={money(d.totals.expense)} tone="bad" sub={delta(d.totals.expense, d.previous_totals.expense)} />
            <Stat label="Net savings" value={money(d.totals.savings)} tone={Number(d.totals.savings) >= 0 ? 'ok' : 'bad'} />
            <Stat label="Savings rate" value={pctText(d.totals.savings_rate)} sub={`${d.totals.transaction_count} transactions`} />
          </div>
          <div className="grid gap-4 lg:grid-cols-3">
            <Card title={tab === 'monthly' ? 'Daily cash flow' : 'Monthly cash flow'} className="lg:col-span-2"><CashFlowChart data={d.periods} money={money} /></Card>
            <Card title="Category breakdown">{d.categories.length === 0 ? <EmptyState title="No expenses" /> : <><CategoryDonut data={d.categories} money={money} height={200} /><HorizontalBars data={d.categories.slice(0, 6)} money={money} /></>}</Card>
          </div>
          <div className="grid gap-4 lg:grid-cols-2">
            <Card title="Account-wise">
              <div className="overflow-x-auto"><table className="w-full text-sm"><thead className="text-left text-xs text-mute"><tr><th className="pb-2">Account</th><th className="pb-2 text-right">Income</th><th className="pb-2 text-right">Expenses</th><th className="pb-2 text-right">Closing</th></tr></thead>
                <tbody className="divide-y divide-line tabular-nums">{d.accounts.map((a) => <tr key={a.id}><td className="py-2">{a.name}</td><td className="py-2 text-right text-ok">{money(a.income)}</td><td className="py-2 text-right text-bad">{money(a.expense)}</td><td className="py-2 text-right">{money(a.closing_balance)}</td></tr>)}</tbody></table></div>
            </Card>
            {tab === 'monthly' && <Card title="Category changes vs previous month">
              {d.category_change.length === 0 ? <p className="text-sm text-mute">No data.</p> : <ul className="space-y-1.5 text-sm">{d.category_change.slice(0, 8).map((c) => <li key={c.category ?? 'x'} className="flex items-center justify-between gap-2"><span className="truncate">{c.name}</span><span className="flex items-center gap-2 tabular-nums"><span className="text-mute">{money(c.current)}</span>{c.change_percent !== null ? <Badge tone={Number(c.change) > 0 ? 'bad' : Number(c.change) < 0 ? 'ok' : 'mute'}>{Number(c.change) > 0 ? '+' : ''}{c.change_percent}%</Badge> : <Badge>new</Badge>}</span></li>)}</ul>}
            </Card>}
            {tab === 'monthly' && <Card title="Budget performance" className="lg:col-span-2">
              {!d.budget.overall && d.budget.categories.length === 0 ? <p className="text-sm text-mute">No budgets for this month.</p> : <div className="grid gap-3 sm:grid-cols-2">{[d.budget.overall && { ...d.budget.overall, category_name: 'Overall' }, ...d.budget.categories].filter(Boolean).map((b) => <div key={b.category_name}><div className="mb-1 flex justify-between text-sm"><span>{b.category_name}</span><span className="tabular-nums text-mute">{money(b.spent)} / {money(b.amount)}</span></div><ProgressBar value={b.percent} status={b.status} /></div>)}</div>}
            </Card>}
            {tab === 'monthly' && d.top_transactions.length > 0 && <Card title="Largest expenses" className="lg:col-span-2"><ul className="divide-y divide-line text-sm">{d.top_transactions.map((t) => <li key={t.id} className="flex justify-between py-2"><span>{t.description || t.category} <span className="text-xs text-mute">{t.date}</span></span><span className="tabular-nums">{money(t.amount)}</span></li>)}</ul></Card>}
          </div>
        </div>)}
    </div>
  )
}
