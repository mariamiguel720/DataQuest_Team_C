"""Rebuild everything from the supplied data folder: tables, checks, models, rule baselines, both tests.

Run:  python run.py --data PATH_TO_SUPPLIED_FOLDER      then: streamlit run app/streamlit_app.py
"""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True, help="supplied data folder")
    data = str(Path(ap.parse_args().data).expanduser().resolve())
    for step, args in (("prepare", ["--data", data]), ("audit", ["--data", data]), ("model", []), ("sizes", [])):
        print(f"\n=== {step}", flush=True)
        subprocess.run([sys.executable, str(ROOT / "src" / f"{step}.py"), *args], check=True)
    print("\nDone. Start the app with: streamlit run app/streamlit_app.py")
