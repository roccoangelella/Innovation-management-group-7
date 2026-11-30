"""Run inside authenticated TIP PROD. Export normalized metadata for retained families."""
import argparse
import csv
import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path


def queries(ids, details=True, legal=False):
    scope = ",".join(map(str, sorted(ids)))
    a = f"SELECT * FROM tls201_appln WHERE ipr_type='PI' AND docdb_family_id IN ({scope})"
    f = f"SELECT DISTINCT docdb_family_id AS citing_family, cited_docdb_family_id AS cited_family FROM tls228_docdb_fam_citn WHERE cited_docdb_family_id IN ({scope}) AND docdb_family_id>0 AND docdb_family_id<>cited_docdb_family_id"
    p = f"SELECT p.pat_publn_id,a.docdb_family_id AS cited_family FROM tls211_pat_publn p JOIN ({a}) a ON a.appln_id=p.appln_id"
    c = f"SELECT DISTINCT t.pat_publn_id AS citing_publn,t.citn_replenished,t.citn_id,t.citn_origin,t.cited_pat_publn_id,p.cited_family,b.docdb_family_id AS citing_family,u.publn_auth AS citing_office,u.publn_date AS citing_date FROM tls212_citation t JOIN ({p}) p ON p.pat_publn_id=t.cited_pat_publn_id JOIN tls211_pat_publn u ON u.pat_publn_id=t.pat_publn_id JOIN tls201_appln b ON b.appln_id=u.appln_id WHERE b.docdb_family_id>0 AND b.docdb_family_id<>p.cited_family"
    q = {
        "applications": ("docdb_family_id appln_id appln_auth appln_kind appln_filing_date appln_filing_year earliest_filing_year earliest_publn_year granted ipr_type", f"SELECT docdb_family_id,appln_id,appln_auth,appln_kind,appln_filing_date,appln_filing_year,earliest_filing_year,earliest_publn_year,granted,ipr_type FROM ({a}) a"),
        "priority_claims": ("appln_id prior_appln_id priority_date", f"SELECT DISTINCT a.appln_id,r.prior_appln_id,b.appln_filing_date AS priority_date FROM ({a}) a JOIN tls204_appln_prior r ON r.appln_id=a.appln_id LEFT JOIN tls201_appln b ON b.appln_id=r.prior_appln_id"),
        "applicants": ("appln_id person_id person_name psn_name han_name psn_sector person_ctry_code applt_seq_nr", f"SELECT DISTINCT a.appln_id,p.person_id,p.person_name,p.psn_name,p.han_name,p.psn_sector,p.person_ctry_code,r.applt_seq_nr FROM ({a}) a JOIN tls207_pers_appln r ON r.appln_id=a.appln_id JOIN tls206_person p ON p.person_id=r.person_id WHERE r.applt_seq_nr>0"),
        "cpc": ("appln_id cpc_class_symbol", f"SELECT DISTINCT a.appln_id,c.cpc_class_symbol FROM ({a}) a JOIN tls224_appln_cpc c ON c.appln_id=a.appln_id"),
        "forward_citations": ("citing_family cited_family", f),
        "citing_family_dates": ("citing_family citing_year", f"SELECT a.docdb_family_id AS citing_family,MIN(CASE WHEN a.earliest_publn_year BETWEEN 1800 AND 2100 THEN a.earliest_publn_year END) AS citing_year FROM tls201_appln a JOIN (SELECT DISTINCT citing_family FROM ({f}) f) x ON x.citing_family=a.docdb_family_id GROUP BY a.docdb_family_id"),
    }
    if details:
        q.update(
            publications=("pat_publn_id cited_family", p),
            detailed_citations=("citing_publn citn_replenished citn_id citn_origin cited_pat_publn_id cited_family citing_family citing_office citing_date", c),
            citation_categories=("citing_publn citn_replenished citn_id citn_categ", f"SELECT DISTINCT c.citing_publn,c.citn_replenished,c.citn_id,k.citn_categ FROM ({c}) c JOIN tls215_citn_categ k ON k.pat_publn_id=c.citing_publn AND k.citn_replenished=c.citn_replenished AND k.citn_id=c.citn_id"),
        )
    if legal:
        q["legal_events"] = ("appln_id event_code fee_country lapse_country lapse_text", f"SELECT DISTINCT a.appln_id,e.event_code,e.fee_country,e.lapse_country,e.lapse_text FROM ({a}) a JOIN tls231_inpadoc_legal_event e ON e.appln_id=a.appln_id WHERE a.appln_auth='EP' AND a.granted='Y' AND e.event_code IN ('PGFP','VSFP','PG25')")
    return {name: (cols.split(), sql) for name, (cols, sql) in q.items()}


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def extract(input_csv, out, edition, last_year, details=True, legal=False):
    from epo.tipdata.patstat import PatstatClient
    source, out = Path(input_csv), Path(out)
    if not edition.strip() or edition == "SET_ACTUAL_RELEASE" or not isinstance(last_year, int) or not 1900 <= last_year <= datetime.now(timezone.utc).year:
        raise ValueError("Set the actual PATSTAT release and last complete observation year")
    with source.open(encoding="utf-8-sig", newline="") as file:
        ids = [int(row["docdb_family_id"]) for row in csv.DictReader(file)]
    if not ids or min(ids) <= 0 or len(ids) != len(set(ids)):
        raise ValueError("Expected unique positive family IDs")
    if out.exists() or Path(str(out) + ".zip").exists():
        raise FileExistsError("Choose a fresh output directory; keep previous or partial extracts")
    out.mkdir(parents=True)
    client = PatstatClient(env="PROD")
    manifest = {"edition": edition, "environment": "PROD", "last_complete_year": last_year,
                "extracted_at": datetime.now(timezone.utc).isoformat(),
                "source_sha256": digest(source), "input_families": len(ids),
                "details": details, "legal_events": legal, "tables": {}}
    path = out / "sector_families.csv"
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["docdb_family_id"])
        writer.writerows((i,) for i in ids)
    manifest["tables"][path.name] = {"rows": len(ids), "sha256": digest(path)}
    for name, (columns, sql) in queries(ids, details, legal).items():
        print("Extracting", name, flush=True)
        path = out / (name + ".csv")
        n = 0
        with path.open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=columns)
            writer.writeheader()
            for row in client.sql_query_iterator(sql, use_legacy_sql=False):
                writer.writerow({k: row[k] for k in columns})
                n += 1
        manifest["tables"][path.name] = {"rows": n, "sha256": digest(path)}
        print(name, n, flush=True)
        if name == "applications" and n == 0:
            raise RuntimeError("No matching PATSTAT applications; check edition and IDs")
    (out / "extraction_manifest.json").write_text(json.dumps(manifest, indent=2))
    return shutil.make_archive(str(out), "zip", out)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("input", nargs="?", default="data/final/humanoid_patents_final.csv")
    p.add_argument("--out", default="data/step3_local")
    p.add_argument("--edition", required=True)
    p.add_argument("--last-year", type=int, required=True)
    p.add_argument("--no-details", action="store_true")
    p.add_argument("--legal", action="store_true")
    a = p.parse_args()
    print(extract(a.input, a.out, a.edition, a.last_year, not a.no_details, a.legal))
