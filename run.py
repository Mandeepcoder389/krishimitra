import os
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
VENV_PYTHON = BASE_DIR / ".venv" / "Scripts" / "python.exe"

# Automatically run inside the project's .venv when launched via plain `python run.py`
if (
    os.getenv("KM_VENV_BOOTSTRAPPED") != "1"
    and VENV_PYTHON.exists()
    and Path(sys.executable).resolve() != VENV_PYTHON.resolve()
):
    env = os.environ.copy()
    env["KM_VENV_BOOTSTRAPPED"] = "1"
    raise SystemExit(subprocess.call([str(VENV_PYTHON), str(Path(__file__).resolve()), *sys.argv[1:]], env=env))


def _check_mysql() -> None:
    import pymysql
    from dotenv import load_dotenv

    load_dotenv(BASE_DIR / ".env")
    host = os.getenv("DB_HOST", "127.0.0.1")
    port = int(os.getenv("DB_PORT", "3306"))
    user = os.getenv("DB_USER", "root")
    password = os.getenv("DB_PASSWORD", "")
    db_name = os.getenv("DB_NAME", "krishimitra_ai")
    try:
        conn = pymysql.connect(host=host, port=port, user=user, password=password, database=db_name, charset="utf8mb4", connect_timeout=4)
        conn.close()
    except Exception as exc:
        print(f"\n[ERROR] Cannot connect to MySQL at {host}:{port}/{db_name}.")
        print(f"        Details: {exc}")
        print("        Please start MySQL in Laragon and run `python run.py` again.\n")
        raise SystemExit(1)


if __name__ == "__main__":
    _check_mysql()
    from app import create_app

    app = create_app()
    host = os.getenv("FLASK_HOST", "127.0.0.1")
    port = int(os.getenv("FLASK_PORT", "5000"))
    debug = os.getenv("FLASK_DEBUG", "1").strip() in ("1", "true", "True")
    use_reloader = os.getenv("FLASK_RELOADER", "0").strip() in ("1", "true", "True")
    print(f" * KrishiMitra running at http://{host}:{port}")
    app.run(host=host, port=port, debug=debug, use_reloader=use_reloader, threaded=True)
else:
    # For WSGI / Flask CLI (`flask db`, `flask create-admin`, etc.)
    from app import create_app

    app = create_app()
