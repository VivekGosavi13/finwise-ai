# FinWise AI - Windows desktop app

Electron shell + the Django backend packaged with PyInstaller. See [../docs/WINDOWS_APP.md](../docs/WINDOWS_APP.md).

```powershell
cd desktop
.\build-windows.ps1        # produces release\FinWise-AI-Setup-1.0.0.exe
```
Developer mode (no packaging, uses system Python): build the frontend once (`cd ..\frontend; npm install; npm run build`), then `cd ..\desktop; npm install; npm start`.
