import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { get, post, patch, tokens, setAuthLostHandler } from '../services/api'
import { makeMoney } from '../utils/format'

const AuthContext = createContext(null)
export const useAuth = () => useContext(AuthContext)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(!!tokens.access)

  const loadUser = useCallback(async () => {
    try { setUser(await get('/auth/me/')) } catch { tokens.clear(); setUser(null) } finally { setLoading(false) }
  }, [])

  useEffect(() => {
    setAuthLostHandler(() => setUser(null))
    if (tokens.access) loadUser()
  }, [loadUser])

  const login = async (email, password) => {
    const data = await post('/auth/login/', { email, password })
    tokens.set(data); setUser(data.user)
  }
  const register = async (payload) => {
    const data = await post('/auth/register/', payload)
    tokens.set(data); setUser(data.user)
  }
  const logout = async () => {
    try { if (tokens.refresh) await post('/auth/logout/', { refresh: tokens.refresh }) } catch { /* ignore */ }
    tokens.clear(); setUser(null)
  }
  const updateProfile = async (data, multipart = false) => {
    const u = await patch('/auth/me/', data, multipart ? { headers: { 'Content-Type': 'multipart/form-data' } } : undefined)
    setUser(u); return u
  }
  const money = useMemo(() => makeMoney(user?.currency || 'USD'), [user?.currency])

  const value = { user, loading, login, register, logout, updateProfile, refreshUser: loadUser, money }
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
