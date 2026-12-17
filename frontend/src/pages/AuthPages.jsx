import { useState } from 'react'
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { errorMessage, fieldErrors, post } from '../services/api'
import { Spinner, TextInput, SelectInput } from '../components/ui'
import { Logo } from '../layouts/AppLayout'
import { CURRENCIES } from '../utils/format'

function Shell({ title, subtitle, children, footer }) {
  return (
    <div className="flex min-h-screen items-center justify-center p-4">
      <div className="w-full max-w-md animate-fade-up">
        <div className="mb-6 flex justify-center"><Logo /></div>
        <div className="card p-6 sm:p-8">
          <h1 className="text-xl font-semibold">{title}</h1>
          {subtitle && <p className="mt-1 text-sm text-mute">{subtitle}</p>}
          <div className="mt-5">{children}</div>
        </div>
        <p className="mt-4 text-center text-sm text-mute">{footer}</p>
      </div>
    </div>
  )
}
const Submit = ({ busy, children }) => <button type="submit" className="btn-primary w-full" disabled={busy}>{busy && <Spinner className="h-4 w-4" />}{children}</button>
const ErrorBox = ({ msg }) => (msg ? <div role="alert" className="mb-3 rounded-lg bg-bad/10 p-3 text-sm text-bad">{msg}</div> : null)

export function Login() {
  const { login } = useAuth()
  const nav = useNavigate()
  const loc = useLocation()
  const [f, setF] = useState({ email: '', password: '' })
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const submit = async (e) => {
    e.preventDefault(); setErr('')
    if (!f.email || !f.password) return setErr('Enter your email and password.')
    setBusy(true)
    try { await login(f.email, f.password); nav(loc.state?.from || '/', { replace: true }) }
    catch (ex) { setErr(ex.response?.status === 401 ? 'Incorrect email or password.' : errorMessage(ex)) }
    finally { setBusy(false) }
  }
  return (
    <Shell title="Welcome back" subtitle="Sign in to your FinWise AI account." footer={<>New here? <Link className="text-accent hover:underline" to="/register">Create an account</Link></>}>
      <form onSubmit={submit} className="space-y-4" noValidate>
        <ErrorBox msg={err} />
        <TextInput label="Email" type="email" autoComplete="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} />
        <TextInput label="Password" type="password" autoComplete="current-password" value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} />
        <div className="text-right"><Link to="/forgot-password" className="text-xs text-accent hover:underline">Forgot password?</Link></div>
        <Submit busy={busy}>Sign in</Submit>
      </form>
    </Shell>
  )
}

export function Register() {
  const { register } = useAuth()
  const nav = useNavigate()
  const [f, setF] = useState({ first_name: '', last_name: '', email: '', password: '', confirm: '', currency: 'USD' })
  const [errs, setErrs] = useState({})
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const submit = async (e) => {
    e.preventDefault(); setErr(''); const v = {}
    if (!/^\S+@\S+\.\S+$/.test(f.email)) v.email = 'Enter a valid email address.'
    if (f.password.length < 8) v.password = 'Use at least 8 characters.'
    if (f.password !== f.confirm) v.confirm = 'Passwords do not match.'
    setErrs(v); if (Object.keys(v).length) return
    setBusy(true)
    try { const { confirm, ...payload } = f; await register(payload); nav('/', { replace: true }) }
    catch (ex) { setErrs(fieldErrors(ex)); setErr(Object.keys(fieldErrors(ex)).length ? '' : errorMessage(ex)) }
    finally { setBusy(false) }
  }
  return (
    <Shell title="Create your account" subtitle="Start tracking and understanding your money." footer={<>Already registered? <Link className="text-accent hover:underline" to="/login">Sign in</Link></>}>
      <form onSubmit={submit} className="space-y-4" noValidate>
        <ErrorBox msg={err} />
        <div className="grid grid-cols-2 gap-3">
          <TextInput label="First name" value={f.first_name} onChange={set('first_name')} error={errs.first_name} />
          <TextInput label="Last name" value={f.last_name} onChange={set('last_name')} error={errs.last_name} />
        </div>
        <TextInput label="Email" type="email" autoComplete="email" value={f.email} onChange={set('email')} error={errs.email} />
        <SelectInput label="Currency" value={f.currency} onChange={set('currency')} error={errs.currency}>{CURRENCIES.map((c) => <option key={c}>{c}</option>)}</SelectInput>
        <TextInput label="Password" type="password" autoComplete="new-password" value={f.password} onChange={set('password')} error={errs.password} hint="At least 8 characters; avoid common passwords." />
        <TextInput label="Confirm password" type="password" autoComplete="new-password" value={f.confirm} onChange={set('confirm')} error={errs.confirm} />
        <Submit busy={busy}>Create account</Submit>
      </form>
    </Shell>
  )
}

export function ForgotPassword() {
  const [email, setEmail] = useState('')
  const [busy, setBusy] = useState(false)
  const [done, setDone] = useState(false)
  const [err, setErr] = useState('')
  const submit = async (e) => {
    e.preventDefault(); setErr(''); setBusy(true)
    try { await post('/auth/password-reset/', { email }); setDone(true) } catch (ex) { setErr(errorMessage(ex)) } finally { setBusy(false) }
  }
  return (
    <Shell title="Reset your password" subtitle="We will email you a link to choose a new password." footer={<Link className="text-accent hover:underline" to="/login">Back to sign in</Link>}>
      {done ? <p role="status" className="rounded-lg bg-ok/10 p-3 text-sm text-ok">If an account exists for that email, a reset link has been sent. The link is valid for one hour.</p> : (
        <form onSubmit={submit} className="space-y-4" noValidate>
          <ErrorBox msg={err} />
          <TextInput label="Email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
          <Submit busy={busy}>Send reset link</Submit>
        </form>
      )}
    </Shell>
  )
}

export function ResetPassword() {
  const [sp] = useSearchParams()
  const nav = useNavigate()
  const [pw, setPw] = useState(''); const [pw2, setPw2] = useState('')
  const [busy, setBusy] = useState(false); const [err, setErr] = useState(''); const [done, setDone] = useState(false)
  const submit = async (e) => {
    e.preventDefault(); setErr('')
    if (pw.length < 8) return setErr('Use at least 8 characters.')
    if (pw !== pw2) return setErr('Passwords do not match.')
    setBusy(true)
    try { await post('/auth/password-reset/confirm/', { uid: sp.get('uid'), token: sp.get('token'), new_password: pw }); setDone(true); setTimeout(() => nav('/login'), 1800) }
    catch (ex) { setErr(errorMessage(ex)) } finally { setBusy(false) }
  }
  return (
    <Shell title="Choose a new password" footer={<Link className="text-accent hover:underline" to="/login">Back to sign in</Link>}>
      {done ? <p role="status" className="rounded-lg bg-ok/10 p-3 text-sm text-ok">Password updated. Redirecting to sign in…</p> : (
        <form onSubmit={submit} className="space-y-4" noValidate>
          <ErrorBox msg={err} />
          <TextInput label="New password" type="password" autoComplete="new-password" value={pw} onChange={(e) => setPw(e.target.value)} />
          <TextInput label="Confirm new password" type="password" autoComplete="new-password" value={pw2} onChange={(e) => setPw2(e.target.value)} />
          <Submit busy={busy}>Update password</Submit>
        </form>
      )}
    </Shell>
  )
}
