import { createContext, useContext, useEffect, useState } from 'react'
import { useAuth } from './AuthContext'

const ThemeContext = createContext({ theme: 'dark', toggle: () => {} })
export const useTheme = () => useContext(ThemeContext)

export function ThemeProvider({ children }) {
  const { user, updateProfile } = useAuth()
  const [theme, setTheme] = useState(() => localStorage.getItem('fw_theme') || 'dark')

  useEffect(() => { if (user?.theme) setTheme(user.theme) }, [user?.theme])
  useEffect(() => {
    document.documentElement.classList.toggle('light', theme === 'light')
    document.documentElement.classList.toggle('dark', theme !== 'light')
    localStorage.setItem('fw_theme', theme)
  }, [theme])

  const toggle = () => {
    const next = theme === 'dark' ? 'light' : 'dark'
    setTheme(next)
    if (user) updateProfile({ theme: next }).catch(() => {})
  }
  return <ThemeContext.Provider value={{ theme, toggle }}>{children}</ThemeContext.Provider>
}
