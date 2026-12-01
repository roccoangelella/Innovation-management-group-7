"""Post-review source-sensitivity analysis of the dated historical benchmark.

Run with dated outputs from src/step3_dated.py. Inputs remain private.
This measures sensitivity to selection, NOT classifier calibration or true precision/recall.
"""
import argparse, hashlib, io, json, zipfile
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import sparse
from scipy.stats import rankdata
from step3_final import norm, ALIASES
K="docdb_family_id"
METRICS=["influence","volume","success","globalization"]
SHA="de06e29a8c9053a80183ee3ed2e739d6e552892c528f8b93cb348adc70fc6132"

def require(ok,msg):
    if not ok: raise ValueError(msg)
def sha(b): return hashlib.sha256(b).hexdigest()
def ziptable(z,n,m):
    b=z.read(n); e=m["tables"][n]; require(sha(b)==e["sha256"],n+" hash")
    x=pd.read_csv(io.BytesIO(b),low_memory=False)
    require(len(x)==e["rows"],n+" row count"); return x

def run(root, dated, out, draws=1000):
    root,dated,out=map(Path,(root,dated,out)); out.mkdir(parents=True,exist_ok=False)
    with zipfile.ZipFile(root/"step3_local_source_audit.zip") as z:
        raw=z.read("humanoid_patents_final.csv"); sm=json.loads(z.read("source_audit_manifest.json"))
        require(sha(raw)==SHA==sm["source_sha256"],"source hash")
        src=pd.read_csv(io.BytesIO(raw),low_memory=False)
        scope=pd.read_csv(z.open("source_scope.csv"))
    with zipfile.ZipFile(root/"step3_local_review.zip") as z:
        rm=json.loads(z.read("review_manifest.json"))
        counts=ziptable(z,"application_counts.csv",rm)
    require(sha((root/"step3_local_review.zip").read_bytes())==sm["review_zip_sha256"],"source/review link")
    require(src[K].is_unique and scope[K].is_unique and set(src[K])==set(scope[K]),"scope IDs")
    require(src.set_index(K).source_query.sort_index().equals(scope.set_index(K).source_query.sort_index()),"origin")
    ty=counts.groupby(K).ipr_type.agg(lambda x:"+".join(sorted(set(x.str.strip()))))
    require(scope.ipr_types_in_PATSTAT.fillna("").eq(scope[K].map(ty).fillna("")).all(),"IPR types")
    expected=scope[K].map(ty).fillna("")
    expected=expected.map(lambda x:"PI" if "PI" in x.split("+") else x or "UNMATCHED")
    require(expected.eq(scope.scope).all(),"scope classification")
    require(src.model_decision.eq(1).all() and src.probability_relevant.between(.5,1).all() and src.abstract_en.fillna("").str.strip().ne("").all(),"source labels")
    pi=src.merge(scope[[K,"scope"]],on=K,validate="one_to_one").query("scope=='PI'")
    q=pd.read_csv(dated/"dated_family_indicators.csv").set_index(K)
    base=pd.read_csv(dated/"historical_present_scores.csv").set_index("firm").sort_values("present_rank")
    dm=json.loads((dated/"manifest.json").read_text())
    for name,digest in dm["input_hashes"].items():
        require(sha((root/name).read_bytes())==digest,"dated input "+name)
    require(q.index.is_unique and q.index.isin(pi[K]).all(),"mature scope")
    q=q.join(pi.set_index(K)[["source_query","probability_relevant"]])
    with zipfile.ZipFile(root/"step3_local.zip") as z:
        om=json.loads(z.read("extraction_manifest.json"))
        a=ziptable(z,"applications.csv",om)
        x=ziptable(z,"applicants.csv",om).merge(a[["appln_id",K]],on="appln_id",validate="many_to_one")
    x["psn"]=x.psn_name.map(norm); x["han"]=x.han_name.map(norm); x["firm"]=x.psn.map(lambda n:ALIASES.get(n,n))
    corp=x.psn_sector.fillna("").str.contains("COMPANY")
    known=set(x.loc[corp,"firm"])|set(ALIASES.values()); known.discard("")
    hm=x.loc[corp & x.han.ne(""),["han","firm"]].drop_duplicates().groupby("han").firm.agg(lambda v:v.iloc[0] if v.nunique()==1 else None).dropna()
    unknown=x.psn_sector.fillna("UNKNOWN").eq("UNKNOWN")
    mask=unknown & ~x.firm.isin(known); x.loc[mask,"firm"]=x.loc[mask,"han"].map(hm).fillna(x.loc[mask,"firm"])
    owners=x.loc[(corp | (unknown & x.firm.isin(known))) & x.firm.ne(""),[K,"firm"]].drop_duplicates()
    oo=owners[owners[K].isin(q.index)&owners.firm.isin(base.index)]
    member=np.zeros((len(base),len(q)),dtype=float)
    member[base.index.get_indexer(oo.firm),q.index.get_indexer(oo[K])]=1
    require(np.array_equal(member.sum(axis=1),base.n_families.to_numpy()),"owner counts")
    with zipfile.ZipFile(root/"step3_local_supplement.zip") as z:
        um=json.loads(z.read("supplement_manifest.json")); cls=ziptable(z,"ipc.csv",um)
    cls["class"]=cls.ipc_class_symbol.str.replace(" ","",regex=False).str[:4]
    cls=cls.loc[cls["class"].str.fullmatch(r"[A-H][0-9]{2}[A-Z]",na=False),[K,"class"]].drop_duplicates()
    cls=cls.merge(q[["year"]],left_on=K,right_index=True)
    rr=q.index.get_indexer(cls[K]); cc=pd.factorize(pd.MultiIndex.from_frame(cls[["year","class"]]))[0]
    B=sparse.csr_matrix((np.ones(len(rr)),(rr,cc)),shape=(len(q),int(cc.max())+1))
    rown=np.asarray(B.sum(axis=1)).ravel(); F=sparse.diags(np.divide(1,rown,out=np.zeros_like(rown),where=rown>0))@B
    Y=pd.get_dummies(q.year).to_numpy(dtype=float)
    cohort_years=cls.assign(cohort=cc).drop_duplicates("cohort").set_index("cohort").sort_index().year
    cy=np.array([list(pd.get_dummies(q.year).columns).index(y) for y in cohort_years])
    c=q.citations.to_numpy(dtype=float)
    def div(a,b):
        a,b=np.broadcast_arrays(np.asarray(a,dtype=float),np.asarray(b,dtype=float))
        return np.divide(a,b,out=np.full(a.shape,np.nan),where=b>0)
    def indicators(w):
        # Refit reference means; threshold is number of distinct observed families.
        mu=div(F.T@(w*c),F.T@w); yc=div(Y.T@(w*c),Y.T@w)
        n=B.T@(w>0).astype(float); mu=np.where(n>=10,mu,yc[cy])
        # zero-mean cohorts contribute zero; missing cohort contributes no ratio.
        good=np.isfinite(mu)
        inv=np.divide(1,mu,out=np.zeros_like(mu),where=good&(mu>0))
        den=F@good.astype(float)
        influence=div(c*(F@inv),den)
        nfirm=member@w; v=div(nfirm,w.sum())
        def avg(val):
            ok=np.isfinite(val); return div(member@(w*np.where(ok,val,0)),member@(w*ok))
        i=avg(influence); g=avg(q.globalization.to_numpy(float))
        ge=q.grant_eligible.fillna(0).to_numpy(float); gn=q.grant_known.fillna(0).to_numpy(float); gy=q.grant_yes.fillna(0).to_numpy(float)
        s=div(member@(w*gy),member@(w*gn))
        t=pd.DataFrame({"n_families":nfirm,"influence":i,"volume":v,"success":s,"globalization":g,
            "influence_coverage":div(member@(w*np.isfinite(influence)),nfirm),
            "globalization_coverage":div(member@(w*q.globalization.notna().to_numpy()),nfirm),
            "family_success_coverage":div(member@(w*q.family_success.notna().to_numpy()),nfirm),
            "grant_coverage":div(member@(w*gn),member@(w*ge))},index=base.index)
        return t
    def eligible(t):
        return t.n_families.ge(5)&t[METRICS].notna().all(axis=1)&t[["influence_coverage","globalization_coverage","family_success_coverage","grant_coverage"]].ge(.8).all(axis=1)
    def score(t):
        return (21/(20+t[METRICS].rank(ascending=False,method="min"))).mean(axis=1)*100
    baseline=indicators(np.ones(len(q)))
    require(np.allclose(baseline[METRICS],base[METRICS],rtol=1e-10,atol=1e-12),"baseline indicators mismatch")
    scenarios={"all_retained":np.ones(len(q),dtype=bool),"original_CPC_only":q.source_query.eq("original_64_cpc").to_numpy(),"novel_V3_only":q.source_query.eq("novel_v3").to_numpy()}
    for p in [.7,.8,.9,.95]: scenarios[f"score_at_least_{p}"]=q.probability_relevant.ge(p).to_numpy()
    rows=[]; detail=[]
    for name,keep in scenarios.items():
        t=indicators(keep.astype(float)); ok=eligible(t); e=t[ok].copy(); e["scenario_score"]=score(e); e["scenario_rank"]=e.scenario_score.rank(ascending=False,method="min")
        t=t.join(e[["scenario_score","scenario_rank"]]); t["eligible"]=ok; t["scenario"]=name; t["baseline_rank"]=base.present_rank; detail.append(t.reset_index())
        common=e.index
        corr=base.loc[common,"present_rank"].corr(e.scenario_rank,method="spearman") if len(e)>2 else None
        rows.append({"scenario":name,"mature_families":int(keep.sum()),"eligible_of_fixed_20":int(ok.sum()),"spearman_common":corr,"winner_among_eligible":";".join(e.index[e.scenario_rank.eq(1)]),"baseline_top4_retained":int(ok.iloc[:4].sum()),"baseline_top4_in_scenario_top4":len(set(base.index[:4])&set(e.nsmallest(4,"scenario_rank").index))})
    pd.DataFrame(rows).to_csv(out/"source_sensitivity_summary.csv",index=False); pd.concat(detail).to_csv(out/"source_sensitivity_firms.csv",index=False)
    # Conditional on fixed applicant universe/alias mapping and observed model-positive corpus.
    # Refit IPC and fallback year reference means on each sector-level family resample.
    rng=np.random.default_rng(20261201); br=[]; eligible_count=[]
    for _ in range(draws):
        w=rng.multinomial(len(q),np.full(len(q),1/len(q)))
        t=indicators(w); eligible_count.append(int(eligible(t).sum()))
        if t[METRICS].notna().all().all():
            br.append(score(t).rank(ascending=False,method="min").to_numpy())
    b=pd.DataFrame(br,columns=base.index)
    bs=pd.DataFrame({"baseline_rank":base.present_rank,"rank_p05":b.quantile(.05),"rank_median":b.median(),"rank_p95":b.quantile(.95),"top3_frequency":b.le(3).mean()})
    bs.to_csv(out/"dated_refitted_bootstrap.csv")
    # Randomly select 25 from each source x mature/nonmature stratum. Blinded IDs only.
    pi=pi.copy(); pi["mature"]=pi[K].isin(q.index)
    rng=np.random.default_rng(1212026); picked=[]
    for (origin,mature),g in pi.groupby(["source_query","mature"],sort=True):
        n=min(25,len(g)); idx=rng.choice(g.index,n,replace=False); sample=g.loc[idx].copy(); sample["stratum_size"]=len(g); sample["stratum_sample_n"]=n; picked.append(sample)
    sample=pd.concat(picked).sample(frac=1,random_state=20261201).reset_index(drop=True)
    sample["review_id"]=[f"R{i:03d}" for i in range(1,len(sample)+1)]
    sample[["review_id","abstract_en"]].to_csv(out/"blind_relevance_100.csv",index=False)
    sample[["review_id",K,"source_query","mature","stratum_size","stratum_sample_n","probability_relevant"]].to_csv(out/"private_sample_key.csv",index=False)
    scope.groupby(["source_query","scope"]).size().rename("families").to_csv(out/"source_scope_counts.csv")
    manifest={"source_sha256":SHA,"source_audit_zip_sha256":sha((root/"step3_local_source_audit.zip").read_bytes()),"baseline_reproduced":True,"baseline_families":len(q),"baseline_firms":len(base),"bootstrap_requested":draws,"bootstrap_valid":len(b),"bootstrap_draws_all_eligible":int(np.sum(np.array(eligible_count)==len(base))),"bootstrap_reference":"reestimated IPC and year cohorts; fixed baseline names and observed PI corpus","sample_seed":1212026,"sample_n":len(sample),"release":"HISTORICAL_ONLY"}
    (out/"source_sensitivity_manifest.json").write_text(json.dumps(manifest,indent=2))
    print(pd.DataFrame(rows).to_string(index=False)); print(bs.head(4).to_string()); print(json.dumps(manifest,indent=2))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("input_dir");p.add_argument("dated_dir");p.add_argument("out");p.add_argument("--draws",type=int,default=1000);a=p.parse_args();run(a.input_dir,a.dated_dir,a.out,a.draws)
