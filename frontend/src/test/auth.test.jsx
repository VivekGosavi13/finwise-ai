import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { AuthProvider } from '../context/AuthContext'
import { ToastProvider } from '../context/ToastContext'
import { ProtectedRoute } from '../components/Guards'
import { Login, Register } from '../pages/AuthPages'
import * as api from '../services/api'

vi.mock('../services/api', async (orig) => {
  const real = await orig()
  return { ...real, get: vi.fn(), post: vi.fn(), patch: vi.fn() }
})

const wrap = (ui, path = '/') => render(
  <MemoryRouter initialEntries={[path]}><AuthProvider><ToastProvider>{ui}</ToastProvider></AuthProvider></MemoryRouter>)

beforeEach(() => { localStorage.clear(); vi.clearAllMocks() })

describe('authentication flows', () => {
  it('redirects unauthenticated users from protected routes to login', () => {
    wrap(<Routes><Route element={<ProtectedRoute />}><Route path="/" element={<p>secret</p>} /></Route><Route path="/login" element={<p>login page</p>} /></Routes>)
    expect(screen.getByText('login page')).toBeInTheDocument()
    expect(screen.queryByText('secret')).not.toBeInTheDocument()
  })

  it('validates the login form before calling the API', async () => {
    wrap(<Login />)
    await userEvent.click(screen.getByRole('button', { name: /sign in/i }))
    expect(await screen.findByRole('alert')).toHaveTextContent(/enter your email and password/i)
    expect(api.post).not.toHaveBeenCalled()
  })

  it('shows a friendly message for wrong credentials', async () => {
    api.post.mockRejectedValueOnce({ response: { status: 401, data: {} } })
    wrap(<Login />)
    await userEvent.type(screen.getByLabelText('Email'), 'a@b.com')
    await userEvent.type(screen.getByLabelText('Password'), 'wrongpass')
    await userEvent.click(screen.getByRole('button', { name: /sign in/i }))
    expect(await screen.findByText(/incorrect email or password/i)).toBeInTheDocument()
  })

  it('logs in, stores tokens and allows access', async () => {
    api.post.mockResolvedValueOnce({ access: 'A', refresh: 'R', user: { id: 1, email: 'a@b.com', currency: 'USD' } })
    wrap(<Routes><Route path="/login" element={<Login />} /><Route element={<ProtectedRoute />}><Route path="/" element={<p>dashboard</p>} /></Route></Routes>, '/login')
    await userEvent.type(screen.getByLabelText('Email'), 'a@b.com')
    await userEvent.type(screen.getByLabelText('Password'), 'Str0ng!Passw0rd')
    await userEvent.click(screen.getByRole('button', { name: /sign in/i }))
    await waitFor(() => expect(localStorage.getItem('fw_access')).toBe('A'))
  })

  it('validates registration fields client-side', async () => {
    wrap(<Register />)
    await userEvent.type(screen.getByLabelText('Email'), 'nope')
    await userEvent.type(screen.getByLabelText('Password'), 'short')
    await userEvent.type(screen.getByLabelText('Confirm password'), 'different')
    await userEvent.click(screen.getByRole('button', { name: /create account/i }))
    expect(await screen.findByText(/valid email/i)).toBeInTheDocument()
    expect(screen.getByText(/at least 8 characters\.$/i)).toBeInTheDocument()
    expect(screen.getByText(/do not match/i)).toBeInTheDocument()
    expect(api.post).not.toHaveBeenCalled()
  })

  it('surfaces server-side field errors on register', async () => {
    api.post.mockRejectedValueOnce({ response: { status: 400, data: { error: { message: 'x', details: { email: ['An account with this email already exists.'] } } } } })
    wrap(<Register />)
    await userEvent.type(screen.getByLabelText('Email'), 'a@b.com')
    await userEvent.type(screen.getByLabelText('Password'), 'Str0ng!Passw0rd')
    await userEvent.type(screen.getByLabelText('Confirm password'), 'Str0ng!Passw0rd')
    await userEvent.click(screen.getByRole('button', { name: /create account/i }))
    expect(await screen.findByText(/already exists/i)).toBeInTheDocument()
  })
})
