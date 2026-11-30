"""Provisional offline present-value baseline; requires successful PROD extraction."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd

WEIGHTS = {"influence": .4, "volume": .15, "success": .2, "globalization": .25}


def combine(t, w, method):
    w = pd.Series(w, dtype=float)
    if (w < 0).any() or w.sum() <= 0:
        raise ValueError("Invalid weights")
    w = w / w.sum()
    t = t[w.index]
    if t.empty or t.isna().any().any():
        raise ValueError("Incomplete firm indicators")
    if method == "rrf":
        return 100 * (w * (len(t) + 1) / (len(t) + t.rank(ascending=False, method="min"))).sum(axis=1)
    if method == "mean":
        return 100 * (t.div(t.mean().replace(0, np.nan)).fillna(1) * w).sum(axis=1)
    raise ValueError(method)


def score(root, out, start=2014, end=2020, horizon=5, min_families=10,
          n_firms=20, grant_age=5, aliases=None):
    root, out = Path(root), Path(out)
    m = json.loads((root / "extraction_manifest.json").read_text())
    last = m["last_complete_year"]
    if m["environment"] != "PROD" or start > end or end > last or min(horizon, min_families, n_firms, grant_age) <= 0:
        raise ValueError("PROD and valid cohort configuration required")
    def read(name):
        path = root / (name + ".csv")
        if hashlib.sha256(path.read_bytes()).hexdigest() != m["tables"][path.name]["sha256"]:
            raise ValueError("Hash mismatch: " + name)
        df = pd.read_csv(path, low_memory=False)
        if len(df) != m["tables"][path.name]["rows"]:
            raise ValueError("Row count mismatch: " + name)
        return df
    ids = read("sector_families").docdb_family_id
    a, p, o, c = (read(n) for n in ("applications", "priority_claims", "applicants", "cpc"))
    cit, dates = read("forward_citations"), read("citing_family_dates")
    key = "docdb_family_id"
    if ids.duplicated().any() or a.appln_id.duplicated().any() or dates.citing_family.duplicated().any():
        raise ValueError("Duplicate IDs")
    if not a[key].isin(ids).all() or not cit.cited_family.isin(ids).all():
        raise ValueError("Out-of-scope family")
    missing_apps = int((~ids.isin(a[key])).sum())
    f = pd.DataFrame(index=pd.Index(ids, name=key))
    a["filing"] = pd.to_numeric(a.appln_filing_year, errors="coerce")
    a["filing"] = a.filing.where(a.filing.between(1800, last))
    prior = p.merge(a[["appln_id", key]], on="appln_id")
    prior["priority"] = pd.to_datetime(prior.priority_date, errors="coerce").dt.year
    prior["priority"] = prior.priority.where(prior.priority.between(1800, last))
    f["year"] = pd.concat([a.groupby(key).filing.min(), prior.groupby(key).priority.min()], axis=1).min(axis=1)
    f["pub"] = a.earliest_publn_year.where(a.earliest_publn_year.between(1800, last)).groupby(a[key]).min()
    f = f[f.year.between(start, end)].copy()
    a = a[a[key].isin(f.index)].copy()
    if f.empty:
        raise ValueError("Empty scoring window")
    o = o.merge(a[["appln_id", key]], on="appln_id")
    o["firm"] = o.psn_name.fillna("").str.strip().str.upper().replace(aliases or {})
    o = o[o.psn_sector.fillna("").str.contains("COMPANY", case=False) & o.firm.ne("")]
    owners = o[[key, "firm"]].drop_duplicates()
    nat = a[a.appln_auth.notna() & a.appln_auth.ne("WO") & a.appln_kind.ne("T") & a.filing.notna()]
    f["globalization"] = nat.groupby(key).appln_auth.nunique()
    f["quadrilateral"] = nat.groupby(key).appln_auth.agg(lambda x: float({"CN","EP","JP","US"}.issubset(set(x))))
    eligible = nat[nat.filing.le(last - grant_age) & nat.granted.isin(["Y","N"])].copy()
    eligible["g"] = eligible.granted.eq("Y").astype(int)
    f["family_success"] = eligible.groupby(key).g.mean()
    cit = cit.drop_duplicates(["citing_family", "cited_family"])
    cit = cit[cit.citing_family.ne(cit.cited_family)].merge(dates, on="citing_family", how="left")
    cit["lag"] = cit.citing_year - cit.cited_family.map(f.pub)
    missing = set(cit.loc[cit.citing_year.isna(), "cited_family"])
    raw = f.index.to_series().map(cit[cit.lag.between(0, horizon)].groupby("cited_family").citing_family.nunique()).fillna(0)
    f["fwd"] = raw.where(f.pub.add(horizon).le(last) & ~f.index.isin(missing))
    cc = c.merge(a[["appln_id", key]], on="appln_id")
    cc["class"] = cc.cpc_class_symbol.str.replace(" ", "", regex=False).str[:4]
    cc = cc[cc["class"].str.fullmatch(r"[A-HY][0-9]{2}[A-Z]", na=False)]
    cc = cc[[key, "class"]].drop_duplicates().merge(f[["year", "fwd"]], left_on=key, right_index=True)
    cc["w"] = 1 / cc.groupby(key)["class"].transform("size")
    cc["wf"] = cc.w * cc.fwd
    g = cc.dropna(subset=["fwd"]).groupby(["year", "class"])
    mu = g.wf.sum() / g.w.sum()
    cc = cc.join(mu.rename("mu"), on=["year", "class"])
    cc["ratio"] = cc.fwd.div(cc.mu.where(cc.mu.gt(0))).where(cc.mu.ne(0), 0).where(cc.fwd.notna())
    f["influence"] = cc.groupby(key).ratio.mean()
    linked = owners.merge(f, left_on=key, right_index=True)
    counts = linked.groupby("firm")[key].nunique()
    t = linked.groupby("firm")[["influence", "globalization", "quadrilateral", "family_success"]].mean()
    t["n_families"] = counts
    t["volume"] = counts / len(f)
    t["success"] = eligible.merge(owners, on=key).groupby("firm").g.mean()
    t["ep_success"] = eligible[eligible.appln_auth.eq("EP")].merge(owners,on=key).groupby("firm").g.mean()
    for k in ["influence","globalization","family_success"]:
        t[k+"_coverage"] = linked.groupby("firm")[k].count()/counts
    out.mkdir(parents=True, exist_ok=False)
    t.to_csv(out/"firm_indicators.csv")
    f.to_csv(out/"family_indicators.csv")
    top = t[t.n_families.ge(min_families)].dropna(subset=list(WEIGHTS))
    top = top[top.influence_coverage.ge(.8) & top.globalization_coverage.ge(.8) & top.family_success_coverage.ge(.8)]
    top = top.sort_values("n_families", ascending=False, kind="stable").head(n_firms).copy()
    if top.empty:
        raise ValueError("No firms meet coverage and size gates")
    top["present_score"] = combine(top, WEIGHTS, "rrf")
    top["present_rank"] = top.present_score.rank(ascending=False, method="min")
    top.sort_values("present_rank").to_csv(out/"present_scores.csv")
    scenarios = {"equal":dict.fromkeys(WEIGHTS,1), "tutorial":WEIGHTS,
                 "size_first":{"influence":.15,"volume":.4,"success":.2,"globalization":.25},
                 "globalization_first":{"influence":.25,"volume":.15,"success":.2,"globalization":.4}}
    scenarios.update({"without_"+k:{j:1 for j in WEIGHTS if j!=k} for k in WEIGHTS})
    ranks = pd.DataFrame({method+"_"+name:combine(top,w,method).rank(ascending=False,method="min")
                          for method in ["rrf","mean"] for name,w in scenarios.items()})
    ranks.to_csv(out/"robustness_ranks.csv")
    ranks.corr(method="spearman").to_csv(out/"rank_correlations.csv")
    (out/"run_manifest.json").write_text(json.dumps({"source":m,"window":[start,end],"horizon":horizon,
        "grant_age":grant_age,"min_families":min_families,"n_firms":n_firms,"weights":WEIGHTS,
        "coverage_gate":.8,"sector_families_in_window":len(f),"families_without_application":missing_apps,
        "scored_firms":len(top),"provisional":True},indent=2))
    return top


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("data", nargs="?", default="data/step3_local")
    p.add_argument("out", nargs="?", default="outputs/step3_preview")
    p.add_argument("--start",type=int,default=2014)
    p.add_argument("--end",type=int,default=2020)
    p.add_argument("--horizon",type=int,default=5)
    p.add_argument("--min-families",type=int,default=10)
    p.add_argument("--n-firms",type=int,default=20)
    p.add_argument("--grant-age",type=int,default=5)
    p.add_argument("--aliases")
    a=p.parse_args()
    print(score(a.data,a.out,a.start,a.end,a.horizon,a.min_families,a.n_firms,a.grant_age,
                json.loads(Path(a.aliases).read_text()) if a.aliases else None))
