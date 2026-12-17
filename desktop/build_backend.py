"""Package the Django backend (+ built React app) into a self-contained folder with PyInstaller.
Run from anywhere:  python desktop/build_backend.py     (Windows, macOS or Linux; builds for the OS you run it on)
Output: desktop/backend-dist/finwise-server/ (contains finwise-server[.exe])."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND, FRONTEND, OUT = ROOT / "backend", ROOT / "frontend", Path(__file__).resolve().parent / "backend-dist"
SEP = os.pathsep


def run(cmd, cwd=None, env=None):
    print(">", " ".join(map(str, cmd)))
    subprocess.run(cmd, cwd=cwd, env=env, check=True)


def main():
    npm = "npm.cmd" if os.name == "nt" else "npm"
    if not (FRONTEND / "node_modules").exists():
        run([npm, "install"], cwd=FRONTEND)
    run([npm, "run", "build"], cwd=FRONTEND)

    env = dict(os.environ, FINWISE_DESKTOP="1", DJANGO_SETTINGS_MODULE="config.settings",
               FINWISE_DATA_DIR=str(OUT / "_tmp_data"))
    shutil.rmtree(BACKEND / "staticfiles", ignore_errors=True)
    run([sys.executable, "manage.py", "collectstatic", "--no-input", "-v", "0"], cwd=BACKEND, env=env)

    collect_all = ["rest_framework", "rest_framework_simplejwt", "drf_spectacular", "drf_spectacular_sidecar", "django_filters",
                   "corsheaders", "whitenoise", "reportlab", "psycopg", "psycopg_binary", "certifi", "waitress"]
    collect_sub = ["apps", "config", "django.contrib", "django.templatetags", "django.db.backends.sqlite3", "django.db.backends.postgresql"]
    args = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", "--name", "finwise-server",
            "--distpath", str(OUT), "--workpath", str(OUT / "_build"), "--specpath", str(OUT / "_build"),
            "--paths", str(BACKEND),
            "--add-data", f"{BACKEND / 'staticfiles'}{SEP}staticfiles",
            "--add-data", f"{FRONTEND / 'dist'}{SEP}frontend_dist",
            "--exclude-module", "tkinter"]
    for m in collect_all:
        args += ["--collect-all", m]
    for m in collect_sub:
        args += ["--collect-submodules", m]
    for m in ["dotenv", "dj_database_url", "PIL", "yaml", "uritemplate", "jsonschema", "inflection", "requests"]:
        args += ["--hidden-import", m]
    args += [str(BACKEND / "desktop_server.py")]
    shutil.rmtree(OUT / "finwise-server", ignore_errors=True)
    run(args, cwd=BACKEND, env=env)
    shutil.rmtree(OUT / "_tmp_data", ignore_errors=True)
    shutil.rmtree(BACKEND / "staticfiles", ignore_errors=True)
    print(f"\nBackend bundle ready: {OUT / 'finwise-server'}")


if __name__ == "__main__":
    main()
