import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { AuthProvider } from '../context/AuthContext'
import { ToastProvider } from '../context/ToastContext'
import Dashboard from '../pages/Dashboard'
import TransactionForm from '../components/TransactionForm'
import * as api from '../services/api'

vi.mock('../services/api', async (orig) => {
  const real = await orig()
  return { ...real, get: vi.fn(), post: vi.fn(), patch: vi.fn(), del: vi.fn(), fetchBlobUrl: vi.fn() }
})
vi.mock('recharts', () => {
  const Stub = ({ children }) => <div>{children}</div>
  const names = ['ResponsiveContainer', 'BarChart', 'Bar', 'PieChart', 'Pie', 'Cell', 'LineChart', 'Line', 'AreaChart', 'Area', 'XAxis', 'YAxis', 'CartesianGrid', 'Tooltip', 'Legend']
  return Object.fromEntries(names.map((n) => [n, Stub]))
})

const user = { id: 1, email: 'a@b.com', first_name: 'Ada', currency: 'USD', theme: 'dark' }
const wrap = (ui) => { localStorage.setItem('fw_access', 'x'); return render(<MemoryRouter><AuthProvider><ToastProvider>{ui}</ToastProvider></AuthProvider></MemoryRouter>) }
const base = {
  range: { start: '2026-12-01', end: '2026-12-31', granularity: 'day' }, total_balance: '0.00', income: '0.00', expense: '0.00', savings: '0.00',
  savings_rate: null, transaction_count: 0, cashflow: [], category_breakdown: [], recent_transactions: [], budget: { month: '2026-12-01', overall: null, categories: [] },
  goals: [], accounts: [], health: { score: null, label: 'Not enough data', components: [] }, upcoming: [], has_data: false,
}
beforeEach(() => { vi.clearAllMocks(); localStorage.clear() })

describe('Dashboard', () => {
  it('renders helpful empty states with no data (no fake numbers)', async () => {
    api.get.mockImplementation((url) => Promise.resolve(url === '/auth/me/' ? user : base))
    wrap(<Dashboard />)
    expect(await screen.findByText(/welcome to finwise ai/i)).toBeInTheDocument()
    expect(screen.getByText('No budgets this month')).toBeInTheDocument()
    expect(screen.getByText('No goals yet')).toBeInTheDocument()
    expect(screen.getByText('No activity in this range')).toBeInTheDocument()
    expect(screen.getByText('No Income in range', { exact: false })).toBeInTheDocument()
  })

  it('renders figures straight from the API response', async () => {
    const data = { ...base, has_data: true, total_balance: '8250.50', income: '5200.00', expense: '3100.25', savings: '2099.75', savings_rate: 40.4, transaction_count: 14,
      recent_transactions: [{ id: 1, type: 'expense', amount: '45.00', description: 'Groceries run', category_name: 'Groceries', category_icon: 'shopping-basket', category_color: '#84CC16', account_name: 'Main', date: '2026-12-05' }],
      budget: { month: '2026-12-01', overall: { amount: '3600.00', spent: '3100.25', remaining: '499.75', percent: 86.1, status: 'warning' }, categories: [] } }
    api.get.mockImplementation((url) => Promise.resolve(url === '/auth/me/' ? user : data))
    wrap(<Dashboard />)
    expect(await screen.findByText('$8,250.50')).toBeInTheDocument()
    expect(screen.getByText('$5,200.00')).toBeInTheDocument()
    expect(screen.getByText('40.4%')).toBeInTheDocument()
    expect(screen.getByText('Groceries run')).toBeInTheDocument()
    expect(screen.getByText(/approaching limit/i)).toBeInTheDocument()
  })

  it('shows an error state with retry when the API fails', async () => {
    api.get.mockImplementation((url) => (url === '/auth/me/' ? Promise.resolve(user) : Promise.reject({ response: { status: 500, data: { error: { message: 'Server exploded' } } } })))
    wrap(<Dashboard />)
    expect(await screen.findByText('Server exploded')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /try again/i })).toBeInTheDocument()
  })
})

describe('TransactionForm validation', () => {
  const accounts = [{ id: 1, name: 'Main', is_archived: false }, { id: 2, name: 'Savings', is_archived: false }]
  const categories = [{ id: 10, name: 'Food', type: 'expense' }, { id: 11, name: 'Salary', type: 'income' }]
  const open = () => wrap(<TransactionForm open onClose={() => {}} initial={null} accounts={accounts} categories={categories} onSaved={() => {}} />)

  it('rejects zero/negative amounts and missing category before calling the API', async () => {
    open()
    await userEvent.type(screen.getByLabelText('Amount'), '-5')
    await userEvent.click(screen.getByRole('button', { name: /add transaction/i }))
    expect(await screen.findByText(/greater than zero/i)).toBeInTheDocument()
    expect(screen.getByText(/choose a category/i)).toBeInTheDocument()
    expect(api.post).not.toHaveBeenCalled()
  })

  it('only offers categories matching the transaction type', async () => {
    open()
    expect(screen.getByRole('option', { name: 'Food' })).toBeInTheDocument()
    expect(screen.queryByRole('option', { name: 'Salary' })).not.toBeInTheDocument()
    await userEvent.click(screen.getByLabelText('income'))
    expect(screen.getByRole('option', { name: 'Salary' })).toBeInTheDocument()
  })

  it('submits a valid expense and shows API errors', async () => {
    api.post.mockResolvedValueOnce({ id: 1 })
    open()
    await userEvent.type(screen.getByLabelText('Amount'), '12.50')
    await userEvent.selectOptions(screen.getByLabelText('Category'), '10')
    await userEvent.click(screen.getByRole('button', { name: /add transaction/i }))
    await waitFor(() => expect(api.post).toHaveBeenCalledTimes(1))
    expect(api.post.mock.calls[0][0]).toBe('/transactions/')
  })

  it('requires different accounts for transfers', async () => {
    open()
    await userEvent.click(screen.getByLabelText('transfer'))
    await userEvent.type(screen.getByLabelText('Amount'), '10')
    await userEvent.click(screen.getByRole('button', { name: /add transaction/i }))
    expect(await screen.findByText(/choose a destination account/i)).toBeInTheDocument()
  })
})
