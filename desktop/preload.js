const { contextBridge } = require('electron')
// Lets the web app know it runs inside the Windows app (hides browser-only install prompts, skips the service worker).
contextBridge.exposeInMainWorld('finwiseDesktop', { isDesktop: true, platform: process.platform })
