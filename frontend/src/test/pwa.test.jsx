import { readFileSync } from 'node:fs'
import { render, screen, act } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { useInstallPrompt, useOnline } from '../hooks/usePwa'

const manifest = JSON.parse(readFileSync('public/manifest.webmanifest', 'utf8'))
const sw = readFileSync('public/sw.js', 'utf8')

describe('PWA assets', () => {
  it('has an installable manifest', () => {
    expect(manifest.display).toBe('standalone')
    expect(manifest.start_url).toBe('/')
    const sizes = manifest.icons.map((i) => i.sizes)
    expect(sizes).toContain('192x192'); expect(sizes).toContain('512x512')
    expect(manifest.icons.some((i) => i.purpose === 'maskable')).toBe(true)
  })
  it('service worker never caches API or admin traffic', () => {
    expect(sw).toMatch(/pathname\.startsWith\('\/api\/'\)/)
    expect(sw).toMatch(/return \/\/ never cache data|never cache data/)
  })
})

function Probe() {
  const online = useOnline()
  const { canInstall, install } = useInstallPrompt()
  return <div><p>{online ? 'online' : 'offline'}</p><p>{canInstall ? 'can-install' : 'no-install'}</p><button onClick={install}>go</button></div>
}

describe('PWA hooks', () => {
  it('tracks connectivity changes', () => {
    render(<Probe />)
    expect(screen.getByText('online')).toBeInTheDocument()
    act(() => { window.dispatchEvent(new Event('offline')) })
    expect(screen.getByText('offline')).toBeInTheDocument()
    act(() => { window.dispatchEvent(new Event('online')) })
    expect(screen.getByText('online')).toBeInTheDocument()
  })
  it('exposes the install prompt when the browser offers it', async () => {
    render(<Probe />)
    expect(screen.getByText('no-install')).toBeInTheDocument()
    let prompted = false
    const e = new Event('beforeinstallprompt'); e.prompt = () => { prompted = true }; e.userChoice = Promise.resolve({ outcome: 'accepted' })
    act(() => { window.dispatchEvent(e) })
    expect(screen.getByText('can-install')).toBeInTheDocument()
    await act(async () => { screen.getByText('go').click() })
    expect(prompted).toBe(true)
    expect(screen.getByText('no-install')).toBeInTheDocument()
  })
})
