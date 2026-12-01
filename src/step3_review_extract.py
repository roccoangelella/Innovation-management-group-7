"""Post-review evidence export in authenticated TIP PROD. No writes to PATSTAT.

Run from repository root: python src/step3_review_extract.py
Existing exports are read-only; outputs are local and ignored by Git.
"""
import argparse
import csv
import hashlib
import io
import json
import shutil
import subprocess
import zipfile
from datetime import datetime, timezone
from pathlib import Path

PIN = "99db48eb1397503342c0863118e82fdad4a0b0ac"
SOURCE = "data/final/humanoid_patents_final.csv"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read_original(path):
    path = Path(path)
    if path.is_dir():
        def read(n):
            return (path / n).read_bytes()
    else:
        def read(n):
            with zipfile.ZipFile(path) as z:
                return z.read(n)
    raw = read("extraction_manifest.json")
    m = json.loads(raw)
    if m.get("environment") != "PROD":
        raise ValueError("Original manifest is not PROD")
    for name in ("sector_families.csv", "applications.csv"):
        b = read(name)
        entry = m["tables"][name]
        if sha(b) != entry["sha256"]:
            raise ValueError("Original table checksum mismatch: " + name)
        rows = list(csv.DictReader(io.StringIO(b.decode("utf-8-sig"), newline="")))
        if len(rows) != entry["rows"]:
            raise ValueError("Original table row count mismatch: " + name)
    ids = [int(x["docdb_family_id"]) for x in csv.DictReader(io.StringIO(read("sector_families.csv").decode("utf-8-sig"), newline=""))]
    if not ids or min(ids) <= 0 or len(set(ids)) != len(ids) or len(ids) != m["input_families"]:
        raise ValueError("Invalid original IDs")
    return m, sha(raw), ids


def verify_source(m, ids):
    raw = subprocess.check_output(["git", "show", PIN + ":" + SOURCE])
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline="")))
    got = [int(x["docdb_family_id"]) for x in rows]
    if sha(raw) != m["source_sha256"] or len(set(got)) != len(got) or set(got) != set(ids):
        raise ValueError("Pinned CSV hash or ID set does not match original extraction")
    return raw, rows


def queries(ids):
    if not ids or any(type(i) is not int or i <= 0 for i in ids) or len(ids) != len(set(ids)):
        raise ValueError("Invalid family scope")
    s = ",".join(map(str, sorted(ids)))
    target = f"SELECT * FROM tls201_appln WHERE docdb_family_id IN ({s})"
    links = f"SELECT DISTINCT docdb_family_id AS citing_family,cited_docdb_family_id AS cited_family FROM tls228_docdb_fam_citn WHERE cited_docdb_family_id IN ({s}) AND docdb_family_id>0 AND docdb_family_id<>cited_docdb_family_id"
    # Separate paths are essential: cited_appln_id can be an independent citation.
    common = "t.pat_publn_id AS citing_publn,t.citn_replenished,t.citn_id,t.citn_origin,t.cited_pat_publn_id,t.cited_appln_id,u.publn_date AS citing_date,u.publn_auth AS citing_office,b.docdb_family_id AS citing_family,a.docdb_family_id AS cited_family,a.appln_id AS target_appln_id,a.ipr_type AS target_ipr_type"
    after = " JOIN tls211_pat_publn u ON u.pat_publn_id=t.pat_publn_id JOIN tls201_appln b ON b.appln_id=u.appln_id WHERE b.docdb_family_id>0 AND b.docdb_family_id<>a.docdb_family_id"
    pub = f"SELECT DISTINCT {common},'publication' AS citation_path FROM ({target}) a JOIN tls211_pat_publn p ON p.appln_id=a.appln_id JOIN tls212_citation t ON t.cited_pat_publn_id=p.pat_publn_id" + after
    app = f"SELECT DISTINCT {common},'application' AS citation_path FROM ({target}) a JOIN tls212_citation t ON t.cited_appln_id=a.appln_id" + after
    citation_cols = "citing_publn citn_replenished citn_id citn_origin cited_pat_publn_id cited_appln_id citing_date citing_office citing_family cited_family target_appln_id target_ipr_type citation_path"
    return {
        "all_members": ("appln_id docdb_family_id appln_auth appln_nr appln_kind ipr_type receiving_office appln_filing_date earliest_filing_date earliest_filing_id earliest_publn_date earliest_pat_publn_id internat_appln_id int_phase nat_phase reg_phase granted nb_applicants",
                        f"SELECT appln_id,docdb_family_id,appln_auth,appln_nr,appln_kind,ipr_type,receiving_office,appln_filing_date,earliest_filing_date,earliest_filing_id,earliest_publn_date,earliest_pat_publn_id,internat_appln_id,int_phase,nat_phase,reg_phase,granted,nb_applicants FROM ({target}) a"),
        "publication_dates_grants": ("docdb_family_id appln_id pat_publn_id publn_auth publn_nr publn_kind publn_date publn_first_grant",
                        f"SELECT a.docdb_family_id,a.appln_id,p.pat_publn_id,p.publn_auth,p.publn_nr,p.publn_kind,p.publn_date,p.publn_first_grant FROM ({target}) a JOIN tls211_pat_publn p ON p.appln_id=a.appln_id"),
        "priority_dates": ("appln_id prior_appln_id priority_date",
                        f"SELECT DISTINCT a.appln_id,r.prior_appln_id,b.appln_filing_date AS priority_date FROM ({target}) a JOIN tls204_appln_prior r ON r.appln_id=a.appln_id LEFT JOIN tls201_appln b ON b.appln_id=r.prior_appln_id"),
        "citation_publication_path": (citation_cols, pub),
        "citation_application_path": (citation_cols, app),
        "family_citation_pairs": ("citing_family cited_family", links),
        "application_counts": ("docdb_family_id ipr_type n", f"SELECT docdb_family_id,ipr_type,COUNT(DISTINCT appln_id) AS n FROM ({target}) a GROUP BY docdb_family_id,ipr_type"),
        "forward_counts": ("cited_family n", f"SELECT cited_family,COUNT(DISTINCT citing_family) AS n FROM ({links}) l GROUP BY cited_family"),
    }


def export(original, out, client=None):
    m, mh, ids = read_original(original)
    raw, rows = verify_source(m, ids)
    out = Path(out)
    if out.exists() or Path(str(out)+".zip").exists():
        raise FileExistsError("Use a fresh output directory")
    out.mkdir(parents=True)
    # No abstracts or source CSV copied into the archive.
    path = out / "source_ids.csv"
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["docdb_family_id","query_origin"])
        w.writeheader()
        w.writerows({"docdb_family_id":x["docdb_family_id"], "query_origin":x.get("query_origin","")} for x in rows)
    manifest = {"environment":"PROD", "edition_declared_in_original":m["edition"],
        "edition_independently_authenticated":False, "last_complete_year":m["last_complete_year"],
        "source_commit":PIN, "source_sha256":sha(raw), "source_id_count":len(ids),
        "source_exact_id_match":True, "original_manifest_sha256":mh,
        "extracted_at":datetime.now(timezone.utc).isoformat(),
        "tables":{"source_ids.csv":{"rows":len(rows),"sha256":sha(path.read_bytes())}}}
    if client is None:
        from epo.tipdata.patstat import PatstatClient
        client = PatstatClient(env="PROD")
    for name, (fields, sql) in queries(ids).items():
        print("Extracting", name, flush=True)
        columns = fields.split()
        (out/(name+".sql")).write_text(sql, encoding="utf-8")
        path = out/(name+".csv")
        n = 0
        with path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=columns)
            writer.writeheader()
            for row in client.sql_query_iterator(sql, use_legacy_sql=False):
                writer.writerow({k:row[k] for k in columns})
                n += 1
        manifest["tables"][path.name] = {"rows":n,"sha256":sha(path.read_bytes())}
        print(name, n, flush=True)
        if name in {"all_members","publication_dates_grants","application_counts"} and not n:
            raise RuntimeError("Unexpected empty required table: "+name)
    (out/"review_manifest.json").write_text(json.dumps(manifest, indent=2),encoding="utf-8")
    print("Upload privately:", shutil.make_archive(str(out),"zip",out))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--original", default="data/step3_local.zip")
    p.add_argument("--out", default="data/step3_local_review")
    a = p.parse_args()
    export(a.original,a.out)
