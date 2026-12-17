import { useCallback, useEffect, useState } from 'react'

export const isDesktopApp = () => typeof window !== 'undefined' && !!window.finwiseDesktop
const isStandalone = () => typeof window !== 'undefined' && (window.matchMedia?.('(display-mode: standalone)').matches || window.navigator.standalone === true)

/** Register the service worker (production browsers only; the Windows app does not need it). */
export function registerServiceWorker() {
  if (!('serviceWorker' in navigator) || !import.meta.env.PROD || isDesktopApp()) return
  window.addEventListener('load', () => { navigator.serviceWorker.register('/sw.js').catch(() => {}) })
}

/** Install-prompt state: { canInstall, installed, install() } */
export function useInstallPrompt() {
  const [evt, setEvt] = useState(null)
  const [installed, setInstalled] = useState(isStandalone() || isDesktopApp())
  useEffect(() => {
    const onPrompt = (e) => { e.preventDefault(); setEvt(e) }
    const onInstalled = () => { setInstalled(true); setEvt(null) }
    window.addEventListener('beforeinstallprompt', onPrompt)
    window.addEventListener('appinstalled', onInstalled)
    return () => { window.removeEventListener('beforeinstallprompt', onPrompt); window.removeEventListener('appinstalled', onInstalled) }
  }, [])
  const install = useCallback(async () => {
    if (!evt) return false
    evt.prompt()
    const { outcome } = await evt.userChoice
    setEvt(null)
    return outcome === 'accepted'
  }, [evt])
  return { canInstall: !!evt && !installed, installed, install }
}

export function useOnline() {
  const [online, setOnline] = useState(typeof navigator === 'undefined' ? true : navigator.onLine)
  useEffect(() => {
    const up = () => setOnline(true); const down = () => setOnline(false)
    window.addEventListener('online', up); window.addEventListener('offline', down)
    return () => { window.removeEventListener('online', up); window.removeEventListener('offline', down) }
  }, [])
  return online
}
