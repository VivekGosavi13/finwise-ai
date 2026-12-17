import { useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowDownRight, ArrowUpRight, PiggyBank, Plus, Scale, TrendingUp, Sparkles, Wallet } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { useFetch } from '../hooks/useApi'
import { Badge, Card, EmptyState, ErrorState, PageHeader, PageSpinner, ProgressBar, Stat, Tabs } from '../components/ui'
import { CashFlowChart, CategoryDonut, ScoreRing } from '../charts/Charts'
import { CategoryBadge } from '../utils/icons'
import { fmtDate, pctText, todayISO } from '../utils/format'

const PERIODS = [['month', 'Month'], ['quarter', 'Quarter'], ['year', 'Year'], ['custom', 'Custom']]

export default function Dashboard() {
  const { money, user } = useAuth()
  const [period, setPeriod] = useState('month')
  const [range, setRange] = useState({ start: todayISO().slice(0, 8) + '01', end: todayISO() })
  const params = period === 'custom' ? { period, ...range } : { period }
  const { data, loading, error, reload } = useFetch('/dashboard/summary/', params, { enabled: period !== 'custom' || (range.start && range.end && range.start <= range.end) })

  if (error) return <ErrorState message={error} onRetry={reload} />
  if (!data) return <PageSpinner />
  const d = data
  const noData = !d.has_data

  return (
    <div>
      <PageHeader title={`Hello${user?.first_name ? `, ${user.first_name}` : ''}`} subtitle={`${fmtDate(d.range.start)} – ${fmtDate(d.range.end)}`}
        actions={<>
          <Tabs value={period} onChange={setPeriod} tabs={PERIODS} />
          <Link to="/transactions?new=1" className="btn-primary"><Plus className="h-4 w-4" />Add transaction</Link>
        </>} />
      {period === 'custom' && (
        <div className="mb-4 flex flex-wrap items-end gap-3">
          <div><label className="label" htmlFor="rs">From</label><input id="rs" type="date" className="input" value={range.start} onChange={(e) => setRange({ ...range, start: e.target.value })} /></div>
          <div><label className="label" htmlFor="re">To</label><input id="re" type="date" className="input" value={range.end} onChange={(e) => setRange({ ...range, end: e.target.value })} /></div>
          {range.start > range.end && <p role="alert" className="text-sm text-bad">Start date must be before the end date.</p>}
        </div>
      )}
      {loading && <div className="mb-2 h-0.5 w-full animate-pulse bg-accent/60" />}

      {noData && (
        <Card className="mb-5"><EmptyState icon={Wallet} title="Welcome to FinWise AI" message="Add an account and your first transactions (or import a CSV) to see real analytics here."
          action={<div className="flex gap-2"><Link to="/accounts" className="btn-ghost">Add account</Link><Link to="/transactions?new=1" className="btn-primary">Add transaction</Link></div>} /></Card>
      )}

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-3 xl:grid-cols-6">
        <Stat label="Total balance" value={money(d.total_balance)} icon={Wallet} />
        <Stat label="Income" value={money(d.income)} tone="ok" icon={ArrowUpRight} />
        <Stat label="Expenses" value={money(d.expense)} tone="bad" icon={ArrowDownRight} />
        <Stat label="Net savings" value={money(d.savings)} tone={Number(d.savings) >= 0 ? 'ok' : 'bad'} icon={PiggyBank} />
        <Stat label="Savings rate" value={pctText(d.savings_rate)} sub={d.savings_rate === null ? 'No income in range' : undefined} icon={TrendingUp} />
        <Stat label="Transactions" value={d.transaction_count} icon={Scale} />
      </div>

      <div className="mt-5 grid gap-4 lg:grid-cols-3">
        <Card title="Income vs expenses" className="lg:col-span-2">
          {d.cashflow.every((c) => !Number(c.income) && !Number(c.expense)) ? <EmptyState title="No activity in this range" message="Try a wider date range." /> : <CashFlowChart data={d.cashflow} money={money} />}
        </Card>
        <Card title="Spending by category">
          {d.category_breakdown.length === 0 ? <EmptyState title="No expenses yet" /> : (
            <>
              <CategoryDonut data={d.category_breakdown} money={money} />
              <ul className="mt-2 space-y-1.5 text-sm">
                {d.category_breakdown.slice(0, 5).map((c) => (
                  <li key={c.category ?? 'none'} className="flex items-center justify-between gap-2">
                    <span className="flex min-w-0 items-center gap-2"><span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ background: c.color }} /><span className="truncate">{c.name}</span></span>
                    <span className="tabular-nums text-mute">{money(c.total)} · {pctText(c.percent)}</span>
                  </li>))}
              </ul>
            </>)}
        </Card>
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-3">
        <Card title="Financial health" action={<Link to="/assistant" className="text-xs text-accent hover:underline">Details</Link>}>
          <div className="flex items-center gap-4">
            <ScoreRing score={d.health.score} />
            <div className="min-w-0 text-sm">
              <p className="font-medium">{d.health.label}</p>
              <p className="mt-1 text-xs text-mute">Calculated from savings rate, emergency fund, budgets, spending trend and goals.</p>
            </div>
          </div>
          <ul className="mt-3 space-y-2">
            {d.health.components.map((c) => (
              <li key={c.key} title={c.detail}><div className="flex justify-between text-xs"><span>{c.name} <span className="text-mute">({c.weight}%)</span></span><span className="tabular-nums">{c.score}</span></div><ProgressBar value={c.score} color="rgb(var(--accent))" height="h-1.5" /></li>
            ))}
          </ul>
        </Card>

        <Card title={`Budgets · ${fmtDate(d.budget.month, { month: 'long' })}`} action={<Link to="/budgets" className="text-xs text-accent hover:underline">Manage</Link>}>
          {!d.budget.overall && d.budget.categories.length === 0 ? <EmptyState title="No budgets this month" action={<Link to="/budgets" className="btn-ghost">Create budget</Link>} /> : (
            <ul className="space-y-3">
              {[d.budget.overall && { ...d.budget.overall, category_name: 'Overall' }, ...d.budget.categories].filter(Boolean).map((b) => (
                <li key={b.category_name}>
                  <div className="mb-1 flex justify-between text-sm"><span>{b.category_name}</span><span className="tabular-nums text-mute">{money(b.spent)} / {money(b.amount)}</span></div>
                  <ProgressBar value={b.percent} status={b.status} />
                  {b.status !== 'ok' && <p className={`mt-1 text-xs ${b.status === 'exceeded' ? 'text-bad' : 'text-warn'}`}>{b.status === 'exceeded' ? 'Over budget' : 'Approaching limit'} ({pctText(b.percent)})</p>}
                </li>))}
            </ul>)}
        </Card>

        <Card title="Savings goals" action={<Link to="/goals" className="text-xs text-accent hover:underline">All goals</Link>}>
          {d.goals.length === 0 ? <EmptyState title="No goals yet" action={<Link to="/goals" className="btn-ghost">Create goal</Link>} /> : (
            <ul className="space-y-3">
              {d.goals.map((g) => (
                <li key={g.id}>
                  <div className="mb-1 flex justify-between text-sm"><span>{g.name}</span><span className="tabular-nums text-mute">{money(g.progress.current_amount)} / {money(g.target_amount)}</span></div>
                  <ProgressBar value={g.progress.percent} color={g.color} />
                </li>))}
            </ul>)}
        </Card>
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-3">
        <Card title="Recent transactions" className="lg:col-span-2" action={<Link to="/transactions" className="text-xs text-accent hover:underline">View all</Link>}>
          {d.recent_transactions.length === 0 ? <EmptyState title="No transactions yet" /> : (
            <ul className="divide-y divide-line">
              {d.recent_transactions.map((t) => (
                <li key={t.id} className="flex items-center gap-3 py-2.5">
                  <CategoryBadge icon={t.type === 'transfer' ? 'repeat' : t.category_icon} color={t.category_color || '#94A3B8'} />
                  <div className="min-w-0 flex-1"><p className="truncate text-sm font-medium">{t.description || t.category_name || 'Transfer'}</p><p className="text-xs text-mute">{t.category_name || `${t.account_name} → ${t.to_account_name}`} · {fmtDate(t.date)}</p></div>
                  <span className={`text-sm font-medium tabular-nums ${t.type === 'income' ? 'text-ok' : t.type === 'expense' ? 'text-bad' : 'text-mute'}`}>{t.type === 'income' ? '+' : t.type === 'expense' ? '−' : ''}{money(t.amount)}</span>
                </li>))}
            </ul>)}
        </Card>
        <div className="space-y-4">
          <Card title="Accounts" action={<Link to="/accounts" className="text-xs text-accent hover:underline">Manage</Link>}>
            {d.accounts.length === 0 ? <p className="text-sm text-mute">No accounts yet.</p> : (
              <ul className="space-y-2 text-sm">{d.accounts.map((a) => <li key={a.id} className="flex justify-between"><span className="flex items-center gap-2"><span className="h-2.5 w-2.5 rounded-full" style={{ background: a.color }} />{a.name}</span><span className={`tabular-nums ${Number(a.balance) < 0 ? 'text-bad' : ''}`}>{money(a.balance)}</span></li>)}</ul>)}
          </Card>
          <Card title="Upcoming (14 days)" action={<Link to="/recurring" className="text-xs text-accent hover:underline">Recurring</Link>}>
            {d.upcoming.length === 0 ? <p className="text-sm text-mute">Nothing scheduled.</p> : (
              <ul className="space-y-2 text-sm">{d.upcoming.map((u, i) => <li key={i} className="flex justify-between gap-2"><span className="truncate">{u.description} <span className="text-xs text-mute">{fmtDate(u.date, { day: 'numeric', month: 'short' })}</span></span><span className={`tabular-nums ${u.type === 'income' ? 'text-ok' : ''}`}>{money(u.amount)}</span></li>)}</ul>)}
          </Card>
          <Link to="/assistant" className="card flex items-center gap-3 p-4 transition hover:border-accent/60"><Sparkles className="h-5 w-5 text-accent" /><div className="text-sm"><p className="font-medium">Ask the AI assistant</p><p className="text-xs text-mute">Insights, summaries and answers from your data</p></div></Link>
        </div>
      </div>
    </div>
  )
}
