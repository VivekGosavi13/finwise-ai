/* FinWise AI - Electron shell.
 * Starts the bundled Django/waitress backend on a free localhost port, waits until it is healthy,
 * then shows the app in a normal window. Everything runs locally; data lives in the user's AppData folder. */
const { app, BrowserWindow, Menu, dialog, shell } = require('electron')
const { spawn, execFile } = require('node:child_process')
const fs = require('node:fs')
const http = require('node:http')
const net = require('node:net')
const path = require('node:path')

let win = null
let splash = null
let backend = null
let port = 0
let quitting = false

const dataDir = () => path.join(app.getPath('userData'), 'data')

function freePort() {
  return new Promise((resolve, reject) => {
    const srv = net.createServer()
    srv.unref()
    srv.on('error', reject)
    srv.listen(0, '127.0.0.1', () => { const { port: p } = srv.address(); srv.close(() => resolve(p)) })
  })
}

/** Packaged: <resources>/backend/finwise-server(.exe). Dev: a local bundle, else system Python running the source. */
function backendCommand(p) {
  const exe = process.platform === 'win32' ? 'finwise-server.exe' : 'finwise-server'
  const packaged = path.join(process.resourcesPath || '', 'backend', exe)
  const bundled = path.join(__dirname, 'backend-dist', 'finwise-server', exe)
  const args = ['--port', String(p), '--data-dir', dataDir()]
  if (app.isPackaged && fs.existsSync(packaged)) return { cmd: packaged, args, cwd: path.dirname(packaged), env: {} }
  if (fs.existsSync(bundled)) return { cmd: bundled, args, cwd: path.dirname(bundled), env: {} }
  const root = path.join(__dirname, '..')
  return {
    cmd: process.env.FINWISE_PYTHON || (process.platform === 'win32' ? 'python' : 'python3'),
    args: [path.join(root, 'backend', 'desktop_server.py'), ...args],
    cwd: path.join(root, 'backend'),
    env: { FRONTEND_DIST: path.join(root, 'frontend', 'dist') },
  }
}

function waitForHealth(p, timeoutMs = 90000) {
  const started = Date.now()
  return new Promise((resolve, reject) => {
    const tick = () => {
      if (backend && backend.exitCode !== null) return reject(new Error('The FinWise server stopped unexpectedly while starting.'))
      const req = http.get({ host: '127.0.0.1', port: p, path: '/api/health/', timeout: 1500 }, (res) => {
        res.resume()
        if (res.statusCode === 200) resolve(); else retry()
      })
      req.on('error', retry)
      req.on('timeout', () => { req.destroy(); retry() })
    }
    const retry = () => (Date.now() - started > timeoutMs ? reject(new Error('Timed out waiting for the FinWise server to start.')) : setTimeout(tick, 400))
    tick()
  })
}

function stopBackend() {
  if (!backend || backend.exitCode !== null) return
  try {
    if (process.platform === 'win32') execFile('taskkill', ['/pid', String(backend.pid), '/T', '/F'])
    else backend.kill('SIGTERM')
  } catch { /* already gone */ }
}

function showSplash() {
  splash = new BrowserWindow({ width: 360, height: 220, frame: false, resizable: false, show: true, backgroundColor: '#14181F', webPreferences: { sandbox: true } })
  splash.loadURL('data:text/html;charset=utf-8,' + encodeURIComponent(
    '<body style="margin:0;display:flex;height:100vh;align-items:center;justify-content:center;flex-direction:column;background:#14181F;color:#F8FAFC;font-family:Segoe UI,system-ui,sans-serif">' +
    '<div style="font-size:26px;font-weight:600">FinWise <span style="color:#FFB627">AI</span></div><div style="margin-top:10px;color:#94A3B8;font-size:13px">Starting…</div></body>'))
}

function openEnvFile() {
  const f = path.join(dataDir(), 'finwise.env')
  if (!fs.existsSync(f)) {
    fs.mkdirSync(dataDir(), { recursive: true })
    fs.writeFileSync(f, [
      '# Advanced FinWise AI settings. Restart the app after editing.',
      '# Use PostgreSQL instead of the built-in SQLite database:',
      '#DATABASE_URL=postgres://finwise:finwise@localhost:5432/finwise',
      '# Enable AI answers (openai | groq | openrouter | anthropic | gemini | ollama):',
      '#AI_PROVIDER=openai',
      '#AI_API_KEY=',
      '#AI_MODEL=',
      '',
    ].join('\n'))
  }
  shell.openPath(f)
}

function buildMenu() {
  Menu.setApplicationMenu(Menu.buildFromTemplate([
    { label: 'File', submenu: [
      { label: 'Open data folder', click: () => shell.openPath(dataDir()) },
      { label: 'Advanced settings (finwise.env)…', click: openEnvFile },
      { type: 'separator' }, { role: 'quit' }] },
    { role: 'editMenu' },
    { label: 'View', submenu: [{ role: 'reload' }, { role: 'togglefullscreen' }, { role: 'resetZoom' }, { role: 'zoomIn' }, { role: 'zoomOut' },
      ...(app.isPackaged ? [] : [{ role: 'toggleDevTools' }])] },
    { label: 'Help', submenu: [{ label: 'API documentation', click: () => shell.openExternal(`http://127.0.0.1:${port}/api/docs/`) },
      { label: `FinWise AI ${app.getVersion()}`, enabled: false }] },
  ]))
}

function createWindow() {
  win = new BrowserWindow({
    width: 1360, height: 860, minWidth: 900, minHeight: 600, show: false, backgroundColor: '#14181F', title: 'FinWise AI',
    icon: path.join(__dirname, 'build', 'icon.png'),
    webPreferences: { preload: path.join(__dirname, 'preload.js'), contextIsolation: true, nodeIntegration: false, sandbox: true },
  })
  const origin = `http://127.0.0.1:${port}`
  win.webContents.setWindowOpenHandler(({ url }) => { shell.openExternal(url); return { action: 'deny' } })
  win.webContents.on('will-navigate', (e, url) => { if (!url.startsWith(origin)) { e.preventDefault(); shell.openExternal(url) } })
  win.once('ready-to-show', () => { splash?.close(); splash = null; win.show() })
  win.on('closed', () => { win = null })
  win.loadURL(origin)
}

async function start() {
  showSplash()
  try {
    port = await freePort()
    const c = backendCommand(port)
    backend = spawn(c.cmd, c.args, { cwd: c.cwd, env: { ...process.env, ...c.env }, windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'] })
    let log = ''
    backend.stdout.on('data', (d) => { log = (log + d).slice(-4000) })
    backend.stderr.on('data', (d) => { log = (log + d).slice(-4000) })
    backend.on('error', (err) => { log += `\n${err.message}` })
    backend.on('exit', (code) => {
      if (!quitting && code !== 0 && code !== null) {
        dialog.showErrorBox('FinWise AI stopped', `The local server exited (code ${code}).\n\n${log.slice(-1200)}`)
        app.quit()
      }
    })
    await waitForHealth(port)
    buildMenu()
    createWindow()
  } catch (err) {
    splash?.close()
    dialog.showErrorBox('FinWise AI could not start', String(err.message || err))
    app.quit()
  }
}

if (!app.requestSingleInstanceLock()) {
  app.quit()
} else {
  app.on('second-instance', () => { if (win) { if (win.isMinimized()) win.restore(); win.focus() } })
  app.whenReady().then(start)
  app.on('before-quit', () => { quitting = true; stopBackend() })
  app.on('will-quit', stopBackend)
  app.on('window-all-closed', () => app.quit())
}
