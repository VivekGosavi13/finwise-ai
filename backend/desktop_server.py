"""Entry point for the packaged Windows app: prepares the data folder, migrates the database and serves
the API + built frontend on 127.0.0.1 using waitress. Launched by the Electron shell (or run directly)."""
import argparse
import os
import sys
from pathlib import Path


def resource_dir():
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--data-dir", default=os.environ.get("FINWISE_DATA_DIR") or str(Path.home() / "FinWiseAI"))
    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    os.environ["FINWISE_DESKTOP"] = "1"
    os.environ["FINWISE_DATA_DIR"] = str(data_dir)
    os.environ.setdefault("FRONTEND_DIST", str(resource_dir() / "frontend_dist"))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    # Optional advanced config (e.g. DATABASE_URL for PostgreSQL, AI_PROVIDER/AI_API_KEY) lives in the data folder.
    from dotenv import load_dotenv
    load_dotenv(data_dir / "finwise.env")

    import django
    django.setup()
    from django.core.management import call_command
    call_command("migrate", interactive=False, verbosity=0)

    from config.wsgi import application
    from waitress import serve
    from whitenoise import WhiteNoise

    static_root = resource_dir() / "staticfiles"
    app = WhiteNoise(application, root=str(static_root), prefix="static/") if static_root.is_dir() else application
    print(f"FINWISE_READY http://127.0.0.1:{args.port}", flush=True)
    serve(app, host="127.0.0.1", port=args.port, threads=8, ident="FinWiseAI")


if __name__ == "__main__":
    main()
