"""Step 3 reproducible patent-based applicant-lineage scoring. Python 3, pandas/numpy/matplotlib.
Usage: python step3_final.py original.zip supplement.zip output_dir
"""
import argparse, hashlib, json, re, unicodedata, zipfile
from pathlib import Path
import numpy as np
import pandas as pd

K='docdb_family_id'
METRICS=['influence','volume','success','globalization']
WEIGHTS=dict.fromkeys(METRICS,.25)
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

def sha(x):return hashlib.sha256(x).hexdigest()
def load(path,mname):
 with zipfile.ZipFile(path) as z:
  raw=z.read(mname);m=json.loads(raw); tables={}
  if not isinstance(m.get('tables'),dict) or not m['tables']:raise ValueError('Empty or missing table manifest')
  for n,v in m['tables'].items():
   b=z.read(n)
   if sha(b)!=v['sha256']:raise ValueError('Checksum mismatch: '+n)
   t=pd.read_csv(z.open(n),low_memory=False)
   if len(t)!=v['rows']:raise ValueError('Row count mismatch: '+n)
   tables[n[:-4]]=t
 return m,tables,sha(raw)

def prepare(original,supp):
 m,t,h=load(original,'extraction_manifest.json');s,u,_=load(supp,'supplement_manifest.json')
 assert s['original_manifest_sha256']==h and s['source_sha256']==m['source_sha256'] and m['environment']==s['environment']=='PROD'
 a=t['applications'].copy();ids=t['sector_families'][K]; assert ids.is_unique and a.appln_id.is_unique
 assert set(a[K])==set(u['family_types'].loc[u['family_types'].ipr_type.eq('PI'),K])
 f=pd.DataFrame(index=pd.Index(sorted(a[K].unique()),name=K));a['filing']=a.appln_filing_year.where(a.appln_filing_year.between(1800,2026));p=t['priority_claims'].merge(a[['appln_id',K]],on='appln_id');p['year']=pd.to_datetime(p.priority_date,errors='coerce').dt.year
 f['year']=pd.concat([a.groupby(K).earliest_filing_year.min(),p.groupby(K).year.min()],axis=1).min(axis=1);f['pub']=a.groupby(K).earliest_publn_year.min()
 o=t['applicants'].merge(a[['appln_id',K]],on='appln_id');o['psn']=o.psn_name.map(norm);o['han']=o.han_name.map(norm);o['firm']=o.psn.map(lambda x:ALIASES.get(x,x));is_company=o.psn_sector.fillna('').str.contains('COMPANY');known=set(o.loc[is_company,'firm'])|set(ALIASES.values());known.discard('')
 # Recover UNKNOWN only when exact normalized name maps to a known company, or HAN maps uniquely to one company.
 han=o.loc[is_company & o.han.ne(''),['han','firm']].drop_duplicates();hm=han.groupby('han').firm.agg(lambda x:x.iloc[0] if x.nunique()==1 else None).dropna()
 unknown=o.psn_sector.fillna('UNKNOWN').eq('UNKNOWN');mask=unknown & ~o.firm.isin(known);o.loc[mask,'firm']=o.loc[mask,'han'].map(hm).fillna(o.loc[mask,'firm']);o['company']=is_company | (unknown & o.firm.isin(known));owners=o.loc[o.company & o.firm.ne(''),[K,'firm']].drop_duplicates();
 o[['psn_name','han_name','psn_sector','firm','company']].drop_duplicates().to_csv(OUT/'applicant_mapping.csv',index=False)
 a['appln_auth']=a.appln_auth.str.strip();a['appln_kind']=a.appln_kind.str.strip();nat=a[a.appln_auth.notna()&~a.appln_auth.isin(['WO',''])&a.appln_kind.isin(['A','W'])].copy();f['globalization']=nat.groupby(K).appln_auth.nunique();f['quadrilateral']=nat.groupby(K).appln_auth.agg(lambda x:float({'CN','EP','JP','US'}.issubset(x)))
 cit=t['forward_citations'].drop_duplicates(['citing_family','cited_family']).merge(t['citing_family_dates'],on='citing_family',how='left',validate='many_to_one');cit=cit[cit.citing_family.ne(cit.cited_family)];cit['lag']=cit.citing_year-cit.cited_family.map(f.pub)
 cc=t['cpc'].merge(a[['appln_id',K]],on='appln_id');ic=u['ipc'];classes={}
 for name,tab in [('ipc',ic),('cpc',cc)]:
  tab=tab.copy();tab['class']=tab[name+'_class_symbol'].str.replace(' ','',regex=False).str[:4];classes[name]=tab.loc[tab['class'].str.fullmatch(r'[A-HY][0-9]{2}[A-Z]',na=False),[K,'class']].drop_duplicates()
 return m,f,nat,cit,classes,owners,t

def family_panel(f,nat,cit,classes,last,start,end,horizon,scheme='ipc',grant_age=5):
 # Common mature portfolio: all dimensions refer to same first-published cohort.
 q=f[f.year.between(start,end)&f.pub.between(1800,last-horizon)&f.pub.ge(f.year)].copy()
 count=cit[cit.lag.between(0,horizon)].groupby('cited_family').citing_family.nunique();q['citations']=q.index.to_series().map(count).fillna(0);q.loc[q.index.isin(cit.loc[cit.citing_year.isna(),'cited_family']),'citations']=np.nan
 c=classes[scheme].merge(q[['year','citations']],left_on=K,right_index=True);c['w']=1/c.groupby(K)['class'].transform('size');c['weighted']=c.w*c.citations;g=c.dropna(subset=['citations']).groupby(['year','class']);mu=g.weighted.sum()/g.w.sum();n=g[K].nunique();c=c.join(mu.rename('mean'),on=['year','class']).join(n.rename('cohort_n'),on=['year','class']);c['mean']=c['mean'].where(c.cohort_n.ge(10),c.year.map(q.groupby('year').citations.mean()));c['ratio']=c.citations.div(c['mean'].where(c['mean'].gt(0))).where(c['mean'].ne(0),0).where(c.citations.notna());q['influence']=c.groupby(K).ratio.mean()
 q['influence_year_only']=q.citations.div(q.year.map(q.groupby('year').citations.mean()).replace(0,np.nan)).fillna(0).where(q.citations.notna())
 g=nat[nat[K].isin(q.index)&nat.filing.le(last-grant_age)&nat.granted.isin(['Y','N'])].copy();g['grant']=g.granted.eq('Y').astype(int);g['expected']=g.groupby(['appln_auth','filing']).grant.transform('mean');n=g.groupby(['appln_auth','filing']).grant.transform('size');g['expected']=g.expected.where(n.ge(10),g.groupby('appln_auth').grant.transform('mean'))
 q['grant_n']=g.groupby(K).grant.size();q['grant_yes']=g.groupby(K).grant.sum();q['expected']=g.groupby(K).expected.sum();q['family_success']=q.grant_yes/q.grant_n;q['ep_success']=g[g.appln_auth.eq('EP')].groupby(K).grant.mean();return q

def aggregate(q,owners):
 l=owners.drop_duplicates([K,'firm']).merge(q,left_on=K,right_index=True);g=l.groupby('firm');t=g[['influence','globalization','quadrilateral','family_success','ep_success','influence_year_only','citations']].mean();t['n_families']=g[K].nunique();t['volume']=t.n_families/len(q);t['success']=g.grant_yes.sum()/g.grant_n.sum();t['office_adjusted']=g.grant_yes.sum()/g.expected.sum().replace(0,np.nan);t['n_granted']=g.grant_yes.sum();t['n_applications']=g.grant_n.sum();
 for k in ['influence','globalization','family_success']:t[k+'_coverage']=g[k].count()/t.n_families
 return t,l

def combine(t,w,method='rrf'):
 w=pd.Series(w,dtype=float)
 if method not in {'rrf','mean'} or w.empty or not np.isfinite(w).all() or (w<0).any() or w.sum()<=0:raise ValueError('Invalid method or weights')
 w=w/w.sum();x=t[w.index]
 if x.empty or not np.isfinite(x.to_numpy(dtype=float)).all():raise ValueError('Missing or nonfinite metrics')
 if method=='rrf':return 100*(w*(len(t)+1)/(len(t)+x.rank(ascending=False,method='min'))).sum(axis=1)
 return 100*(x.div(x.mean().replace(0,np.nan)).fillna(1)*w).sum(axis=1)

def select(t,min_n=5):
 return t[t.n_families.ge(min_n)&t.influence_coverage.ge(.8)&t.globalization_coverage.ge(.8)&t.family_success_coverage.ge(.8)].dropna(subset=METRICS).sort_values(['n_families'],ascending=False,kind='stable').head(20).copy()

def main(original,supp,out):
 global OUT;OUT=Path(out);OUT.mkdir(parents=True,exist_ok=False)
 m,f,nat,cit,classes,owners,raw=prepare(original,supp);last=m['last_complete_year'];q=family_panel(f,nat,cit,classes,last,2010,2020,5);t,l=aggregate(q,owners);top=select(t);assert len(top)>1;top['present_score']=combine(top,WEIGHTS);top['present_rank']=top.present_score.rank(ascending=False,method='min').astype(int);top['firm_id']=top.index.map(lambda x:re.sub(r'[^a-z0-9]+','-',x.lower()).strip('-'))
 q.to_csv(OUT/'family_indicators.csv');t.to_csv(OUT/'all_firm_indicators.csv');top.sort_values('present_rank').to_csv(OUT/'present_scores.csv');print('baseline',len(q),len(top));print(top.sort_values('present_rank')[['n_families','influence','volume','success','globalization','present_score','present_rank']].to_string())
 schemes={'equal':WEIGHTS,'tutorial_impact':{'influence':.4,'volume':.15,'success':.2,'globalization':.25},'globalization_first':{'influence':.25,'volume':.15,'success':.2,'globalization':.4},'volume_first':{'influence':.15,'volume':.4,'success':.2,'globalization':.25}};schemes.update({'without_'+k:{j:1 for j in METRICS if j!=k} for k in METRICS});ranks=pd.DataFrame({method+'_'+name:combine(top,w,method).rank(ascending=False,method='min') for method in ['rrf','mean'] for name,w in schemes.items()});
 for col,replace in [('office_adjusted','success'),('family_success','success'),('quadrilateral','globalization'),('influence_year_only','influence')]:
  v=top.copy();v[replace]=v[col];ranks[col]=combine(v,WEIGHTS).rank(ascending=False,method='min')
 # Use a separate company-only fractional sensitivity, not market share of all applicants.
 frac=owners.assign(weight=1/owners.groupby(K).firm.transform('size')).loc[lambda x:x[K].isin(q.index)].groupby('firm').weight.sum()/len(q)
 v=top.copy();v['volume']=frac;ranks['company_fractional_volume']=combine(v,WEIGHTS).rank(ascending=False,method='min')
 ranks.to_csv(OUT/'robustness_ranks.csv');ranks.corr(method='spearman')['rrf_equal'].to_csv(OUT/'robustness_correlations.csv')
 v=select(t,10);v['score']=combine(v,WEIGHTS);v['rank']=v.score.rank(ascending=False,method='min');v.sort_values('rank').to_csv(OUT/'minimum_10_families.csv')
 # Categorized forward pairs, descriptive only; absence of a category is not a negative finding.
 keys=['citing_publn','citn_replenished','citn_id'];d=raw['detailed_citations'].merge(raw['citation_categories'],on=keys,how='inner');d['pubyear']=pd.to_datetime(d.citing_date,errors='coerce').dt.year;d['lag']=d.pubyear-d.cited_family.map(q.pub);d=d[d.lag.between(0,5)&d.cited_family.isin(q.index)].copy();d=d[d.citn_categ.fillna('').str.strip().ne('')].copy();d['xi']=d.citn_categ.str.strip().str.upper().str.contains('[XI]',regex=True,na=False);cat=d.groupby(['cited_family','citing_family']).xi.max().reset_index();cat['categorized']=1;cat=cat.rename(columns={'cited_family':K});x=cat.groupby(K)[['xi','categorized']].sum();x=owners.merge(x,left_on=K,right_index=True);x=x.groupby('firm')[['xi','categorized']].sum();x['xi_share_of_categorized_pairs']=x.xi/x.categorized;x.to_csv(OUT/'categorized_prior_art.csv')
 # Recent companies are listed separately, not assigned zero mature present value.
 recent=f[f.year.between(2021,2022)];v=owners.merge(recent,left_on=K,right_index=True).groupby('firm')[K].nunique().rename('recent_families').to_frame();v['mature_families']=t.n_families.reindex(v.index).fillna(0).astype(int);v['scored_baseline']=v.index.isin(top.index);v.sort_values('recent_families',ascending=False).to_csv(OUT/'recent_portfolios.csv')
 # Alternative cohorts: independent eligible shortlists; report intersection-only ranking correlation.
 rows=[]
 for start,end,h,cls in [(2010,2018,5,'ipc'),(2014,2020,5,'ipc'),(2010,2018,7,'ipc'),(2014,2022,3,'ipc'),(2010,2020,5,'cpc')]:
  z=family_panel(f,nat,cit,classes,last,start,end,h,cls);tt,_=aggregate(z,owners);v=select(tt);v['score']=combine(v,WEIGHTS);v['rank']=v.score.rank(ascending=False,method='min');label=f'{start}_{end}_{h}y_{cls}';v.to_csv(OUT/(label+'.csv'));common=v.index.intersection(top.index);rows.append({'scenario':label,'families':len(z),'firms':len(v),'common_firms':len(common),'spearman_common':top.loc[common,'present_rank'].corr(v.loc[common,'rank'],method='spearman') if len(common)>2 else None})
 pd.DataFrame(rows).to_csv(OUT/'temporal_sensitivity.csv',index=False)
 # Portfolio sampling stability conditional on cohort means, shortlist and ownership mapping.
 rng=np.random.default_rng(42);boot=[];groups={name:l[l.firm.eq(name)] for name in top.index};n=len(q);pos={i:j for j,i in enumerate(q.index)}
 for _ in range(500):
  w=rng.multinomial(n,np.full(n,1/n));vals=[]
  for name,g in groups.items():
   ww=np.array([w[pos[i]] for i in g[K]]);avg=lambda x:np.average(x[~np.isnan(x)],weights=ww[~np.isnan(x)]) if ww[~np.isnan(x)].sum() else np.nan
   den=np.nansum(ww*g.grant_n);vals.append([avg(g.influence.to_numpy()),ww.sum()/n,np.nansum(ww*g.grant_yes)/den if den else np.nan,avg(g.globalization.to_numpy())])
  v=pd.DataFrame(vals,index=top.index,columns=METRICS)
  if v.notna().all().all():boot.append(combine(v,WEIGHTS).rank(ascending=False,method='min'))
 b=pd.DataFrame(boot);interval=pd.DataFrame({'rank_p05':b.quantile(.05),'rank_median':b.median(),'rank_p95':b.quantile(.95),'top3_frequency':b.le(3).mean()});interval.to_csv(OUT/'bootstrap_rank_intervals.csv');top.join(interval).sort_values('present_rank').to_csv(OUT/'present_scores.csv')
 # Annual full sector shares (observed years only, recent flagged).
 annual=f[['year']].reset_index();v=owners.merge(annual,on=K);g=v.groupby(['firm','year'])[K].nunique().rename('families').reset_index();g['share']=g.families/g.year.map(annual.groupby('year')[K].nunique());g['truncated']=g.year.ge(2023);g.to_csv(OUT/'annual_shares.csv',index=False)
 (OUT/'manifest.json').write_text(json.dumps({'input_original_sha256':sha(Path(original).read_bytes()),'input_supplement_sha256':sha(Path(supp).read_bytes()),'edition_declared':m['edition'],'observation_cutoff':last,'scope_PI_families':len(f),'baseline_families':len(q),'baseline_firms':len(top),'window':[2010,2020],'horizon':5,'minimum_families':5,'coverage_gate':.8,'weights':WEIGHTS,'bootstrap_valid_draws':len(b),'provisional':True},indent=2))
 import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
 s=top.sort_values('present_score');fig,ax=plt.subplots(figsize=(10,max(4,len(s)*.42)));ax.barh(s.index,s.present_score);ax.set_xlabel('Present score (RRF; 100 = first on all four indicators)');ax.set_title('Mature humanoid robotics patent portfolios | provisional');fig.tight_layout();fig.savefig(OUT/'ranking.png',dpi=180);fig.savefig(OUT/'ranking.svg');plt.close(fig)
 s=top.sort_values('present_rank');v=s[METRICS].rank(ascending=False,method='min');fig,ax=plt.subplots(figsize=(8,max(4,len(s)*.44)));im=ax.imshow(v,aspect='auto',cmap='viridis_r');ax.set_xticks(range(4),METRICS);ax.set_yticks(range(len(s)),s.index);fig.colorbar(im,ax=ax,label='Indicator rank');ax.set_title('Four dimensions | rank 1 is strongest');fig.tight_layout();fig.savefig(OUT/'indicators.png',dpi=180);fig.savefig(OUT/'indicators.svg');plt.close(fig)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('original');p.add_argument('supplement');p.add_argument('out');a=p.parse_args();main(a.original,a.supplement,a.out)
