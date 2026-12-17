import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { PageSpinner } from './ui'

export function ProtectedRoute() {
  const { user, loading } = useAuth()
  const loc = useLocation()
  if (loading) return <div className="p-10"><PageSpinner /></div>
  return user ? <Outlet /> : <Navigate to="/login" replace state={{ from: loc.pathname }} />
}

export function PublicOnlyRoute() {
  const { user, loading } = useAuth()
  if (loading) return <div className="p-10"><PageSpinner /></div>
  return user ? <Navigate to="/" replace /> : <Outlet />
}
