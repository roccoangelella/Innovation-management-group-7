"""Step 0 — patent data extraction. Run in EPO TIP from the repository root.

Preserves verbatim the original 64-CPC SQL and the teammate PATSTAT enrichment
SQL. The V3 novel SQL is optional via --novel-sql. All outputs are DOCDB-family
datasets.
"""
import argparse
import csv
import io
import zipfile
from pathlib import Path

import pandas as pd

ENV = "PROD"  # Change to "TEST" for a trial run on the small test dataset.

CPC_CODES = [
    # A. Humanoid robots and service robots
    "G06N3/008", "B62D57/032", "B62D57/028", "B25J15/0009",
    "B25J11/0005", "B25J11/001", "B25J11/0015", "B25J9/0003",
    "B25J9/0087", "B25J9/1682", "B25J11/0035", "B25J11/008", "B25J11/009",
    # B. Manipulation, mechanisms, control and sensing
    "B25J9/06", "B25J9/08", "B25J9/1025", "B25J9/1075", "B25J9/12",
    "B25J9/1612", "B25J9/162", "B25J9/163", "B25J9/1633",
    "B25J9/1656", "B25J9/1661", "B25J9/1664", "B25J9/1666",
    "B25J9/1674", "B25J9/1689", "B25J9/1694", "B25J9/1697",
    "B25J13/003", "B25J13/082", "B25J13/083", "B25J13/084",
    "B25J13/089", "B25J15/0004", "B25J15/12", "B25J17/02",
    "B25J19/0008", "B25J19/02", "B25J19/06",
    # C. Navigation, human perception, learning and speech
    "B62D57/024", "G05D1/246", "G05D1/435", "G05D1/495", "G05D1/498",
    "G05D1/622", "G05D1/639", "G05D1/642", "G05D1/648", "G05D1/686",
    "G05D1/6895", "G06V40/16", "G06V40/174", "G06V40/20",
    "G06V40/23", "G06V40/25", "G06V40/28", "G06N3/092",
    "G10L15/22", "G10L13/00",
    # D. Exoskeletons and toy robots (included at your request)
    "B25J9/0006", "A63H11/18", "A63H11/00",
]

cpc_filter = " OR ".join(
    f"STARTS_WITH(REPLACE(c.cpc_class_symbol, ' ', ''), '{code}')"
    for code in CPC_CODES
)

CPC_QUERY = f"""
WITH matches AS (
    SELECT DISTINCT
        a.docdb_family_id,
        REPLACE(c.cpc_class_symbol, ' ', '') AS cpc
    FROM tls201_appln AS a
    JOIN tls224_appln_cpc AS c ON a.appln_id = c.appln_id
    WHERE a.ipr_type = 'PI'
      AND a.docdb_family_id > 0
      AND ({cpc_filter})
),
families AS (
    SELECT
        docdb_family_id,
        STRING_AGG(DISTINCT cpc, '; ' ORDER BY cpc) AS matched_cpcs
    FROM matches
    GROUP BY docdb_family_id
),
family_years AS (
    SELECT
        a.docdb_family_id,
        MIN(NULLIF(a.earliest_filing_year, 0)) AS year
    FROM tls201_appln AS a
    JOIN families AS f ON a.docdb_family_id = f.docdb_family_id
    WHERE a.ipr_type = 'PI'
    GROUP BY a.docdb_family_id
),
family_titles AS (
    SELECT
        a.docdb_family_id,
        t.appln_title AS title,
        t.appln_title_lg AS title_language
    FROM tls201_appln AS a
    JOIN families AS f ON a.docdb_family_id = f.docdb_family_id
    JOIN tls202_appln_title AS t ON a.appln_id = t.appln_id
    WHERE a.ipr_type = 'PI'
      AND NULLIF(TRIM(t.appln_title), '') IS NOT NULL
    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY a.docdb_family_id
        ORDER BY IF(LOWER(t.appln_title_lg) = 'en', 0, 1), a.appln_id
    ) = 1
),
family_abstracts AS (
    SELECT
        a.docdb_family_id,
        ab.appln_abstract AS abstract,
        ab.appln_abstract_lg AS abstract_language
    FROM tls201_appln AS a
    JOIN families AS f ON a.docdb_family_id = f.docdb_family_id
    JOIN tls203_appln_abstr AS ab ON a.appln_id = ab.appln_id
    WHERE a.ipr_type = 'PI'
      AND NULLIF(TRIM(ab.appln_abstract), '') IS NOT NULL
    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY a.docdb_family_id
        ORDER BY IF(LOWER(ab.appln_abstract_lg) = 'en', 0, 1), a.appln_id
    ) = 1
)
SELECT
    f.docdb_family_id,
    y.year,
    t.title,
    t.title_language,
    ab.abstract,
    ab.abstract_language,
    f.matched_cpcs
FROM families AS f
LEFT JOIN family_years AS y USING (docdb_family_id)
LEFT JOIN family_titles AS t USING (docdb_family_id)
LEFT JOIN family_abstracts AS ab USING (docdb_family_id)
ORDER BY f.docdb_family_id
"""


ENRICHMENT_QUERY = """
WITH target_families AS (
    SELECT DISTINCT docdb_family_id
    FROM tls201_appln
    WHERE docdb_family_id IN (FAMILY_IDS)
),
appln_data AS (
    SELECT
        a.docdb_family_id,
        COUNT(DISTINCT a.appln_id) AS n_applications,
        STRING_AGG(DISTINCT CAST(a.appln_id AS STRING), '; ') AS appln_ids,
        STRING_AGG(DISTINCT a.appln_auth, '; ') AS appln_auths,
        STRING_AGG(DISTINCT a.ipr_type, '; ') AS patstat_ipr_types,
        MIN(a.earliest_filing_date) AS earliest_filing_date,
        MIN(a.earliest_filing_year) AS earliest_filing_year,
        MIN(a.earliest_publn_date) AS earliest_publn_date,
        MIN(a.earliest_publn_year) AS earliest_publn_year,
        MAX(CASE WHEN a.granted = 'Y' THEN 1 ELSE 0 END) AS any_granted
    FROM tls201_appln AS a
    JOIN target_families AS tf ON a.docdb_family_id = tf.docdb_family_id
    GROUP BY a.docdb_family_id
),
cpc_data AS (
    SELECT
        a.docdb_family_id,
        STRING_AGG(DISTINCT c.cpc_class_symbol, '; ') AS patstat_cpc_codes
    FROM tls201_appln AS a
    JOIN target_families AS tf ON a.docdb_family_id = tf.docdb_family_id
    JOIN tls224_appln_cpc AS c ON a.appln_id = c.appln_id
    GROUP BY a.docdb_family_id
),
person_data AS (
    SELECT
        a.docdb_family_id,
        STRING_AGG(DISTINCT CASE WHEN pa.applt_seq_nr > 0 THEN p.person_name END, '; ') AS applicants_raw_name,
        STRING_AGG(DISTINCT CASE WHEN pa.applt_seq_nr > 0 THEN p.psn_name END, '; ') AS applicants_psn_name,
        STRING_AGG(DISTINCT CASE WHEN pa.applt_seq_nr > 0 THEN p.han_name END, '; ') AS applicants_han_name,
        STRING_AGG(DISTINCT CASE WHEN pa.applt_seq_nr > 0 THEN p.psn_sector END, '; ') AS applicant_sectors,
        STRING_AGG(DISTINCT CASE WHEN pa.applt_seq_nr > 0 THEN p.person_ctry_code END, '; ') AS applicant_countries,
        STRING_AGG(DISTINCT CASE WHEN pa.invt_seq_nr > 0 THEN p.person_ctry_code END, '; ') AS inventor_countries
    FROM tls201_appln AS a
    JOIN target_families AS tf ON a.docdb_family_id = tf.docdb_family_id
    JOIN tls207_pers_appln AS pa ON a.appln_id = pa.appln_id
    JOIN tls206_person AS p ON pa.person_id = p.person_id
    GROUP BY a.docdb_family_id
),
backward_cit_data AS (
    SELECT
        a.docdb_family_id,
        COUNT(DISTINCT COALESCE(NULLIF(cit.cited_appln_id, 0), pub_cited.appln_id)) AS n_backward_citations,
        STRING_AGG(DISTINCT CAST(COALESCE(NULLIF(cit.cited_appln_id, 0), pub_cited.appln_id) AS STRING), '; ') AS backward_cited_appln_ids
    FROM tls201_appln AS a
    JOIN target_families AS tf ON a.docdb_family_id = tf.docdb_family_id
    JOIN tls211_pat_publn AS pub_citing ON a.appln_id = pub_citing.appln_id
    JOIN tls212_citation  AS cit        ON pub_citing.pat_publn_id = cit.pat_publn_id
    LEFT JOIN tls211_pat_publn AS pub_cited ON cit.cited_pat_publn_id = pub_cited.pat_publn_id
    WHERE cit.pat_citn_seq_nr > 0
      AND (cit.cited_appln_id > 0 OR cit.cited_pat_publn_id > 0)
    GROUP BY a.docdb_family_id
),
forward_cit_data AS (
    SELECT
        a_cited.docdb_family_id,
        COUNT(DISTINCT pub_citing.appln_id) AS n_forward_citations,
        STRING_AGG(DISTINCT CAST(pub_citing.appln_id AS STRING), '; ') AS forward_citing_appln_ids
    FROM tls201_appln AS a_cited
    JOIN target_families  AS tf         ON a_cited.docdb_family_id = tf.docdb_family_id
    JOIN tls211_pat_publn AS pub_cited  ON a_cited.appln_id = pub_cited.appln_id
    JOIN tls212_citation  AS cit        ON pub_cited.pat_publn_id = cit.cited_pat_publn_id
    JOIN tls211_pat_publn AS pub_citing ON cit.pat_publn_id = pub_citing.pat_publn_id
    WHERE cit.pat_citn_seq_nr > 0
    GROUP BY a_cited.docdb_family_id
)
SELECT
    tf.docdb_family_id,
    ap.n_applications,
    ap.appln_ids,
    ap.appln_auths,
    ap.patstat_ipr_types,
    ap.earliest_filing_date,
    ap.earliest_filing_year,
    ap.earliest_publn_date,
    ap.earliest_publn_year,
    ap.any_granted,
    cp.patstat_cpc_codes,
    pe.applicants_raw_name,
    pe.applicants_psn_name,
    pe.applicants_han_name,
    pe.applicant_sectors,
    pe.applicant_countries,
    pe.inventor_countries,
    bc.n_backward_citations,
    bc.backward_cited_appln_ids,
    fc.n_forward_citations,
    fc.forward_citing_appln_ids
FROM target_families AS tf
LEFT JOIN appln_data AS ap USING (docdb_family_id)
LEFT JOIN cpc_data AS cp USING (docdb_family_id)
LEFT JOIN person_data AS pe USING (docdb_family_id)
LEFT JOIN backward_cit_data AS bc USING (docdb_family_id)
LEFT JOIN forward_cit_data AS fc USING (docdb_family_id)
"""


# Extraction uses the same TIP iterator and SQL dialect as the original run.
def export_query(client, query, output, member):
    rows = iter(client.sql_query_iterator(query, use_legacy_sql=False))
    first = next(rows, None)
    if first is None:
        raise ValueError("Query returned no rows")
    columns = list(first.keys())
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        with archive.open(member, "w") as raw:
            with io.TextIOWrapper(raw, encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=columns)
                writer.writeheader()
                writer.writerow(dict(first))
                writer.writerows(dict(row) for row in rows)


def collect(client, original_output, novel_sql=None, novel_output=None):
    """Export the original CPC set and optionally the original V3 query."""
    export_query(client, CPC_QUERY, original_output, "humanoid_patents.csv")
    if novel_sql:
        export_query(client, Path(novel_sql).read_text(encoding="utf-8"), novel_output,
                     "new_humanoid_patents.csv")
        # Novel candidates are defined relative to the original CPC family set.
        original = pd.read_csv(original_output, usecols=["docdb_family_id"],
                               dtype=str, keep_default_na=False)
        novel = pd.read_csv(novel_output, dtype=str, keep_default_na=False)
        novel = novel.loc[~novel.docdb_family_id.isin(original.docdb_family_id)]
        novel.to_csv(novel_output, index=False,
                     compression={"method": "zip", "archive_name": "new_humanoid_patents.csv"})
        print("Original / novel:", len(original), len(novel))


def enrich(client, retained_path, enrichment_sql=None, output="humanoid_patents_enriched.csv"):
    """Run the PATSTAT enrichment query for the retained DOCDB family IDs."""
    retained = pd.read_csv(retained_path)
    family_ids = retained["docdb_family_id"].dropna().astype(int).unique()
    ids = ", ".join(str(fid) for fid in family_ids)
    template = Path(enrichment_sql).read_text(encoding="utf-8") if enrichment_sql else ENRICHMENT_QUERY
    query = template.replace("FAMILY_IDS", ids)
    rows = [dict(row) for row in client.sql_query_iterator(query, use_legacy_sql=False)]
    attributes = pd.DataFrame(rows)
    if attributes.empty:
        enriched = retained
    else:
        attributes["docdb_family_id"] = attributes["docdb_family_id"].astype(retained["docdb_family_id"].dtype)
        # Preserve missing enrichment so the subsequent cleaning stage accounts for it.
        enriched = retained.merge(attributes, on="docdb_family_id", how="left")
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    enriched.to_csv(output, index=False)


def main():
    from epo.tipdata.patstat import PatstatClient

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=["collect", "enrich"], required=True)
    parser.add_argument("--env", default=ENV)
    parser.add_argument("--original", default="data/raw/humanoid_patents.zip")
    parser.add_argument("--novel", default="data/new_humanoid_patents.zip")
    parser.add_argument("--novel-sql")
    parser.add_argument("--enrichment-sql")
    parser.add_argument("--retained", default="data/final/humanoid_patents_final.csv")
    parser.add_argument("--output", default="humanoid_patents_enriched.csv")
    args = parser.parse_args()
    client = PatstatClient(env=args.env)
    if args.stage == "collect":
        collect(client, args.original, args.novel_sql, args.novel)
    else:
        enrich(client, args.retained, args.enrichment_sql, args.output)


if __name__ == "__main__":
    main()
