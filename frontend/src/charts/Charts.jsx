import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { num } from '../utils/format'

const axis = { stroke: 'rgb(var(--mute))', fontSize: 11, tickLine: false, axisLine: false }
const grid = 'rgb(var(--line))'
const tipStyle = { background: 'rgb(var(--surface))', border: '1px solid rgb(var(--line))', borderRadius: 8, color: 'rgb(var(--ink))', fontSize: 12 }

export function CashFlowChart({ data, money, height = 260 }) {
  const rows = data.map((d) => ({ ...d, income: num(d.income), expense: num(d.expense) }))
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={rows} margin={{ top: 5, right: 5, left: -10, bottom: 0 }}>
        <CartesianGrid stroke={grid} strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey="label" {...axis} interval="preserveStartEnd" minTickGap={18} />
        <YAxis {...axis} tickFormatter={(v) => money.compact(v)} width={52} />
        <Tooltip contentStyle={tipStyle} formatter={(v, n) => [money(v), n]} cursor={{ fill: 'rgb(var(--surface2))' }} />
        <Legend wrapperStyle={{ fontSize: 12 }} />
        <Bar dataKey="income" name="Income" fill="rgb(var(--ok))" radius={[3, 3, 0, 0]} />
        <Bar dataKey="expense" name="Expenses" fill="rgb(var(--bad))" radius={[3, 3, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  )
}

export function CategoryDonut({ data, money, height = 220 }) {
  const rows = data.map((d) => ({ name: d.name, value: num(d.total), color: d.color }))
  return (
    <ResponsiveContainer width="100%" height={height}>
      <PieChart>
        <Pie data={rows} dataKey="value" nameKey="name" innerRadius="58%" outerRadius="90%" paddingAngle={2} stroke="none">
          {rows.map((r, i) => <Cell key={i} fill={r.color} />)}
        </Pie>
        <Tooltip contentStyle={tipStyle} formatter={(v, n) => [money(v), n]} />
      </PieChart>
    </ResponsiveContainer>
  )
}

export function TrendChart({ data, money, lines, height = 240, area = false }) {
  const rows = data.map((d) => Object.fromEntries(Object.entries(d).map(([k, v]) => [k, k === 'label' || k === 'date' ? v : num(v)])))
  const Chart = area ? AreaChart : LineChart
  return (
    <ResponsiveContainer width="100%" height={height}>
      <Chart data={rows} margin={{ top: 5, right: 5, left: -10, bottom: 0 }}>
        <CartesianGrid stroke={grid} strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey="label" {...axis} minTickGap={16} />
        <YAxis {...axis} tickFormatter={(v) => money.compact(v)} width={52} />
        <Tooltip contentStyle={tipStyle} formatter={(v, n) => [money(v), n]} />
        {lines.length > 1 && <Legend wrapperStyle={{ fontSize: 12 }} />}
        {lines.map((l) => area
          ? <Area key={l.key} type="monotone" dataKey={l.key} name={l.name} stroke={l.color} fill={l.color} fillOpacity={0.15} strokeWidth={2} />
          : <Line key={l.key} type="monotone" dataKey={l.key} name={l.name} stroke={l.color} strokeWidth={2} dot={false} />)}
      </Chart>
    </ResponsiveContainer>
  )
}

export function HorizontalBars({ data, money, height }) {
  const rows = data.map((d) => ({ name: d.name, value: num(d.total), color: d.color }))
  return (
    <ResponsiveContainer width="100%" height={height || Math.max(180, rows.length * 34)}>
      <BarChart data={rows} layout="vertical" margin={{ top: 0, right: 10, left: 10, bottom: 0 }}>
        <XAxis type="number" hide />
        <YAxis type="category" dataKey="name" {...axis} width={100} />
        <Tooltip contentStyle={tipStyle} formatter={(v) => money(v)} cursor={{ fill: 'rgb(var(--surface2))' }} />
        <Bar dataKey="value" radius={[0, 4, 4, 0]}>{rows.map((r, i) => <Cell key={i} fill={r.color} />)}</Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}

export function ScoreRing({ score, size = 120 }) {
  const r = 46, c = 2 * Math.PI * r
  const pct = score === null || score === undefined ? 0 : score
  const color = pct >= 80 ? 'rgb(var(--ok))' : pct >= 65 ? 'rgb(var(--accent))' : pct >= 45 ? 'rgb(var(--warn))' : 'rgb(var(--bad))'
  return (
    <svg width={size} height={size} viewBox="0 0 120 120" role="img" aria-label={`Health score ${score ?? 'not available'}`}>
      <circle cx="60" cy="60" r={r} fill="none" stroke="rgb(var(--surface2))" strokeWidth="10" />
      <circle cx="60" cy="60" r={r} fill="none" stroke={color} strokeWidth="10" strokeLinecap="round"
        strokeDasharray={c} strokeDashoffset={c - (c * pct) / 100} transform="rotate(-90 60 60)" style={{ transition: 'stroke-dashoffset .6s' }} />
      <text x="60" y="66" textAnchor="middle" fontSize="28" fontWeight="600" fill="rgb(var(--ink))">{score ?? '—'}</text>
    </svg>
  )
}
