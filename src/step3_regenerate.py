"""Regenerate the three Step 3 PATSTAT archives from the pinned 7,102-family corpus.

Run from the authenticated EPO TIP repository:
    python src/step3_regenerate.py --edition "2026 Autumn" --last-year 2025

Use the actual PATSTAT edition available in TIP. Never commit the output.
"""
import argparse
import hashlib
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from step3_review_extract import PIN, SOURCE

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_HASH = "de06e29a8c9053a80183ee3ed2e739d6e552892c528f8b93cb348adc70fc6132"
ARCHIVES = (
    "step3_local.zip",
    "step3_local_supplement.zip",
    "step3_local_review.zip",
)


def regenerate(edition, last_year):
    # A fresh workspace inside the Git clone preserves earlier extracts and
    # allows the review extractor to resolve the pinned Git commit.
    work = Path(tempfile.mkdtemp(prefix="step3_recovery_", dir=ROOT / "data"))
    source = work / SOURCE
    source.parent.mkdir(parents=True)
    raw = subprocess.check_output(["git", "show", f"{PIN}:{SOURCE}"], cwd=ROOT)
    if hashlib.sha256(raw).hexdigest() != EXPECTED_HASH:
        raise ValueError("Pinned corpus does not match the reviewed Step 3 source")
    source.write_bytes(raw)

    def run(script, *args):
        subprocess.run(
            [sys.executable, "-u", str(ROOT / "src" / script), *args],
            cwd=work, check=True,
        )

    print("Working directory:", work, flush=True)
    run("step3_extract.py", "--edition", edition, "--last-year", str(last_year))
    run("step3_supplement.py")
    run("step3_review_extract.py")

    # The archive contains only the three extraction ZIPs, not the source
    # abstracts, working directories or credentials.
    bundle = work / "Step3_PATSTAT_Recovery.zip"
    with zipfile.ZipFile(bundle, "x", compression=zipfile.ZIP_STORED) as out:
        for name in ARCHIVES:
            archive = work / "data" / name
            with zipfile.ZipFile(archive) as z:
                if z.testzip() is not None:
                    raise ValueError(f"Corrupted archive: {name}")
            out.write(archive, arcname=name)
    print("\nUpload this file privately:", bundle, flush=True)
    return bundle


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edition", required=True)
    parser.add_argument("--last-year", type=int, default=2025)
    args = parser.parse_args()
    regenerate(args.edition, args.last_year)
