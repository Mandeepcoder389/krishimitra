"""KrishiMitra — Pure Python Setup Script (replaces setup.bat & start.bat).

Creates .venv, installs requirements.txt, prepares .env safely, checks Laragon
MySQL connectivity, creates the database if missing, and initializes tables.

Usage:
    python setup.py
    python run.py
"""
from __future__ import annotations

import os
import secrets
import shutil
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
VENV_DIR = BASE_DIR / ".venv"
VENV_PY = VENV_DIR / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
ENV_FILE = BASE_DIR / ".env"
ENV_EXAMPLE = BASE_DIR / ".env.example"


def run_step(label: str, cmd: list[str]) -> None:
    print(f"[INFO] {label}...")
    result = subprocess.run(cmd, cwd=str(BASE_DIR))
    if result.returncode != 0:
        print(f"[ERROR] Failed: {label}")
        raise SystemExit(result.returncode)


def ensure_venv() -> Path:
    if not VENV_PY.exists():
        run_step("Creating virtual environment in .venv", [sys.executable, "-m", "venv", str(VENV_DIR)])
    else:
        print("[OK] Virtual environment already exists at .venv")
    return VENV_PY


def install_requirements(venv_py: Path) -> None:
    run_step("Upgrading pip", [str(venv_py), "-m", "pip", "install", "--upgrade", "pip", "--quiet"])
    run_step("Installing dependencies from requirements.txt", [str(venv_py), "-m", "pip", "install", "-r", "requirements.txt"])
    print("[OK] Dependencies installed.")


def ensure_env() -> None:
    if ENV_FILE.exists():
        print("[OK] Existing .env preserved (not overwritten).")
        return
    if not ENV_EXAMPLE.exists():
        print("[WARN] .env.example not found; skipping .env creation.")
        return
    text = ENV_EXAMPLE.read_text(encoding="utf-8")
    text = text.replace("replace_with_a_64_char_random_hex_secret", secrets.token_hex(32))
    ENV_FILE.write_text(text, encoding="utf-8")
    print("[OK] Created .env with a fresh SECRET_KEY.")


def init_database(venv_py: Path) -> None:
    code = (
        "import os, pymysql; from dotenv import load_dotenv; load_dotenv(); "
        "host=os.getenv('DB_HOST','127.0.0.1'); port=int(os.getenv('DB_PORT','3306')); "
        "user=os.getenv('DB_USER','root'); pw=os.getenv('DB_PASSWORD',''); "
        "dbn=os.getenv('DB_NAME','krishimitra_ai'); "
        "c=pymysql.connect(host=host,port=port,user=user,password=pw,charset='utf8mb4',connect_timeout=5); "
        "cur=c.cursor(); cur.execute(f'CREATE DATABASE IF NOT EXISTS `{dbn}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci'); "
        "c.commit(); c.close(); print(f'[OK] MySQL connected and database `{dbn}` is ready.')"
    )
    run_step("Verifying MySQL and preparing database", [str(venv_py), "-c", code])

    env = os.environ.copy()
    env["FLASK_APP"] = "run.py"
    if (BASE_DIR / "migrations" / "env.py").exists():
        subprocess.run([str(venv_py), "-m", "flask", "db", "upgrade"], cwd=str(BASE_DIR), env=env)
    subprocess.run([str(venv_py), "-m", "flask", "init-db"], cwd=str(BASE_DIR), env=env, check=True)


def main() -> None:
    print("=" * 60)
    print("  KrishiMitra — Python Setup")
    print("=" * 60)
    venv_py = ensure_venv()
    install_requirements(venv_py)
    ensure_env()
    init_database(venv_py)
    print("\n" + "=" * 60)
    print("  Setup complete! Start the app anytime with:")
    print("      python run.py")
    print("  URL: http://127.0.0.1:5000")
    print("=" * 60)


if __name__ == "__main__":
    main()
