/* Developer tool: launches the real Electron shell (main.js), signs in as the demo user and saves screenshots.
 *   xvfb-run -a npx electron --no-sandbox tools/capture.js <userDataDir> <outDir>
 * Requires a seeded data folder (see docs/WINDOWS_APP.md, "Screenshots"). */
const { app } = require('electron')
const fs = require('node:fs')
const path = require('node:path')

const [userData, outDir] = process.argv.slice(-2)
app.setPath('userData', userData)
fs.mkdirSync(outDir, { recursive: true })
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

app.on('browser-window-created', (_e, win) => {
  win.webContents.once('did-finish-load', async () => {
    const url = win.webContents.getURL()
    if (!url.startsWith('http://127.0.0.1')) return
    const origin = new URL(url).origin
    win.setSize(1360, 860)
    try {
      await win.webContents.executeJavaScript(`fetch('/api/auth/login/',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({email:'demo@finwise.ai',password:'Demo@12345'})}).then(r=>r.json()).then(d=>{localStorage.setItem('fw_access',d.access);localStorage.setItem('fw_refresh',d.refresh);return !!d.access})`)
      const shots = [['dashboard', '/'], ['transactions', '/transactions'], ['budgets', '/budgets'], ['goals', '/goals'], ['reports', '/reports'], ['recurring', '/recurring'], ['assistant', '/assistant']]
      for (const [name, route] of shots) {
        await win.loadURL(origin + route)
        await sleep(3500)
        if (name === 'assistant') {
          await win.webContents.executeJavaScript(`(async()=>{const i=document.querySelector('input[aria-label="Ask a question"]');const set=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;set.call(i,'How can I reduce my monthly expenses?');i.dispatchEvent(new Event('input',{bubbles:true}));await new Promise(r=>setTimeout(r,200));document.querySelector('form button[aria-label="Send"]').click();})()`)
          await sleep(3500)
        }
        const img = await win.webContents.capturePage()
        fs.writeFileSync(path.join(outDir, `${name}.png`), img.toPNG())
        console.log('captured', name)
      }
      console.log('DONE')
    } catch (err) { console.log('CAPTURE_ERROR', err.message) }
    app.quit()
  })
})
require('../main.js')
