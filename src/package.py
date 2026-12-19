"""Build submission/ArteDrink_platform.zip: source and instructions, no data.

Run:  python src/package.py

Only the files listed here go in. Tables and pickles hold customer sales, so they stay out:
README.md explains how to rebuild them from the supplied folder.
"""
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INCLUDE = ["README.md", "requirements.txt", ".streamlit/config.toml", "run.py", "src/*.py", "app/*.py", "tests/*.py",
           "artifacts/metrics.json", "presentation/ArteDrink_KPI_dictionary.xlsx"]


def main():
    out = ROOT / "submission" / "ArteDrink_platform.zip"
    out.parent.mkdir(exist_ok=True)
    files = sorted({f for pattern in INCLUDE for f in ROOT.glob(pattern)})
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(f, Path("ArteDrink_platform") / f.relative_to(ROOT))
    print(f"{out.relative_to(ROOT)}: {len(files)} files, {out.stat().st_size / 1e3:,.0f} kB, no data")


if __name__ == "__main__":
    main()
