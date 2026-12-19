"""Temporary live verification script for Step 3 on EPO TIP.

Executes src/step3_extract.sql against PATSTAT PROD, writes the raw CSV to
/tmp (outside the repository), runs src/step3_present_value.py, and compares
the resulting present_scores.csv with results/step3/present_scores.csv.
"""
import csv
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from epo.tipdata.patstat import PatstatClient

SQL_PATH = Path("src/step3_extract.sql")
SCRIPT_PATH = Path("src/step3_present_value.py")
REF_SCORES = Path("results/step3/present_scores.csv")
RAW_CSV = Path("/tmp/step3_patstat_families.csv")
OUT_DIR = Path("/tmp/step3_check")


def main() -> None:
    sql = SQL_PATH.read_text(encoding="utf-8")
    print(f"Running {SQL_PATH} on PATSTAT PROD...")
    client = PatstatClient(env="PROD")
    rows = iter(client.sql_query_iterator(sql, use_legacy_sql=False))
    first = next(rows, None)
    if first is None:
        raise RuntimeError("Query returned 0 rows")

    n = 1
    with RAW_CSV.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(first.keys()))
        writer.writeheader()
        writer.writerow(dict(first))
        for row in rows:
            writer.writerow(dict(row))
            n += 1
    print(f"Exported {n:,} rows -> {RAW_CSV} ({RAW_CSV.stat().st_size:,} bytes)")

    print(f"Running {SCRIPT_PATH}...")
    subprocess.run(
        [
            sys.executable,
            str(SCRIPT_PATH),
            str(RAW_CSV),
            "--cutoff",
            "2025-12-31",
            "--start-year",
            "2010",
            "--output",
            str(OUT_DIR),
        ],
        check=True,
    )

    ref = pd.read_csv(REF_SCORES)
    cur = pd.read_csv(OUT_DIR / "present_scores.csv")
    print(f"Shapes -> ref: {ref.shape}, live: {cur.shape}")
    same_cols = list(ref.columns) == list(cur.columns)
    print(f"Columns identical: {same_cols}")

    if ref.shape == cur.shape and same_cols:
        same_ids = bool((ref["lineage_id"] == cur["lineage_id"]).all())
        print(f"Lineage IDs exact order match: {same_ids}")
        num_cols = ref.select_dtypes(include=[np.number]).columns
        diffs = {}
        for col in num_cols:
            a = ref[col].to_numpy(dtype=float)
            b = cur[col].to_numpy(dtype=float)
            nan_mismatch = int((np.isnan(a) != np.isnan(b)).sum())
            both = ~(np.isnan(a) | np.isnan(b))
            max_d = float(np.max(np.abs(a[both] - b[both]))) if both.any() else 0.0
            if nan_mismatch or max_d > 1e-10:
                diffs[col] = (nan_mismatch, max_d)
        if not diffs:
            print("EXACT MATCH: all numeric columns within 1e-10 and zero NaN mismatches.")
        else:
            print("Differences detected (col: (nan_mismatches, max_abs_diff)):")
            for k, v in diffs.items():
                print(f"  {k}: {v}")
            merged = ref.merge(cur, on="lineage_id", suffixes=("_ref", "_live"), how="outer")
            for col in ("present_score", "present_rank", "n_families", "metrics_observed"):
                c_r, c_l = f"{col}_ref", f"{col}_live"
                changed = merged[(merged[c_r].fillna(-999) != merged[c_l].fillna(-999)) & ((merged[c_r] - merged[c_l]).abs().fillna(1) > 1e-6)]
                if not changed.empty:
                    print(f"\nChanged {col} ({len(changed)} rows):")
                    print(changed[["firm_ref", c_r, c_l]].head(20).to_string(index=False))
    else:
        ref_ids = set(ref["lineage_id"])
        cur_ids = set(cur["lineage_id"])
        print("Only in ref:", sorted(ref_ids - cur_ids)[:20])
        print("Only in live:", sorted(cur_ids - ref_ids)[:20])


if __name__ == "__main__":
    main()
