"""Package the pinned source CSV and reconcile source_query with IPR types locally.

No TIP/PATSTAT queries. Run in the cloned repository:
    python src/step3_source_audit.py
"""
import argparse
import csv
import hashlib
import io
import json
import subprocess
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

PIN = "99db48eb1397503342c0863118e82fdad4a0b0ac"
SOURCE = "data/final/humanoid_patents_final.csv"
EXPECTED = "de06e29a8c9053a80183ee3ed2e739d6e552892c528f8b93cb348adc70fc6132"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def rows(raw):
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline="")))


def build(raw, review, output):
    if sha(raw) != EXPECTED:
        raise ValueError("Pinned CSV SHA mismatch")
    src = rows(raw)
    ids = {int(r["docdb_family_id"]) for r in src}
    origins = Counter(r["source_query"] for r in src)
    if len(src) != 7102 or len(ids) != len(src) or origins != {"original_64_cpc": 3116, "novel_v3": 3986}:
        raise ValueError("Source family counts or origins mismatch")
    with zipfile.ZipFile(review) as z:
        manifest = json.loads(z.read("review_manifest.json"))
        if manifest["source_sha256"] != EXPECTED or manifest["source_commit"] != PIN:
            raise ValueError("Review source does not match pinned corpus")
        checked = {}
        for name in ("source_ids.csv", "application_counts.csv"):
            b = z.read(name)
            if sha(b) != manifest["tables"][name]["sha256"]:
                raise ValueError("Review table hash mismatch: " + name)
            checked[name] = rows(b)
            if len(checked[name]) != manifest["tables"][name]["rows"]:
                raise ValueError("Review table row count mismatch: " + name)
        if {int(r["docdb_family_id"]) for r in checked["source_ids.csv"]} != ids:
            raise ValueError("Review IDs do not match")
        types = defaultdict(set)
        for r in checked["application_counts.csv"]:
            types[int(r["docdb_family_id"])].add(r["ipr_type"].strip())
    summary = Counter()
    b = io.StringIO(newline="")
    writer = csv.writer(b)
    writer.writerow(["docdb_family_id", "source_query", "ipr_types_in_PATSTAT", "scope"])
    for row in src:
        i = int(row["docdb_family_id"])
        observed = types[i]
        scope = "PI" if "PI" in observed else "+".join(sorted(observed)) or "UNMATCHED"
        summary[(row["source_query"], scope)] += 1
        writer.writerow([i, row["source_query"], "+".join(sorted(observed)), scope])
    report = {"source_commit":PIN, "source_sha256":EXPECTED, "families":len(src),
              "review_zip_sha256":sha(Path(review).read_bytes()),
              "counts":[{"source_query":a,"scope":c,"families":n} for (a,c),n in sorted(summary.items())]}
    output = Path(output)
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "x", zipfile.ZIP_DEFLATED) as z:
        z.writestr("humanoid_patents_final.csv", raw)
        z.writestr("source_scope.csv", b.getvalue())
        z.writestr("source_audit_manifest.json", json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    print("Upload privately:", output)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--review", default="data/step3_local_review.zip")
    p.add_argument("--out", default="data/step3_local_source_audit.zip")
    a = p.parse_args()
    build(subprocess.check_output(["git", "show", PIN + ":" + SOURCE]), a.review, a.out)
