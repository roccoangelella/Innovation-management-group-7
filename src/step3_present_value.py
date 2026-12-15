"""Step 3 remediation: historical benchmark and provisional contemporary patent scores.
Not a verified current ownership or enterprise valuation.

Citation timing: count each other citing family once if ANY observed citation-bearing
publication falls within the inclusive window from cited-family first publication to
its horizon anniversary. This publication date proxies citation-event time; it is
not necessarily the earliest publication of a pair. See post-review sensitivity.
For PI-present DOCDB target families the citation paths include citations to any
family member, including non-PI applications (family-level estimand). The final
review's PI-target-only sensitivity is an alternative, not a baseline correction.
"""
import argparse, hashlib, json, zipfile
from pathlib import Path
import numpy as np
import pandas as pd
import re, unicodedata
ALIASES={
 'ALDEBARAN ROBOTICS':'ALDEBARAN','ALDEBARAN ROBOTIKS':'ALDEBARAN','SOFTBANK ROBOTICS EUROPE':'ALDEBARAN','软银机器人欧洲公司':'ALDEBARAN',
 'UBTECH ROBOTICS CORPORATION':'UBTECH ROBOTICS','UBTECH ROBOTICS CORP':'UBTECH ROBOTICS','SHENZHEN UBTECH TECHNOLOOGY COMPANY':'UBTECH ROBOTICS','SHENZHEN UBTECH COMPANY':'UBTECH ROBOTICS','UBTECH EDUCATION SHENZHEN COMPANY':'UBTECH ROBOTICS',
 'BOSTON DYNAMICS INC':'BOSTON DYNAMICS','KAWASAKI HEAVY IND':'KAWASAKI HEAVY INDUSTRIES','KAWASAKI HEAVY INDUSTRY JOINT STOCK AGENCY':'KAWASAKI HEAVY INDUSTRIES',
 'HANGZHOU UNITREE TECHNOLOGY COMPANY':'UNITREE ROBOTICS','HANGZHOU YUSHU TECHNOLOGY CO LTD':'UNITREE ROBOTICS','UNITREE TECHNOLOGY CO LTD':'UNITREE ROBOTICS',
 'SHANGHAI FOURIER INTELLIGENT TECHNOLOGY COMPANY':'FOURIER INTELLIGENCE','SHANGHAI FOURIER INTELLIGENT TECHNOLOGY CO LTD':'FOURIER INTELLIGENCE','FOURIER INTELLIGENCE INC':'FOURIER INTELLIGENCE',
 'CHENGDU VONXAN AUTOMATION TECHNOLOGY COMPANY':'CHENGDU VONXAN AUTOMATION SCIENCE TECHNOLOGY COMPANY',
}
# Names only; no attribution of patents to current parent or assignee.
def norm(x):
 return ' '.join(re.sub(r'[^\w]+',' ',unicodedata.normalize('NFKC',str(x)).upper()).split()) if pd.notna(x) else ''


# Conservative exact aliases; disputed corporate relationships remain separate.
ALIASES.update({
 'SHENZHEN UBTECH':'UBTECH ROBOTICS',
 'SHENZHEN UBTECH TECHNOLOOGY':'UBTECH ROBOTICS',
 'UBTECH EDUCATION SHENZHEN':'UBTECH ROBOTICS',
 'HANGZHOU YUSHU TECHNOLOGY':'UNITREE ROBOTICS',
 'HANGZHOU UNITREE TECHNOLOGY':'UNITREE ROBOTICS',
 'UNITREE TECHNOLOGY':'UNITREE ROBOTICS',
 'SHANGHAI FOURIER INTELLIGENT TECHNOLOGY':'FOURIER INTELLIGENCE',
 'SHENZHEN ZHUJI POWER TECHNOLOGY':'ZHUJI POWER (LIMX DYNAMICS)',
 'BEIJING ZHUJI POWER TECHNOLOGY':'ZHUJI POWER (LIMX DYNAMICS)',
 'BEIJING XIAOMI ROBOT TECHNOLOGY':'XIAOMI',
})
SUFFIX = r' (?:CO LTD|CO|LTD|INC|CORP|CORPORATION|COMPANY|LLC|GMBH|SPA|SA|SL|BV|NV)$'
def short_name(n):
    while re.search(SUFFIX,n):
        n=re.sub(SUFFIX,'',n)
    return n
SHORT_ALIASES = {short_name(k):v for k,v in ALIASES.items()}
def canonical(n):
    return ALIASES.get(n, SHORT_ALIASES.get(short_name(n),n))
def quarantined(n):
    return short_name(n) == 'UNION BROTHER MACHINERY'

def provisional(t):
    x=t[M].rank(pct=True,method='average')*100
    t=t.copy()
    t['metrics_observed']=x.notna().sum(axis=1)
    t['present_lower']=x.fillna(0).mean(axis=1)
    t['present_upper']=x.fillna(100).mean(axis=1)
    t['present_score']=(t.present_lower+t.present_upper)/2
    t['evidence_level']=np.where(t.metrics_observed.eq(4),'FOUR_INDICATORS','LOW_EVIDENCE')
    t['lineage_id']=['lineage-'+hashlib.sha256(n.encode()).hexdigest()[:20] for n in t.index]
    t['current_title_verified']=False
    return t.sort_values('present_score',ascending=False)

K='docdb_family_id'; P=['citing_family','cited_family']; M=['influence','volume','success','globalization']
def check(ok,msg):
    if not ok: raise ValueError(msg)
def read(path,manifest):
    with zipfile.ZipFile(path) as z:
        raw=z.read(manifest); m=json.loads(raw); out={}
        check(bool(m['tables']),'empty manifest')
        for n,e in m['tables'].items():
            check(hashlib.sha256(z.read(n)).hexdigest()==e['sha256'],n+' hash')
            d=pd.read_csv(z.open(n),low_memory=False); check(len(d)==e['rows'],n+' rows'); out[n[:-4]]=d
    return m,out,hashlib.sha256(raw).hexdigest()
def date(s): return pd.to_datetime(s,format='%Y-%m-%d',errors='coerce')
def ranks(t,metrics=M,method='rrf',weights=None):
    x=t[metrics]; w=pd.Series(weights if weights is not None else [1/len(metrics)]*len(metrics),index=metrics); check(np.isfinite(x.to_numpy()).all(),'incomplete metrics'); r=x.rank(ascending=False,method='min'); score=(w*(len(x)+1)/(len(x)+r)).sum(axis=1)*100 if method=='rrf' else (w*x.div(x.mean().replace(0,np.nan)).fillna(1)).sum(axis=1)*100; return score

def run(paths,out):
    out=Path(out); out.mkdir(parents=True,exist_ok=False)
    m,o,h=read(paths[0],'extraction_manifest.json'); sm,s,_=read(paths[1],'supplement_manifest.json'); rm,r,_=read(paths[2],'review_manifest.json'); check(m['environment']==sm['environment']==rm['environment']=='PROD','PROD'); check(h==sm['original_manifest_sha256']==rm['original_manifest_sha256'],'manifest links'); check(m['source_sha256']==sm['source_sha256']==rm['source_sha256'] and rm['source_exact_id_match'],'source'); check(set(o['sector_families'][K])==set(r['source_ids'][K]),'source IDs')
    a=r['all_members'].copy(); a['appln_kind']=a.appln_kind.str.strip(); a['appln_auth']=a.appln_auth.str.strip(); check(a.appln_id.is_unique and not a.duplicated(['appln_auth','appln_nr','appln_kind']).any(),'application duplicates'); check(a.groupby([K,'ipr_type']).size().sort_index().equals(r['application_counts'].set_index([K,'ipr_type']).n.sort_index()),'application counts'); a=a[a.ipr_type.eq('PI')].copy(); check(set(a.appln_id)==set(o['applications'].appln_id),'PI application IDs'); check(set(a[K])==set(s['family_types'].loc[s['family_types'].ipr_type.eq('PI'),K]),'PI family IDs'); p=r['publication_dates_grants'].merge(a[['appln_id',K]],on=['appln_id',K],validate='many_to_one'); p['date']=date(p.publn_date); check(p.pat_publn_id.is_unique and p.date.notna().all(),'publication records'); a['filing']=date(a.appln_filing_date); a['priority']=date(a.earliest_filing_date); prior=r['priority_dates'].merge(a[['appln_id',K]],on='appln_id'); prior['priority']=date(prior.priority_date); f=pd.DataFrame({'priority':pd.concat([a.groupby(K).priority.min(),prior.groupby(K).priority.min()],axis=1).min(axis=1),'pub':p.groupby(K).date.min()}); check(f.pub.ge(f.priority).all() and f.pub.equals(date(a.earliest_publn_date).groupby(a[K]).min()),'family chronology'); f['year']=f.priority.dt.year; a['published']=a.appln_id.map(p.groupby('appln_id').date.min()); a['grant_date']=a.appln_id.map(p[p.publn_first_grant.eq('Y')].groupby('appln_id').date.min()); check(not (a.grant_date.notna() & (a.grant_date.lt(a.filing)|a.granted.ne('Y'))).any(),'grant chronology')
    pairs=r['family_citation_pairs']; c=pd.concat([r['citation_publication_path'],r['citation_application_path']],ignore_index=True); check(not pairs.duplicated(P).any() and pairs.groupby('cited_family').size().sort_index().equals(r['forward_counts'].set_index('cited_family').n.sort_index()),'citation counts'); check(set(map(tuple,pairs[P].to_numpy()))==set(map(tuple,c[P].drop_duplicates().to_numpy()))==set(map(tuple,o['forward_citations'][P].to_numpy())),'citation paths'); c['date']=date(c.citing_date); check(c.date.notna().all(),'citation dates'); c=c[P+['date']].drop_duplicates()
    x=o['applicants'].merge(a[['appln_id',K]],on='appln_id',validate='many_to_one'); x['psn']=x.psn_name.map(norm); x['han']=x.han_name.map(norm); x['firm']=x.psn.map(lambda n:canonical(n)); corp=x.psn_sector.fillna('').str.contains('COMPANY'); known=set(x.loc[corp,'firm'])|set(ALIASES.values()); known.discard(''); h=x.loc[corp & x.han.ne(''),['han','firm']].drop_duplicates().groupby('han').firm.agg(lambda v:v.iloc[0] if v.nunique()==1 else None).dropna(); unknown=x.psn_sector.fillna('UNKNOWN').eq('UNKNOWN'); mask=unknown & ~x.firm.isin(known); x.loc[mask,'firm']=x.loc[mask,'han'].map(h).fillna(x.loc[mask,'firm']); x['included']=(corp | (unknown & x.firm.isin(known))) & x.firm.ne(''); owners=x.loc[x.included & ~x.firm.map(quarantined),[K,'firm']].drop_duplicates(); x['roster_excluded']=x.firm.map(quarantined); x[['psn_name','han_name','psn_sector','firm','included','roster_excluded']].drop_duplicates().to_csv(out/'applicant_mapping.csv',index=False)
    cls=s['ipc'][[K,'ipc_class_symbol']].copy(); cls['class']=cls.ipc_class_symbol.str.replace(' ','',regex=False).str[:4]; cls=cls.loc[cls['class'].str.fullmatch(r'[A-H][0-9]{2}[A-Z]',na=False),[K,'class']].drop_duplicates(); cutoff=pd.Timestamp(f"{m['last_complete_year']}-12-31")
    def panel(start,end,horizon):
        q=f[f.year.between(start,end)&f.pub.le(cutoff-pd.DateOffset(years=horizon))].copy(); dc=c.join(q[['pub']],on='cited_family',how='inner'); ok=dc.date.ge(dc.pub)&dc.date.le(dc.pub+pd.DateOffset(years=horizon)); q['citations']=q.index.to_series().map(dc[ok].groupby('cited_family').citing_family.nunique()).fillna(0).astype(int); nat=a[a.appln_kind.eq('A')&a.appln_auth.ne('WO')&a.filing.le(cutoff)&a.published.le(cutoff)&a[K].isin(q.index)].copy(); q['globalization']=nat.groupby(K).appln_auth.nunique(); g=nat[nat.filing.le(cutoff-pd.DateOffset(years=5))].copy(); g['outcome']=np.where(g.grant_date.notna(),g.grant_date.le(cutoff).astype(float),np.where(g.granted.eq('N'),0.,np.nan)); q['grant_eligible']=g.groupby(K).size(); g=g[g.outcome.notna()].copy(); g['filing_year']=g.filing.dt.year; g['expected']=g.groupby(['appln_auth','filing_year']).outcome.transform('mean').where(g.groupby(['appln_auth','filing_year']).outcome.transform('size').ge(10),g.groupby('appln_auth').outcome.transform('mean')); q['grant_known']=g.groupby(K).size(); q['grant_yes']=g.groupby(K).outcome.sum(); q['expected']=g.groupby(K).expected.sum(); q['family_success']=q.grant_yes/q.grant_known; cc=cls.merge(q[['year','citations']],left_on=K,right_index=True); cc['w']=1/cc.groupby(K)['class'].transform('size'); cc['wx']=cc.w*cc.citations; gg=cc.groupby(['year','class']); mu=gg.wx.sum()/gg.w.sum(); cc=cc.join(mu.rename('mu'),on=['year','class']).join(gg[K].nunique().rename('n'),on=['year','class']); cc['mu']=cc.mu.where(cc.n.ge(10),cc.year.map(q.groupby('year').citations.mean())); cc['ratio']=cc.citations.div(cc.mu.where(cc.mu.gt(0))).where(cc.mu.ne(0),0); q['influence']=cc.groupby(K).ratio.mean(); return q
    def aggregate(q,links):
        g=links.drop_duplicates().merge(q,left_on=K,right_index=True).groupby('firm'); t=g[['influence','globalization','family_success','citations']].mean(); t['n_families']=g[K].nunique(); t['volume']=t.n_families/len(q); t['success']=g.grant_yes.sum()/g.grant_known.sum().replace(0,np.nan); t['office_adjusted']=g.grant_yes.sum()/g.expected.sum().replace(0,np.nan); t['grant_coverage']=g.grant_known.sum()/g.grant_eligible.sum().replace(0,np.nan)
        for k in ['influence','globalization','family_success']: t[k+'_coverage']=g[k].count()/t.n_families
        return t
    def shortlist(t):
        v=t[t.n_families.ge(5)&t.influence_coverage.ge(.8)&t.globalization_coverage.ge(.8)&t.family_success_coverage.ge(.8)&t.grant_coverage.ge(.8)].dropna(subset=M).sort_values('n_families',ascending=False,kind='stable').head(20).copy(); v['present_score']=ranks(v); v['present_rank']=v.present_score.rank(ascending=False,method='min').astype(int); return v.sort_values('present_rank')
    # Contemporary portfolio: same publication cutoff, all observed priority years
    # from 2010. Recent volume includes published families, not projected filings.
    allq=f[f.year.between(2010,cutoff.year)&f.pub.le(cutoff)].copy()
    links=owners.merge(allq,left_on=K,right_index=True)
    total=links.groupby('firm')[K].nunique().rename('n_families')
    current=total.to_frame()
    current['volume']=current.n_families/len(allq)
    current['recent_families']=links[links.year.ge(2021)].groupby('firm')[K].nunique().reindex(current.index,fill_value=0)
    # One-year fixed citation exposure, normalized in IPC/priority cohorts.
    # Do not treat families lacking a full year of exposure as uncited.
    impact=panel(2010,cutoff.year,1)
    mature=panel(2010,cutoff.year,5)
    imp=aggregate(impact,owners)
    mat=aggregate(mature,owners)
    current['influence']=imp.influence.where(imp.n_families.ge(5)&imp.influence_coverage.ge(.8))
    current['success']=mat.success.where(mat.n_families.ge(5)&mat.grant_coverage.ge(.8))
    # Fixed three-year jurisdiction exposure, from first publication.
    geo=allq[allq.pub.le(cutoff-pd.DateOffset(years=3))].copy()
    nat=a[a.appln_kind.eq('A')&a.appln_auth.ne('WO')].join(geo[['pub']],on=K,how='inner')
    nat=nat[nat.filing.le(nat.pub+pd.DateOffset(years=3))&nat.published.le(cutoff)]
    geo['globalization']=nat.groupby(K).appln_auth.nunique()
    gl=owners.merge(geo,left_on=K,right_index=True).groupby('firm').globalization
    current['globalization']=gl.mean().where(gl.count().ge(5)&gl.count().div(gl.size()).ge(.8))
    current['influence_n']=imp.n_families
    current['success_n']=mat.n_families
    current['globalization_n']=gl.count()
    roster=current[current.n_families.ge(5)].copy()
    provisional(roster).to_csv(out/'contemporary_present_scores.csv')
    q=panel(2010,2020,5); t=aggregate(q,owners); top=shortlist(t); top['lineage_id']=['lineage-'+hashlib.sha256(n.encode()).hexdigest()[:20] for n in top.index]; check(top.lineage_id.is_unique,'ID collision'); top['release_status']='HISTORICAL_ONLY'; top['current_title_verified']=False; q.to_csv(out/'dated_family_indicators.csv'); t.to_csv(out/'all_historical_indicators.csv'); top.to_csv(out/'historical_present_scores.csv'); sens=[]
    for method in ['rrf','mean']:
        for omit in [None]+M:
            sc=ranks(top,[k for k in M if k!=omit],method); rank=sc.rank(ascending=False,method='min'); sens.append({'method':method,'omitted':omit,'spearman':rank.corr(top.present_rank,method='spearman'),'top4_overlap':len(set(rank.nsmallest(4).index)&set(top.index[:4])),'winner':';'.join(rank[rank.eq(rank.min())].index)})
    v=top.copy(); v['success']=v.office_adjusted; rank=ranks(v).rank(ascending=False,method='min'); sens.append({'method':'office_adjusted','spearman':rank.corr(top.present_rank,method='spearman'),'top4_overlap':len(set(rank.nsmallest(4).index)&set(top.index[:4])),'winner':';'.join(rank[rank.eq(rank.min())].index)}); pd.DataFrame(sens).to_csv(out/'fixed_universe_sensitivity.csv',index=False); modern=panel(2014,2022,3); mt=shortlist(aggregate(modern,owners)); mt.to_csv(out/'recent_3y_sensitivity.csv'); group=owners.copy(); group.loc[group.firm.isin(['BOSTON DYNAMICS','HYUNDAI MOTOR COMPANY']),'firm']='HYUNDAI + BOSTON DYNAMICS (HYPOTHETICAL UNION)'; group=group[group.firm.ne('ALDEBARAN')]; shortlist(aggregate(q,group)).to_csv(out/'hypothetical_group_screen.csv'); recent=x[[K,'firm','included']].drop_duplicates().merge(f[['year','pub']],left_on=K,right_index=True); recent['observed_2021_22']=recent.year.between(2021,2022)&recent.pub.le(cutoff); recent['observed_2023_25_truncated']=recent.year.between(2023,2025)&recent.pub.le(cutoff); recent.groupby(['firm','included'])[['observed_2021_22','observed_2023_25_truncated']].sum().sort_values('observed_2021_22',ascending=False).to_csv(out/'all_observed_names.csv'); common=mt.index.intersection(top.index); manifest={'source_sha256':m['source_sha256'],'input_hashes':{Path(p).name:hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in paths},'cutoff':str(cutoff.date()),'baseline_families':len(q),'baseline_firms':len(top),'citations':int(q.citations.sum()),'grant_eligible':int(q.grant_eligible.sum()),'grant_known':int(q.grant_known.sum()),'grant_yes':int(q.grant_yes.sum()),'recent_families':len(modern),'recent_firms':len(mt),'common':len(common),'recent_rank_spearman':float(top.loc[common,'present_rank'].corr(mt.loc[common,'present_rank'],method='spearman')),'release':'BLOCKED: historical lineages only; source relevance and current ownership unresolved'}; (out/'manifest.json').write_text(json.dumps(manifest,indent=2)); print(json.dumps(manifest,indent=2)); print(top[M+['present_score','present_rank']].to_string())
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('original'); p.add_argument('supplement'); p.add_argument('review'); p.add_argument('out'); v=p.parse_args(); run([v.original,v.supplement,v.review],v.out)

def short_name(n):
    while re.search(SUFFIX,n):
        n=re.sub(SUFFIX,'',n)
    return n
# Only normalize suffixes of curated aliases; do not merge arbitrary homonyms.
SHORT_ALIASES = {short_name(k):v for k,v in ALIASES.items()}
def canonical(n):
    return ALIASES.get(n, SHORT_ALIASES.get(short_name(n),n))
def quarantined(n):
    return short_name(n) == 'UNION BROTHER MACHINERY'

def provisional(t):
    # Fixed equal weights. Missing indicators contribute midpoint for the point
    # estimate and [0,100] for identification bounds, not a measured zero.
    x=t[M].rank(pct=True,method='average')*100
    t=t.copy()
    t['metrics_observed']=x.notna().sum(axis=1)
    t['present_lower']=x.fillna(0).mean(axis=1)
    t['present_upper']=x.fillna(100).mean(axis=1)
    t['present_score']=(t.present_lower+t.present_upper)/2
    t['evidence_level']=np.where(t.metrics_observed.eq(4),'FOUR_INDICATORS','LOW_EVIDENCE')
    t['lineage_id']=['lineage-'+hashlib.sha256(n.encode()).hexdigest()[:20] for n in t.index]
    t['current_title_verified']=False
    return t.sort_values('present_score',ascending=False)


K='docdb_family_id'; P=['citing_family','cited_family']; M=['influence','volume','success','globalization']
def check(ok,msg):
    if not ok: raise ValueError(msg)
def read(path,manifest):
    with zipfile.ZipFile(path) as z:
        raw=z.read(manifest); m=json.loads(raw); out={}
        check(bool(m['tables']),'empty manifest')
        for n,e in m['tables'].items():
            check(hashlib.sha256(z.read(n)).hexdigest()==e['sha256'],n+' hash')
            d=pd.read_csv(z.open(n),low_memory=False); check(len(d)==e['rows'],n+' rows'); out[n[:-4]]=d
    return m,out,hashlib.sha256(raw).hexdigest()
def date(s): return pd.to_datetime(s,format='%Y-%m-%d',errors='coerce')
def ranks(t,metrics=M,method='rrf',weights=None):
    x=t[metrics]; w=pd.Series(weights if weights is not None else [1/len(metrics)]*len(metrics),index=metrics); check(np.isfinite(x.to_numpy()).all(),'incomplete metrics'); r=x.rank(ascending=False,method='min'); score=(w*(len(x)+1)/(len(x)+r)).sum(axis=1)*100 if method=='rrf' else (w*x.div(x.mean().replace(0,np.nan)).fillna(1)).sum(axis=1)*100; return score

def run(paths,out):
    out=Path(out); out.mkdir(parents=True,exist_ok=False)
    m,o,h=read(paths[0],'extraction_manifest.json'); sm,s,_=read(paths[1],'supplement_manifest.json'); rm,r,_=read(paths[2],'review_manifest.json'); check(m['environment']==sm['environment']==rm['environment']=='PROD','PROD'); check(h==sm['original_manifest_sha256']==rm['original_manifest_sha256'],'manifest links'); check(m['source_sha256']==sm['source_sha256']==rm['source_sha256'] and rm['source_exact_id_match'],'source'); check(set(o['sector_families'][K])==set(r['source_ids'][K]),'source IDs')
    a=r['all_members'].copy(); a['appln_kind']=a.appln_kind.str.strip(); a['appln_auth']=a.appln_auth.str.strip(); check(a.appln_id.is_unique and not a.duplicated(['appln_auth','appln_nr','appln_kind']).any(),'application duplicates'); check(a.groupby([K,'ipr_type']).size().sort_index().equals(r['application_counts'].set_index([K,'ipr_type']).n.sort_index()),'application counts'); a=a[a.ipr_type.eq('PI')].copy(); check(set(a.appln_id)==set(o['applications'].appln_id),'PI application IDs'); check(set(a[K])==set(s['family_types'].loc[s['family_types'].ipr_type.eq('PI'),K]),'PI family IDs'); p=r['publication_dates_grants'].merge(a[['appln_id',K]],on=['appln_id',K],validate='many_to_one'); p['date']=date(p.publn_date); check(p.pat_publn_id.is_unique and p.date.notna().all(),'publication records'); a['filing']=date(a.appln_filing_date); a['priority']=date(a.earliest_filing_date); prior=r['priority_dates'].merge(a[['appln_id',K]],on='appln_id'); prior['priority']=date(prior.priority_date); f=pd.DataFrame({'priority':pd.concat([a.groupby(K).priority.min(),prior.groupby(K).priority.min()],axis=1).min(axis=1),'pub':p.groupby(K).date.min()}); check(f.pub.ge(f.priority).all() and f.pub.equals(date(a.earliest_publn_date).groupby(a[K]).min()),'family chronology'); f['year']=f.priority.dt.year; a['published']=a.appln_id.map(p.groupby('appln_id').date.min()); a['grant_date']=a.appln_id.map(p[p.publn_first_grant.eq('Y')].groupby('appln_id').date.min()); check(not (a.grant_date.notna() & (a.grant_date.lt(a.filing)|a.granted.ne('Y'))).any(),'grant chronology')
    pairs=r['family_citation_pairs']; c=pd.concat([r['citation_publication_path'],r['citation_application_path']],ignore_index=True); check(not pairs.duplicated(P).any() and pairs.groupby('cited_family').size().sort_index().equals(r['forward_counts'].set_index('cited_family').n.sort_index()),'citation counts'); check(set(map(tuple,pairs[P].to_numpy()))==set(map(tuple,c[P].drop_duplicates().to_numpy()))==set(map(tuple,o['forward_citations'][P].to_numpy())),'citation paths'); c['date']=date(c.citing_date); check(c.date.notna().all(),'citation dates'); c=c[P+['date']].drop_duplicates()
    x=o['applicants'].merge(a[['appln_id',K]],on='appln_id',validate='many_to_one'); x['psn']=x.psn_name.map(norm); x['han']=x.han_name.map(norm); x['firm']=x.psn.map(lambda n:ALIASES.get(n,n)); corp=x.psn_sector.fillna('').str.contains('COMPANY'); known=set(x.loc[corp,'firm'])|set(ALIASES.values()); known.discard(''); h=x.loc[corp & x.han.ne(''),['han','firm']].drop_duplicates().groupby('han').firm.agg(lambda v:v.iloc[0] if v.nunique()==1 else None).dropna(); unknown=x.psn_sector.fillna('UNKNOWN').eq('UNKNOWN'); mask=unknown & ~x.firm.isin(known); x.loc[mask,'firm']=x.loc[mask,'han'].map(h).fillna(x.loc[mask,'firm']); x['included']=(corp | (unknown & x.firm.isin(known))) & x.firm.ne(''); owners=x.loc[x.included,[K,'firm']].drop_duplicates(); x[['psn_name','han_name','psn_sector','firm','included']].drop_duplicates().to_csv(out/'applicant_mapping.csv',index=False)
    cls=s['ipc'][[K,'ipc_class_symbol']].copy(); cls['class']=cls.ipc_class_symbol.str.replace(' ','',regex=False).str[:4]; cls=cls.loc[cls['class'].str.fullmatch(r'[A-H][0-9]{2}[A-Z]',na=False),[K,'class']].drop_duplicates(); cutoff=pd.Timestamp(f"{m['last_complete_year']}-12-31")
    def panel(start,end,horizon):
        q=f[f.year.between(start,end)&f.pub.le(cutoff-pd.DateOffset(years=horizon))].copy(); dc=c.join(q[['pub']],on='cited_family',how='inner'); ok=dc.date.ge(dc.pub)&dc.date.le(dc.pub+pd.DateOffset(years=horizon)); q['citations']=q.index.to_series().map(dc[ok].groupby('cited_family').citing_family.nunique()).fillna(0).astype(int); nat=a[a.appln_kind.eq('A')&a.appln_auth.ne('WO')&a.filing.le(cutoff)&a.published.le(cutoff)&a[K].isin(q.index)].copy(); q['globalization']=nat.groupby(K).appln_auth.nunique(); g=nat[nat.filing.le(cutoff-pd.DateOffset(years=5))].copy(); g['outcome']=np.where(g.grant_date.notna(),g.grant_date.le(cutoff).astype(float),np.where(g.granted.eq('N'),0.,np.nan)); q['grant_eligible']=g.groupby(K).size(); g=g[g.outcome.notna()].copy(); g['filing_year']=g.filing.dt.year; g['expected']=g.groupby(['appln_auth','filing_year']).outcome.transform('mean').where(g.groupby(['appln_auth','filing_year']).outcome.transform('size').ge(10),g.groupby('appln_auth').outcome.transform('mean')); q['grant_known']=g.groupby(K).size(); q['grant_yes']=g.groupby(K).outcome.sum(); q['expected']=g.groupby(K).expected.sum(); q['family_success']=q.grant_yes/q.grant_known; cc=cls.merge(q[['year','citations']],left_on=K,right_index=True); cc['w']=1/cc.groupby(K)['class'].transform('size'); cc['wx']=cc.w*cc.citations; gg=cc.groupby(['year','class']); mu=gg.wx.sum()/gg.w.sum(); cc=cc.join(mu.rename('mu'),on=['year','class']).join(gg[K].nunique().rename('n'),on=['year','class']); cc['mu']=cc.mu.where(cc.n.ge(10),cc.year.map(q.groupby('year').citations.mean())); cc['ratio']=cc.citations.div(cc.mu.where(cc.mu.gt(0))).where(cc.mu.ne(0),0); q['influence']=cc.groupby(K).ratio.mean(); return q
    def aggregate(q,links):
        g=links.drop_duplicates().merge(q,left_on=K,right_index=True).groupby('firm'); t=g[['influence','globalization','family_success','citations']].mean(); t['n_families']=g[K].nunique(); t['volume']=t.n_families/len(q); t['success']=g.grant_yes.sum()/g.grant_known.sum().replace(0,np.nan); t['office_adjusted']=g.grant_yes.sum()/g.expected.sum().replace(0,np.nan); t['grant_coverage']=g.grant_known.sum()/g.grant_eligible.sum().replace(0,np.nan)
        for k in ['influence','globalization','family_success']: t[k+'_coverage']=g[k].count()/t.n_families
        return t
    def shortlist(t):
        v=t[t.n_families.ge(5)&t.influence_coverage.ge(.8)&t.globalization_coverage.ge(.8)&t.family_success_coverage.ge(.8)&t.grant_coverage.ge(.8)].dropna(subset=M).sort_values('n_families',ascending=False,kind='stable').head(20).copy(); v['present_score']=ranks(v); v['present_rank']=v.present_score.rank(ascending=False,method='min').astype(int); return v.sort_values('present_rank')
    q=panel(2010,2020,5); t=aggregate(q,owners); top=shortlist(t); top['lineage_id']=['lineage-'+hashlib.sha256(n.encode()).hexdigest()[:20] for n in top.index]; check(top.lineage_id.is_unique,'ID collision'); top['release_status']='HISTORICAL_ONLY'; top['current_title_verified']=False; q.to_csv(out/'dated_family_indicators.csv'); t.to_csv(out/'all_historical_indicators.csv'); top.to_csv(out/'historical_present_scores.csv'); sens=[]
    for method in ['rrf','mean']:
        for omit in [None]+M:
            sc=ranks(top,[k for k in M if k!=omit],method); rank=sc.rank(ascending=False,method='min'); sens.append({'method':method,'omitted':omit,'spearman':rank.corr(top.present_rank,method='spearman'),'top4_overlap':len(set(rank.nsmallest(4).index)&set(top.index[:4])),'winner':';'.join(rank[rank.eq(rank.min())].index)})
    v=top.copy(); v['success']=v.office_adjusted; rank=ranks(v).rank(ascending=False,method='min'); sens.append({'method':'office_adjusted','spearman':rank.corr(top.present_rank,method='spearman'),'top4_overlap':len(set(rank.nsmallest(4).index)&set(top.index[:4])),'winner':';'.join(rank[rank.eq(rank.min())].index)}); pd.DataFrame(sens).to_csv(out/'fixed_universe_sensitivity.csv',index=False); modern=panel(2014,2022,3); mt=shortlist(aggregate(modern,owners)); mt.to_csv(out/'recent_3y_sensitivity.csv'); group=owners.copy(); group.loc[group.firm.isin(['BOSTON DYNAMICS','HYUNDAI MOTOR COMPANY']),'firm']='HYUNDAI + BOSTON DYNAMICS (HYPOTHETICAL UNION)'; group=group[group.firm.ne('ALDEBARAN')]; shortlist(aggregate(q,group)).to_csv(out/'hypothetical_group_screen.csv'); recent=x[[K,'firm','included']].drop_duplicates().merge(f[['year','pub']],left_on=K,right_index=True); recent['observed_2021_22']=recent.year.between(2021,2022)&recent.pub.le(cutoff); recent['observed_2023_25_truncated']=recent.year.between(2023,2025)&recent.pub.le(cutoff); recent.groupby(['firm','included'])[['observed_2021_22','observed_2023_25_truncated']].sum().sort_values('observed_2021_22',ascending=False).to_csv(out/'all_observed_names.csv'); common=mt.index.intersection(top.index); manifest={'source_sha256':m['source_sha256'],'input_hashes':{Path(p).name:hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in paths},'cutoff':str(cutoff.date()),'baseline_families':len(q),'baseline_firms':len(top),'citations':int(q.citations.sum()),'grant_eligible':int(q.grant_eligible.sum()),'grant_known':int(q.grant_known.sum()),'grant_yes':int(q.grant_yes.sum()),'recent_families':len(modern),'recent_firms':len(mt),'common':len(common),'recent_rank_spearman':float(top.loc[common,'present_rank'].corr(mt.loc[common,'present_rank'],method='spearman')),'release':'BLOCKED: historical lineages only; source relevance and current ownership unresolved'}; (out/'manifest.json').write_text(json.dumps(manifest,indent=2)); print(json.dumps(manifest,indent=2)); print(top[M+['present_score','present_rank']].to_string())
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('original'); p.add_argument('supplement'); p.add_argument('review'); p.add_argument('out'); v=p.parse_args(); run([v.original,v.supplement,v.review],v.out)
