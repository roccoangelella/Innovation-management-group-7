"""Validate complete blinded review and recompute historical scope scores.
No imputation; incomplete audits emit coverage only. No current ownership claim.
"""
import argparse, hashlib, io, json, zipfile
from collections import Counter
from pathlib import Path
import numpy as np
import pandas as pd
K='docdb_family_id'
L=['CORE','ADJACENT','OUT_OF_SCOPE','UNCERTAIN']
C=['review_id','label','confidence','evidence_quote','reason']
M=['influence','volume','success','globalization']

def check(ok,msg):
    if not ok: raise ValueError(msg)

def sha(b): return hashlib.sha256(b).hexdigest()

def table(z,name,m):
    b=z.read(name); d=pd.read_csv(io.BytesIO(b)); e=m['tables'][name]
    check(sha(b)==e['sha256'] and len(d)==e['rows'],name+' integrity'); return d

def validate(d,abstracts,ids=None):
    check(list(d.columns)==C and d.review_id.is_unique and len(d)>0,'invalid label schema or IDs')
    check(d.review_id.isin(abstracts.index).all(),'unknown review ID')
    if ids is not None: check(set(d.review_id)==set(ids),'wrong or incomplete batch IDs')
    check(d.label.isin(L).all() and d.confidence.isin(['HIGH','MEDIUM','LOW']).all(),'invalid category')
    for r in d.itertuples():
        check(isinstance(r.evidence_quote,str) and r.evidence_quote.strip() and r.evidence_quote in abstracts.loc[r.review_id,'abstract_en'],'invalid quote '+r.review_id)
        check(isinstance(r.reason,str) and bool(r.reason.strip()),'empty reason '+r.review_id)
    return d

def vote(a,b,c):
    if a==b: return a
    if c is None: return None
    n=Counter([a,b,c]); return n.most_common(1)[0][0] if n.most_common(1)[0][1]>=2 else 'UNCERTAIN'

def score(q,cls,owners,roster=None):
    check(len(q)>0,'empty scope')
    cc=cls.merge(q[['year','citations']],left_on=K,right_index=True)
    cc['w']=1/cc.groupby(K)['class'].transform('size'); cc['wx']=cc.w*cc.citations
    gg=cc.groupby(['year','class']); mu=gg.wx.sum()/gg.w.sum()
    cc=cc.join(mu.rename('mu'),on=['year','class']).join(gg[K].nunique().rename('n'),on=['year','class'])
    cc['mu']=cc.mu.where(cc.n.ge(10),cc.year.map(q.groupby('year').citations.mean()))
    cc['ratio']=cc.citations.div(cc.mu.where(cc.mu.gt(0))).where(cc.mu.ne(0),0)
    q=q.copy(); q['influence']=cc.groupby(K).ratio.mean()
    g=owners.drop_duplicates().merge(q,left_on=K,right_index=True).groupby('firm')
    t=g[['influence','globalization','family_success','citations']].mean(); t['n_families']=g[K].nunique(); t['volume']=t.n_families/len(q)
    t['success']=g.grant_yes.sum()/g.grant_known.sum().replace(0,np.nan); t['grant_coverage']=g.grant_known.sum()/g.grant_eligible.sum().replace(0,np.nan)
    for k in ['influence','globalization','family_success']: t[k+'_coverage']=g[k].count()/t.n_families
    t['eligible']=t.n_families.ge(5)&t[M].notna().all(axis=1)&t[['influence_coverage','globalization_coverage','family_success_coverage','grant_coverage']].ge(.8).all(axis=1)
    e=t[t.eligible].sort_values('n_families',ascending=False,kind='stable')
    e=e.head(20) if roster is None else e[e.index.isin(roster)]
    t['present_score']=np.nan; t['present_rank']=np.nan
    if len(e):
        sc=(21/(20+e[M].rank(ascending=False,method='min'))).mean(axis=1)*100
        t.loc[e.index,'present_score']=sc; t.loc[e.index,'present_rank']=sc.rank(ascending=False,method='min')
    t['release_status']='HISTORICAL_ONLY'; return t.sort_values('present_rank')

def run(root,dated,key,first,review_files,out,local_batch=None,third=None,dated_snapshot=None):
    root,dated,out=map(Path,(root,dated,out)); out.mkdir(parents=True,exist_ok=False)
    # Use verified dated benchmark archive; revalidate each archived CSV against the frozen manifest of hashes.
    with zipfile.ZipFile(dated_snapshot or root/'step3_dated_remediation.zip') as z:
        for line in z.read('SHA256SUMS.txt').decode().splitlines():
            h,n=line.split(maxsplit=1); n=n.lstrip('*'); check(sha(z.read(n))==h,'dated package hash '+n)
        for n in ['dated_family_indicators.csv','historical_present_scores.csv','applicant_mapping.csv']:
            check((dated/n).read_bytes()==z.read('results/'+n),'dated output mismatch '+n)
        dm=json.loads(z.read('results/manifest.json'))
    for n,h in dm['input_hashes'].items(): check(sha((root/n).read_bytes())==h,'dated source hash '+n)
    q=pd.read_csv(dated/'dated_family_indicators.csv').set_index(K); base=pd.read_csv(dated/'historical_present_scores.csv').set_index('firm')
    with zipfile.ZipFile(root/'step3_local_source_audit.zip') as z:
        raw=z.read('humanoid_patents_final.csv'); check(sha(raw)==dm['source_sha256'],'source hash'); src=pd.read_csv(io.BytesIO(raw)).set_index(K)
    with zipfile.ZipFile(root/'step3_extended_blind_audit.zip') as z:
        batches={n[:-4]:pd.read_csv(z.open(n)) for n in z.namelist() if n.startswith('batch_') and n.endswith('.csv')}
    abstracts=pd.concat(batches.values()).set_index('review_id'); cross=pd.read_csv(key).set_index('review_id'); check(abstracts.index.is_unique and cross.index.is_unique and cross[K].is_unique and set(cross.index)==set(abstracts.index),'crosswalk IDs')
    check(set(cross.loc[cross.mature,K])==set(q.index),'mature crosswalk'); check(all(abstracts.loc[i,'abstract_en']==src.loc[k,'abstract_en'] for i,k in cross[K].items()),'crosswalk abstracts')
    for n,d in batches.items(): check(set(d.review_id)==set(cross.index[cross.batch.eq(n)]),'batch crosswalk '+n)
    first=pd.read_csv(first)[C]; repeat=batches['batch_00_repeat_100']; validate(first,abstracts,repeat.review_id); first=first.set_index('review_id')
    got={}; origin={}
    for p in review_files:
        with zipfile.ZipFile(p) as z:
            provenance='EXTERNAL_AI_REVIEW'
            if 'REVIEW_PROVENANCE.json' in z.namelist():
                meta=json.loads(z.read('REVIEW_PROVENANCE.json')); check(meta.get('method')=='GEMROUTER_AI_REVIEW' and (meta.get('benchmark') or {}).get('passed') is True and meta.get('complete') is True,'invalid or incomplete Gemrouter provenance'); provenance='GEMROUTER_AI_REVIEW'
            for n in z.namelist():
                b=Path(n).name.removesuffix('_labels.csv')
                if b not in batches: continue
                check(b not in got,'duplicate batch '+b); got[b]=validate(pd.read_csv(z.open(n)),abstracts,batches[b].review_id); origin[b]=provenance
    if local_batch:
        b='batch_19'; check(b not in got,'local batch overlaps external review'); got[b]=validate(pd.read_csv(local_batch),abstracts,batches[b].review_id); origin[b]='PROJECT_AI_REVIEW'
    check('batch_00_repeat_100' in got,'repeat batch absent'); second=got['batch_00_repeat_100'].set_index('review_id'); disputed=first.index[first.label.ne(second.label)]
    adj=validate(pd.read_csv(third),abstracts,disputed).set_index('review_id') if third else pd.DataFrame(columns=['label'])
    decisions=pd.concat([d.assign(batch=b,review_provenance=origin[b]) for b,d in got.items()]).set_index('review_id')
    check(decisions.index.is_unique,'duplicate review IDs'); decisions['resolved_label']=decisions.label; decisions['first_label']=first.label; decisions['third_label']=adj.label
    for i in disputed: decisions.loc[i,'resolved_label']=vote(first.loc[i,'label'],second.loc[i,'label'],adj.loc[i,'label'] if i in adj.index else None)
    decisions.loc[disputed,'review_provenance']='REPEAT_DISAGREEMENT_PROJECT_ADJUDICATION' if third else 'REPEAT_DISAGREEMENT_PENDING'
    decisions=decisions.join(cross[[K,'mature']]); decisions.to_csv(out/'PRIVATE_review_ledger.csv')
    with zipfile.ZipFile(root/'step3_local.zip') as z:
        m=json.loads(z.read('extraction_manifest.json')); a=table(z,'applications.csv',m); x=table(z,'applicants.csv',m).merge(a[['appln_id',K]],on='appln_id',validate='many_to_one')
    mp=pd.read_csv(dated/'applicant_mapping.csv'); names=['psn_name','han_name','psn_sector']; check(not mp.duplicated(names).any(),'ambiguous mapping'); x=x.merge(mp,on=names,how='left',validate='many_to_one'); check(x.included.notna().all(),'unmapped applicant'); owners=x.loc[x.included,[K,'firm']].drop_duplicates()
    with zipfile.ZipFile(root/'step3_local_supplement.zip') as z:
        m=json.loads(z.read('supplement_manifest.json')); cls=table(z,'ipc.csv',m)
    cls['class']=cls.ipc_class_symbol.str.replace(' ','',regex=False).str[:4]; cls=cls.loc[cls['class'].str.fullmatch(r'[A-H][0-9]{2}[A-Z]',na=False),[K,'class']].drop_duplicates()
    baseline=score(q,cls,owners); check(np.allclose(baseline.loc[base.index,M+['present_score','present_rank']],base[M+['present_score','present_rank']],rtol=1e-10,atol=1e-12),'baseline reproduction failed')
    mature=decisions[decisions.mature].set_index(K); links=owners[owners[K].isin(q.index)].merge(mature[['resolved_label']],left_on=K,right_index=True,how='left'); coverage=pd.crosstab(links.firm,links.resolved_label.fillna('MISSING')).reindex(columns=L+['MISSING'],fill_value=0); coverage['total']=coverage.sum(axis=1); coverage['core_lower']=coverage.CORE; coverage['core_upper']=coverage.CORE+coverage.UNCERTAIN+coverage.MISSING; coverage['broad_lower']=coverage.CORE+coverage.ADJACENT; coverage['broad_upper']=coverage.broad_lower+coverage.UNCERTAIN+coverage.MISSING; coverage.loc[base.index].to_csv(out/'portfolio_relevance_bounds.csv')
    complete=set(mature.index)==set(q.index) and mature.resolved_label.notna().all()
    status={'baseline_reproduced':True,'mature_population':len(q),'mature_reviewed':len(mature),'mature_resolved':int(mature.resolved_label.notna().sum()),'mature_missing':len(q)-len(mature),'mature_counts':mature.resolved_label.fillna('UNRESOLVED').value_counts().to_dict(),'external_mature_labels':int(mature.review_provenance.eq('EXTERNAL_AI_REVIEW').sum()),'gemrouter_mature_labels':int(mature.review_provenance.eq('GEMROUTER_AI_REVIEW').sum()),'mature_provenance_counts':mature.review_provenance.value_counts().to_dict(),'completed_batches':sorted(got),'missing_batches':sorted(set(batches)-set(got)),'repeat_disagreements':len(disputed),'repeat_unresolved':int(decisions.loc[disputed,'resolved_label'].isna().sum()),'complete':bool(complete),'release':'HISTORICAL_ONLY; current ownership and recall not verified'}
    if complete:
        for name,labels in [('core',['CORE']),('extended',['CORE','ADJACENT']),('core_uncertain',['CORE','UNCERTAIN']),('extended_uncertain',['CORE','ADJACENT','UNCERTAIN'])]:
            subset=q.loc[mature.index[mature.resolved_label.isin(labels)]]
            for mode,roster in [('reselected',None),('fixed_baseline',base.index)]: score(subset,cls,owners,roster).to_csv(out/f'{name}_{mode}.csv')
    (out/'status.json').write_text(json.dumps(status,indent=2)); print(json.dumps(status,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('root');p.add_argument('dated');p.add_argument('key');p.add_argument('first');p.add_argument('out');p.add_argument('reviews',nargs='+');p.add_argument('--local-batch');p.add_argument('--third');p.add_argument('--dated-snapshot');a=p.parse_args();run(a.root,a.dated,a.key,a.first,a.reviews,a.out,a.local_batch,a.third,a.dated_snapshot)
