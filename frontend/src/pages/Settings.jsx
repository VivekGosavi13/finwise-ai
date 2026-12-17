import { useRef, useState } from 'react'
import { Camera, Download, Trash2 } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { useBlobUrl } from '../hooks/useApi'
import { downloadFile, errorMessage, fieldErrors, post, del, api } from '../services/api'
import { Card, ConfirmDialog, Modal, PageHeader, SelectInput, Spinner, TextInput } from '../components/ui'
import { CURRENCIES } from '../utils/format'
import { isDesktopApp, useInstallPrompt } from '../hooks/usePwa'

export default function Settings() {
  const { user, updateProfile, logout } = useAuth(); const toast = useToast()
  const [f, setF] = useState({ first_name: user.first_name, last_name: user.last_name, currency: user.currency, low_balance_threshold: user.low_balance_threshold ?? '', budget_warning_percent: user.budget_warning_percent })
  const [errs, setErrs] = useState({}); const [busy, setBusy] = useState(false)
  const [pw, setPw] = useState({ current_password: '', new_password: '', confirm: '' }); const [pwErr, setPwErr] = useState({}); const [pwBusy, setPwBusy] = useState(false)
  const [delOpen, setDelOpen] = useState(false); const [delPw, setDelPw] = useState(''); const [delBusy, setDelBusy] = useState(false)
  const [avatarKey, setAvatarKey] = useState(0)
  const { url } = useBlobUrl(user.has_avatar ? `/auth/avatar/?v=${avatarKey}` : null)
  const fileRef = useRef(null)
  const pwa = useInstallPrompt()

  const save = async (e) => {
    e.preventDefault(); setErrs({}); setBusy(true)
    try {
      await updateProfile({ ...f, low_balance_threshold: f.low_balance_threshold === '' ? null : f.low_balance_threshold, budget_warning_percent: Number(f.budget_warning_percent) })
      toast('Settings saved')
    } catch (ex) { const fe = fieldErrors(ex); setErrs(fe); if (!Object.keys(fe).length) toast(errorMessage(ex), 'error') } finally { setBusy(false) }
  }
  const uploadAvatar = async (file) => {
    if (!file) return
    if (file.size > 2 * 1024 * 1024) return toast('Avatar must be 2 MB or smaller.', 'error')
    const body = new FormData(); body.append('avatar', file)
    try { await updateProfile(body, true); setAvatarKey((k) => k + 1); toast('Profile picture updated') } catch (e) { toast(fieldErrors(e).avatar || errorMessage(e), 'error') }
  }
  const removeAvatar = async () => { try { await updateProfile({ remove_avatar: true }); toast('Profile picture removed') } catch (e) { toast(errorMessage(e), 'error') } }
  const changePw = async (e) => {
    e.preventDefault(); const v = {}
    if (!pw.current_password) v.current_password = 'Enter your current password.'
    if (pw.new_password.length < 8) v.new_password = 'Use at least 8 characters.'
    if (pw.new_password !== pw.confirm) v.confirm = 'Passwords do not match.'
    setPwErr(v); if (Object.keys(v).length) return
    setPwBusy(true)
    try { await post('/auth/change-password/', { current_password: pw.current_password, new_password: pw.new_password }); toast('Password changed'); setPw({ current_password: '', new_password: '', confirm: '' }) }
    catch (ex) { const fe = fieldErrors(ex); setPwErr(fe); if (!Object.keys(fe).length) toast(errorMessage(ex), 'error') } finally { setPwBusy(false) }
  }
  const deleteAccount = async () => {
    setDelBusy(true)
    try { await api.delete('/auth/me/', { data: { password: delPw } }); await logout() } catch (e) { toast(errorMessage(e), 'error') } finally { setDelBusy(false) }
  }

  return (
    <div className="max-w-3xl">
      <PageHeader title="Settings" subtitle={user.email} />
      <div className="space-y-4">
        <Card title="Profile">
          <div className="mb-4 flex items-center gap-4">
            {url ? <img src={url} alt="Profile" className="h-16 w-16 rounded-full object-cover" /> : <span className="flex h-16 w-16 items-center justify-center rounded-full bg-surface2 text-xl">{(user.first_name || user.email)[0].toUpperCase()}</span>}
            <div className="flex gap-2"><input ref={fileRef} type="file" accept="image/png,image/jpeg,image/webp" className="sr-only" aria-label="Upload profile picture" onChange={(e) => uploadAvatar(e.target.files[0])} />
              <button className="btn-ghost" onClick={() => fileRef.current.click()}><Camera className="h-4 w-4" />Change picture</button>
              {user.has_avatar && <button className="btn-ghost" onClick={removeAvatar}>Remove</button>}</div>
          </div>
          <form onSubmit={save} className="grid gap-4 sm:grid-cols-2" noValidate>
            <TextInput label="First name" value={f.first_name} onChange={(e) => setF({ ...f, first_name: e.target.value })} error={errs.first_name} />
            <TextInput label="Last name" value={f.last_name} onChange={(e) => setF({ ...f, last_name: e.target.value })} error={errs.last_name} />
            <SelectInput label="Currency" value={f.currency} onChange={(e) => setF({ ...f, currency: e.target.value })} hint="Display currency for all amounts. Existing amounts are not converted.">{[...new Set([f.currency, ...CURRENCIES])].map((c) => <option key={c}>{c}</option>)}</SelectInput>
            <TextInput label="Budget warning at (%)" type="number" min="1" max="99" value={f.budget_warning_percent} onChange={(e) => setF({ ...f, budget_warning_percent: e.target.value })} error={errs.budget_warning_percent} />
            <TextInput label="Low-balance alert below" type="number" step="0.01" min="0" value={f.low_balance_threshold} onChange={(e) => setF({ ...f, low_balance_threshold: e.target.value })} error={errs.low_balance_threshold} hint="Leave empty to disable." />
            <div className="flex items-end justify-end sm:col-span-2"><button className="btn-primary" disabled={busy}>{busy && <Spinner className="h-4 w-4" />}Save changes</button></div>
          </form>
        </Card>
        <Card title="Change password">
          <form onSubmit={changePw} className="grid gap-4 sm:grid-cols-3" noValidate>
            <TextInput label="Current password" type="password" autoComplete="current-password" value={pw.current_password} onChange={(e) => setPw({ ...pw, current_password: e.target.value })} error={pwErr.current_password} />
            <TextInput label="New password" type="password" autoComplete="new-password" value={pw.new_password} onChange={(e) => setPw({ ...pw, new_password: e.target.value })} error={pwErr.new_password} />
            <TextInput label="Confirm" type="password" autoComplete="new-password" value={pw.confirm} onChange={(e) => setPw({ ...pw, confirm: e.target.value })} error={pwErr.confirm} />
            <div className="sm:col-span-3 text-right"><button className="btn-primary" disabled={pwBusy}>{pwBusy && <Spinner className="h-4 w-4" />}Update password</button></div>
          </form>
        </Card>
        <Card title="App">
          {isDesktopApp() ? <p className="text-sm text-mute">You are using the FinWise AI Windows app. Your data is stored on this PC.</p>
            : pwa.installed ? <p className="text-sm text-mute">FinWise AI is installed on this device.</p>
            : pwa.canInstall ? <><p className="mb-3 text-sm text-mute">Install FinWise AI as an app with its own window and shortcut.</p><button className="btn-primary" onClick={pwa.install}>Install app</button></>
            : <p className="text-sm text-mute">To install, use your browser menu: <b>Install FinWise AI</b> (Edge/Chrome, desktop and Android) or <b>Share → Add to Home Screen</b> (iPhone). Installation requires the site to be served over HTTPS.</p>}
        </Card>
        <Card title="Your data">
          <p className="mb-3 text-sm text-mute">Download everything you have stored in FinWise AI as a JSON backup, or export transactions as CSV.</p>
          <div className="flex flex-wrap gap-2"><button className="btn-ghost" onClick={() => downloadFile('/auth/export/', undefined, 'finwise-backup.json').catch((e) => toast(errorMessage(e), 'error'))}><Download className="h-4 w-4" />JSON backup</button>
            <button className="btn-ghost" onClick={() => downloadFile('/reports/export/', { file_format: 'csv', scope: 'transactions' }, 'finwise-transactions.csv').catch((e) => toast(errorMessage(e), 'error'))}><Download className="h-4 w-4" />Transactions CSV</button></div>
        </Card>
        <Card title="Danger zone"><p className="mb-3 text-sm text-mute">Permanently delete your account and all financial data. This cannot be undone.</p><button className="btn-danger" onClick={() => setDelOpen(true)}><Trash2 className="h-4 w-4" />Delete account</button></Card>
      </div>
      <Modal open={delOpen} onClose={() => setDelOpen(false)} title="Delete account" footer={<><button className="btn-ghost" onClick={() => setDelOpen(false)}>Cancel</button><button className="btn-danger" disabled={delBusy || !delPw} onClick={deleteAccount}>{delBusy && <Spinner className="h-4 w-4" />}Delete everything</button></>}>
        <p className="mb-3 text-sm">Enter your password to confirm. All accounts, transactions, budgets and goals will be erased.</p>
        <TextInput label="Password" type="password" value={delPw} onChange={(e) => setDelPw(e.target.value)} />
      </Modal>
    </div>
  )
}
