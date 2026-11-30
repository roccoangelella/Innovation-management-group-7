"""Supplement the Step 3 PROD export without overwriting existing files.

Run from repository root in TIP:
    python src/step3_supplement.py
"""
import csv
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from step3_extract import digest


def main():
    source = Path("data/final/humanoid_patents_final.csv")
    original = Path("data/step3_local")
    out = Path("data/step3_local_supplement")
    m = json.loads((original / "extraction_manifest.json").read_text())
    if m["environment"] != "PROD" or digest(source) != m["source_sha256"]:
        raise ValueError("Original export and current source do not match")
    with source.open(encoding="utf-8-sig", newline="") as f:
        ids = [int(x["docdb_family_id"]) for x in csv.DictReader(f)]
    if not ids or min(ids) <= 0 or len(set(ids)) != len(ids):
        raise ValueError("Invalid source family IDs")
    if len(ids) != m["input_families"]:
        raise ValueError("Input family count mismatch")
    if out.exists() or out.with_suffix(".zip").exists():
        raise FileExistsError("Keep prior output; choose a fresh directory")
    from epo.tipdata.patstat import PatstatClient
    client = PatstatClient(env="PROD")
    out.mkdir(parents=True)
    scope = ",".join(map(str, sorted(ids)))
    a = f"SELECT * FROM tls201_appln WHERE docdb_family_id IN ({scope})"
    queries = {
        "family_types": (
            "docdb_family_id ipr_type n_applications earliest_filing_year",
            f"SELECT docdb_family_id,ipr_type,COUNT(DISTINCT appln_id) AS n_applications,MIN(earliest_filing_year) AS earliest_filing_year FROM ({a}) a GROUP BY docdb_family_id,ipr_type"),
        "ipc": (
            "docdb_family_id appln_id ipc_class_symbol",
            f"SELECT DISTINCT a.docdb_family_id,a.appln_id,i.ipc_class_symbol FROM ({a}) a JOIN tls209_appln_ipc i ON i.appln_id=a.appln_id WHERE a.ipr_type='PI'"),
    }
    tables = {}
    for name, (cols, sql) in queries.items():
        path = out / (name + ".csv")
        fields = cols.split()
        n = 0
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            for row in client.sql_query_iterator(sql, use_legacy_sql=False):
                writer.writerow({k: row[k] for k in fields})
                n += 1
        tables[path.name] = {"rows": n, "sha256": digest(path)}
        print(name, n, flush=True)
        if n == 0:
            raise RuntimeError("Unexpected empty table: " + name)
    (out / "supplement_manifest.json").write_text(json.dumps({
        "environment": "PROD", "edition_as_declared_in_original": m["edition"],
        "source_sha256": digest(source), "original_manifest_sha256": digest(original/"extraction_manifest.json"),
        "extracted_at": datetime.now(timezone.utc).isoformat(), "tables": tables,
    }, indent=2))
    print("Download:", shutil.make_archive(str(out), "zip", out))


if __name__ == "__main__":
    main()
