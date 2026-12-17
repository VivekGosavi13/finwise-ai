import { useEffect, useState } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { Bell, Bot, DownloadCloud, WifiOff, CalendarDays, FileBarChart, LayoutDashboard, LogOut, Menu, Moon, PiggyBank, Receipt, Repeat, Settings, Sun, Tags, Target, Wallet, X, TrendingUp } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { useTheme } from '../context/ThemeContext'
import { get } from '../services/api'
import { useBlobUrl } from '../hooks/useApi'
import { useInstallPrompt, useOnline } from '../hooks/usePwa'

const NAV = [
  ['/', 'Dashboard', LayoutDashboard], ['/transactions', 'Transactions', Receipt], ['/accounts', 'Accounts', Wallet],
  ['/categories', 'Categories', Tags], ['/budgets', 'Budgets', PiggyBank], ['/goals', 'Savings goals', Target],
  ['/recurring', 'Recurring & subscriptions', Repeat], ['/calendar', 'Calendar', CalendarDays],
  ['/reports', 'Reports', FileBarChart], ['/assistant', 'AI assistant', Bot], ['/settings', 'Settings', Settings],
]

export const Logo = () => (
  <div className="flex items-center gap-2 font-semibold">
    <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent text-accent-fg"><TrendingUp className="h-5 w-5" /></span>
    <span>FinWise <span className="text-accent">AI</span></span>
  </div>
)

function Avatar({ user }) {
  const { url } = useBlobUrl(user?.has_avatar ? '/auth/avatar/' : null)
  const initial = (user?.first_name || user?.email || '?')[0].toUpperCase()
  return url
    ? <img src={url} alt="" className="h-8 w-8 rounded-full object-cover" />
    : <span className="flex h-8 w-8 items-center justify-center rounded-full bg-surface2 text-sm font-medium">{initial}</span>
}

export default function AppLayout() {
  const { user, logout } = useAuth()
  const { theme, toggle } = useTheme()
  const [open, setOpen] = useState(false)
  const [unread, setUnread] = useState(0)
  const loc = useLocation()
  const nav = useNavigate()
  const online = useOnline()
  const { canInstall, install } = useInstallPrompt()

  useEffect(() => { setOpen(false) }, [loc.pathname])
  useEffect(() => {
    let alive = true
    get('/notifications/unread-count/').then((d) => alive && setUnread(d.count)).catch(() => {})
    return () => { alive = false }
  }, [loc.pathname])

  const links = (
    <nav className="flex flex-col gap-0.5 p-3" aria-label="Main">
      {NAV.map(([to, label, I]) => (
        <NavLink key={to} to={to} end={to === '/'} className={({ isActive }) =>
          `flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition ${isActive ? 'bg-accent/15 font-medium text-accent' : 'text-mute hover:bg-surface2 hover:text-ink'}`}>
          <I className="h-4 w-4" />{label}
        </NavLink>
      ))}
    </nav>
  )

  return (
    <div className="min-h-screen lg:flex">
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col overflow-y-auto border-r border-line bg-surface lg:flex">
        <div className="p-5"><Logo /></div>{links}
      </aside>
      {open && (
        <div className="fixed inset-0 z-40 lg:hidden" onClick={() => setOpen(false)}>
          <div className="absolute inset-0 bg-black/60" />
          <aside className="absolute left-0 top-0 h-full w-72 overflow-y-auto bg-surface shadow-xl" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-center justify-between p-5"><Logo /><button aria-label="Close menu" onClick={() => setOpen(false)}><X className="h-5 w-5" /></button></div>
            {links}
          </aside>
        </div>
      )}
      <div className="min-w-0 flex-1">
        <header className="sticky top-0 z-30 flex items-center gap-2 border-b border-line bg-bg/90 px-4 py-2.5 backdrop-blur sm:px-6">
          <button className="rounded p-1.5 lg:hidden" aria-label="Open menu" onClick={() => setOpen(true)}><Menu className="h-5 w-5" /></button>
          <div className="lg:hidden"><Logo /></div>
          <div className="ml-auto flex items-center gap-1.5">
            {canInstall && <button className="btn-ghost hidden sm:inline-flex" onClick={install}><DownloadCloud className="h-4 w-4" />Install app</button>}
            <button className="btn-ghost px-2.5" onClick={toggle} aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}>{theme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}</button>
            <button className="btn-ghost relative px-2.5" onClick={() => nav('/notifications')} aria-label={`Notifications${unread ? `, ${unread} unread` : ''}`}>
              <Bell className="h-4 w-4" />
              {unread > 0 && <span className="absolute -right-1 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-bad px-1 text-[10px] font-semibold text-white">{unread > 9 ? '9+' : unread}</span>}
            </button>
            <button className="flex items-center gap-2 rounded-lg px-1.5 py-1 hover:bg-surface2" onClick={() => nav('/settings')} aria-label="Profile settings">
              <Avatar user={user} /><span className="hidden text-sm sm:block">{user?.first_name || user?.email}</span>
            </button>
            <button className="btn-ghost px-2.5" onClick={logout} aria-label="Sign out"><LogOut className="h-4 w-4" /></button>
          </div>
        </header>
        {!online && <div role="status" className="flex items-center justify-center gap-2 bg-warn/15 px-4 py-1.5 text-xs text-warn"><WifiOff className="h-3.5 w-3.5" />You are offline. Showing the app shell; your data needs a connection to the server.</div>}
        <main className="mx-auto max-w-7xl animate-fade-up p-4 sm:p-6"><Outlet /></main>
      </div>
    </div>
  )
}
