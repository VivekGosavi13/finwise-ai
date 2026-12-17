# FinWise AI as a Windows app

The desktop edition is a normal Windows program: extract the zip, double-click **FinWise AI.exe** (or a shortcut to it) and a window opens.
No Python, Node or PostgreSQL is needed on the machine that *uses* it.

```
FinWise AI.exe (Electron window)
   └─ starts finwise-server.exe (Django + waitress, bundled with PyInstaller) on 127.0.0.1:<free port>
         ├─ serves the React app and the REST API
         └─ stores data in  %APPDATA%\FinWise AI\data\   (finwise.sqlite3, secret.key, media\)
```
Everything is local: nothing leaves the PC unless you enable an AI provider. The server only listens on `127.0.0.1`.

## Build the app (on Windows)
**Prerequisites:** Python **3.12 or 3.13** (recommended for PyInstaller wheel support), Node.js 18+, and either Windows *Developer Mode* ON or an
Administrator PowerShell (electron-builder creates symlinks while unpacking its tools).

```powershell
cd finwise-ai\desktop
.\build-windows.ps1
```
Result: `desktop\release\win-unpacked\` is the runnable app folder (`FinWise AI.exe` plus its `resources`, `locales` and DLL files).
To share it, zip the whole `win-unpacked` folder. Users extract it fully and run `FinWise AI.exe`; it must stay next to its `resources` folder.
The build takes a few minutes the first time. It runs: `npm run build` (React) → `collectstatic` → PyInstaller (`build_backend.py`) → electron-builder.

> **Note:** the NSIS installer step (`FinWise-AI-Setup-1.0.0.exe`) can fail with `Access is denied` when antivirus or Windows locks electron-builder's download cache. If that happens, the `win-unpacked` folder is still complete and is what the releases ship. You can also run `npx electron-builder --win zip --config.win.signAndEditExecutable=false` to produce a zip directly.

**Without packaging (developer mode):** `cd frontend && npm install && npm run build`, then `cd ..\desktop && npm install && npm start`
(the shell runs `backend\desktop_server.py` with your system Python; set `FINWISE_PYTHON` to choose the interpreter, and install `backend\requirements-desktop.txt` first).

## Using it
- First launch creates the database automatically. Register a local account (it never leaves your PC). Optional demo data is *not* included.
- **File ▸ Open data folder** shows where your data lives. **Back up** by copying that folder (or use *Settings ▸ JSON backup* inside the app).
- **File ▸ Advanced settings** opens `finwise.env`: set `DATABASE_URL` to use PostgreSQL instead of SQLite, or `AI_PROVIDER` / `AI_API_KEY` to enable AI answers. Restart the app after editing.
- Removing the app keeps your data folder (`deleteAppDataOnUninstall: false` for the installer build). Delete `%APPDATA%\FinWise AI` manually to erase everything.
- Password-reset emails are not available in the offline desktop edition (no SMTP). If you forget your password, set a new one by running the server command shown under *Troubleshooting* or restore from backup. (Planned improvement: local recovery key.)

## Troubleshooting
| Problem | Fix |
|---|---|
| Windows SmartScreen: "Windows protected your PC" | The app is **not code-signed** (certificates cost money). Click *More info ▸ Run anyway*. Sign the `.exe` with a certificate for public distribution. |
| Antivirus flags `finwise-server.exe` | Common false positive for PyInstaller bundles. Add an exclusion, or sign the binaries. |
| App shows an error dialog on start | The dialog includes the server's last log lines. Ensure nothing else blocks local loopback connections. |
| `electron-builder` fails with *Cannot create symbolic link* | Enable Developer Mode or run PowerShell as Administrator. |
| PyInstaller / pip errors on Python 3.14 | Use Python 3.12 or 3.13 for the *build* machine. |
| Window opens but is blank | View ▸ Reload; if it persists check `%APPDATA%\FinWise AI\data` is writable. |

## What was and was not verified
Verified on Linux in the development sandbox: the PyInstaller bundle starts from a clean environment, migrates a new database, serves the SPA + API
(registration, transactions, dashboard, assistant, PDF export, CSV import), keeps data and the generated secret key across restarts; and the real
Electron shell (`main.js`) launched the bundle under a virtual display and rendered the app (screenshots in `docs/screenshots` were captured this way).
**Verified on Windows 10:** the build produces a working `win-unpacked` app. The NSIS installer step can fail with `Access is denied` when antivirus locks electron-builder's cache, so the zip of `win-unpacked` is the supported distribution. The scripts use only cross-platform PyInstaller/electron-builder features, but expect to fix small environment-specific issues on your first Windows build.

## Screenshots tool
`desktop/tools/capture.js` drives the real app and saves screenshots (used for `docs/screenshots`):
`xvfb-run -a npx electron --no-sandbox tools/capture.js <userDataDir> <outDir>` (Linux/CI) with a seeded data folder.
