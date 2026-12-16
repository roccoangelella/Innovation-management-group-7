"""Step 3: observed applicant-lineage patent scores, not current legal ownership.
Usage: python src/step3_present_value.py original.zip supplement.zip review.zip output_dir
The frozen reviewed historical CORE/extended tables are separate benchmarks.

Entity resolution & group-level boundary policy (frozen for Step 4 join):
- Unit of analysis: operating-entity / brand lineage, NOT conglomerate parent roll-ups.
- Merged: (1) normalized legal-form variants via stemmed PSN/HAN matching;
  (2) documented same-entity legal renames or official bilingual/pinyin equivalents
      (e.g., Sony Corporation / Sony Group; Kepler Exploration -> Kepler Robot;
      Humanoid Robot (Shanghai) -> Renxing Robot Shanghai, verified in family 94568590);
  (3) dedicated single-brand humanoid operating arms in GROUPS;
  (4) documented family-specific transfers (FOURIER_TRANSFER_FAMILIES).
- Kept separate: distinct operating subsidiaries/affiliates without blanket title transfer
  (Google / X Development / Schaft; Hyundai Motor / Hyundai Rotem / Boston Dynamics;
  Sony Corporation / Sony Interactive Entertainment; SoftBank Group / Aldebaran), and
  distinct regional "Renxing" (pinyin for "humanoid") entities.
- Research institutes and public-private innovation centers that are legally incorporated
  or PATSTAT-tagged COMPANY are retained in the sector roster and explicitly flagged via
  entity_type = INSTITUTE_OR_CENTER for downstream M&A vs. partnership filtering.
"""
import argparse
import hashlib
import json
import re
import unicodedata
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

K = 'docdb_family_id'
METRICS = ['influence', 'volume', 'success', 'globalization']
SOURCE_HASH = 'de06e29a8c9053a80183ee3ed2e739d6e552892c528f8b93cb348adc70fc6132'
SUFFIX = r' (?:CO LTD|CO LIMITED|CORP LTD|CO|LTD|LIMITED|INC|CORP|CORPORATION|COMPANY|LLC|GMBH|SPA|SA|SL|BV|NV|AG|PLC)$'
# Explicit lineage/brand links, not blanket transfers of current patent rights.
GROUPS = {
    'ALDEBARAN': ['ALDEBARAN ROBOTICS', 'ALDEBARAN ROBOTIKS', 'SOFTBANK ROBOTICS EUROPE', '软银机器人欧洲公司'],
    'UBTECH ROBOTICS': ['SHENZHEN UBTECH TECHNOLOOGY', 'SHENZHEN UBTECH TECHNOLOGY', 'SHENZHEN UBTECH', 'UBTECH EDUCATION SHENZHEN', 'SHENZHEN YOUSHIJIE ROBOT', 'SHENZHEN YOUSHIJIE ROBOTICS'],
    'BOSTON DYNAMICS': [],
    'HONDA MOTOR COMPANY': [],
    'HYUNDAI MOTOR COMPANY': [],
    'KAWASAKI HEAVY INDUSTRIES': ['KAWASAKI HEAVY IND', 'KAWASAKI HEAVY INDUSTRY JOINT STOCK AGENCY'],
    'UNITREE ROBOTICS': ['HANGZHOU UNITREE TECHNOLOGY', 'HANGZHOU YUSHU TECHNOLOGY', 'UNITREE TECHNOLOGY'],
    'FOURIER INTELLIGENCE': ['SHANGHAI FOURIER INTELLIGENT TECHNOLOGY', 'SHANGHAI FOURIER INTELLIGENCE'],
    'ZHUJI POWER (LIMX DYNAMICS)': ['SHENZHEN ZHUJI POWER TECHNOLOGY', 'BEIJING ZHUJI POWER TECHNOLOGY'],
    'XIAOMI': ['BEIJING XIAOMI ROBOT TECHNOLOGY'],
    'FIGURE AI': ['FIGURE AL'],
    'SHANGHAI KEPLER ROBOT': ['SHANGHAI KEPLER EXPLORATION ROBOT'],
    'RAINBOW ROBOTICS': [],
    'AGILITY ROBOTICS': [],
    'APPTRONIK': [],
    'CHENGDU VONXAN AUTOMATION SCIENCE TECHNOLOGY COMPANY': ['CHENGDU VONXAN AUTOMATION TECHNOLOGY', 'CHENGDU VONXAN AUTOMATION SCIENCE TECHNOLOGY'],
    # Corporate legal rename (April 2021): Sony Corporation -> Sony Group Corporation (same entity; SIE kept separate).
    'SONY CORPORATION': ['SONY GROUP'],
    # Verified bilingual/pinyin pair of the same entity in DOCDB family 94568590 (CN vs PCT filing);
    # other regional "Renxing" ("humanoid") entities are distinct legal entities and remain separate.
    'RENXING ROBOT SHANGHAI': ['HUMANOID ROBOT SHANGHAI'],
}
# Both observed Fourier Power families have documented transfers to Shanghai Fourier
# (CN116605329A and CN116619361B); map only these two families.
FOURIER_TRANSFER_FAMILIES = {87674064, 87620627}
QUARANTINE = 'UNION BROTHER MACHINERY'
INSTITUTE_PATTERN = r'\b(?:INSTITUTE|INNOVATION CENTER)\b'
# Verified operating company of the National & Local Co-built Humanoid Robotics Innovation Center (Shanghai).
INSTITUTE_FIRMS = {'RENXING ROBOT SHANGHAI'}


def norm(value):
    if pd.isna(value):
        return ''
    return ' '.join(re.sub(r'[^\w]+', ' ', unicodedata.normalize('NFKC', str(value)).upper()).split())


def stem(value):
    name = norm(value)
    while re.search(SUFFIX, name):
        name = re.sub(SUFFIX, '', name)
    return name


ALIASES = {stem(alias): firm for firm, aliases in GROUPS.items() for alias in [firm, *aliases]}


def read_archive(path, manifest):
    with zipfile.ZipFile(path) as z:
        raw = z.read(manifest)
        meta = json.loads(raw)
        tables = {}
        for name, info in meta['tables'].items():
            if hashlib.sha256(z.read(name)).hexdigest() != info['sha256']:
                raise ValueError(f'Checksum mismatch: {name}')
            frame = pd.read_csv(z.open(name), low_memory=False)
            if len(frame) != info['rows']:
                raise ValueError(f'Row count mismatch: {name}')
            tables[name[:-4]] = frame
    return meta, tables, hashlib.sha256(raw).hexdigest()


def check(ok, message):
    if not ok:
        raise ValueError(message)


def map_applicants(applicants):
    """PSN/HAN exact normalized names; legal suffix + country, never fuzzy matching."""
    x = applicants.copy()
    x['psn'] = x.psn_name.map(norm)
    x['han'] = x.han_name.map(norm)
    x['han_stem'] = x.han.map(stem)
    x['name'] = x.psn.where(x.psn.ne(''), x.han)
    x['stem'] = x.name.map(stem)
    x['country'] = x.person_ctry_code.fillna('').str.strip()
    sector = x.psn_sector.fillna('UNKNOWN')
    company = sector.str.contains('COMPANY')
    unknown = sector.eq('UNKNOWN')
    explicit = x.stem.map(ALIASES)
    legal = x.name.str.contains(SUFFIX, regex=True)
    # UNKNOWN companies: curated alias, exact known PSN/HAN stem, or legal form.
    known = set(x.loc[company, 'stem']) - {''}
    han = x.loc[company & x.han_stem.ne(''), ['han_stem', 'stem']].drop_duplicates()
    unique_han = han.groupby('han_stem').stem.agg(lambda v: v.iloc[0] if v.nunique() == 1 else None).dropna()
    recovered = x.han_stem.map(unique_han)
    x['included'] = (company | (unknown & (explicit.notna() | x.stem.isin(known) | recovered.notna() | legal))) & x.name.ne('')
    x['identity_evidence'] = np.select([company, explicit.notna(), recovered.notna() | x.stem.isin(known), legal], ['PATSTAT_COMPANY', 'CURATED_ALIAS', 'EXACT_PSN_HAN', 'LEGAL_FORM_ONLY'], default='NOT_COMPANY')
    x['group_stem'] = x.stem.where(~(unknown & ~x.stem.isin(known) & recovered.notna() & explicit.isna()), recovered)
    # Keep homonyms in different observed countries separate; a blank country is
    # resolved only if exactly one nonblank country occurs for that name.
    countries = x.loc[x.included & x.country.ne('')].groupby('group_stem').country.agg(lambda v: sorted(set(v)))
    x['country_key'] = x.country
    single = countries[countries.map(len).eq(1)].map(lambda v: v[0])
    blank = x.country.eq('')
    x.loc[blank, 'country_key'] = x.loc[blank, 'group_stem'].map(single).fillna('')
    multi = set(countries[countries.map(len).gt(1)].index)
    x['group_key'] = x.group_stem.where(~x.group_stem.isin(multi), x.group_stem + ' [' + x.country_key + ']')
    # Prefer the established COMPANY spelling to preserve legacy lineage keys.
    spellings = x.loc[company & x.included].groupby(['group_key', 'name']).size().rename('n').reset_index().sort_values(['group_key', 'n', 'name'], ascending=[True, False, True])
    preferred = spellings.drop_duplicates('group_key').set_index('group_key').name
    x['firm'] = x.group_key.map(preferred).fillna(x.group_key)
    x.loc[x.group_stem.isin(multi), 'firm'] = x.loc[x.group_stem.isin(multi), 'group_key']
    x['firm'] = explicit.fillna(x.firm)
    transferred = x.stem.eq('FOURIER POWER BEIJING TECHNOLOGY') & x[K].isin(FOURIER_TRANSFER_FAMILIES)
    x.loc[transferred, 'firm'] = 'FOURIER INTELLIGENCE'
    x.loc[transferred, 'identity_evidence'] = 'DOCUMENTED_FAMILY_TRANSFER'
    x['roster_excluded'] = x.stem.eq(QUARANTINE) | x.group_stem.eq(QUARANTINE)
    x.loc[x.roster_excluded, 'included'] = False
    return x


def percentile_scores(t):
    """Equal-weight percentile score; missing metrics midpoint and identification bounds."""
    t = t.copy()
    ranks = t[METRICS].rank(method='average', pct=True) * 100
    for k in METRICS:
        t[k + '_percentile'] = ranks[k]
    t['metrics_observed'] = ranks.notna().sum(axis=1)
    t['present_lower'] = ranks.fillna(0).mean(axis=1)
    t['present_upper'] = ranks.fillna(100).mean(axis=1)
    t['present_score'] = ((t.present_lower + t.present_upper) / 2).where(t.metrics_observed.ge(3))
    t['evidence_level'] = np.select([t.metrics_observed.eq(4), t.metrics_observed.eq(3)], ['FOUR_INDICATORS', 'PROVISIONAL'], default='INSUFFICIENT_EVIDENCE')
    t['present_rank'] = t.present_score.rank(method='min', ascending=False).astype('Int64')
    t['lineage_id'] = ['lineage-' + hashlib.sha256(n.encode()).hexdigest()[:20] for n in t.index]
    t['release_status'] = 'PROVISIONAL_MODEL_POSITIVE_CORPUS'
    t['current_title_verified'] = False
    # Deterministic, hash-free sort: rank ascending, then volume descending, then firm name.
    t['_firm'] = t.index
    return t.sort_values(['present_rank', 'volume', '_firm'], ascending=[True, False, True], na_position='last').drop(columns='_firm')


def compute_volume(links, f):
    """Unique firm families and share of all sector families."""
    return links.groupby('firm')[K].nunique() / len(f)


def compute_influence(f, owners, citations, ipc, cutoff, expected_pairs):
    date = lambda x: pd.to_datetime(x, format='%Y-%m-%d', errors='coerce')
    # Influence: one full year of exposure, same IPC subclass and priority cohort.
    q = f[f.pub.le(cutoff - pd.DateOffset(years=1))].copy()
    c = citations.copy()
    c['date'] = date(c.citing_date)
    check(c.date.notna().all(), 'Missing citation dates')
    pairs = set(map(tuple, c[['citing_family', 'cited_family']].drop_duplicates().to_numpy()))
    check(pairs == expected_pairs, 'Citation pair mismatch')
    c = c.join(q[['pub']], on='cited_family', how='inner')
    c = c[c.date.ge(c.pub) & c.date.le(c.pub + pd.DateOffset(years=1))]
    q['citations'] = q.index.to_series().map(c.groupby('cited_family').citing_family.nunique()).fillna(0)
    cls = ipc.copy()
    cls['class'] = cls.ipc_class_symbol.str.replace(' ', '', regex=False).str[:4]
    cls = cls.loc[cls['class'].str.fullmatch(r'[A-H][0-9]{2}[A-Z]', na=False), [K, 'class']].drop_duplicates()
    cc = cls.merge(q[['year', 'citations']], left_on=K, right_index=True)
    cc['w'] = 1 / cc.groupby(K)['class'].transform('size')
    cc['wx'] = cc.w * cc.citations
    gg = cc.groupby(['year', 'class'])
    mu = gg.wx.sum() / gg.w.sum()
    cc = cc.join(mu.rename('mu'), on=['year', 'class']).join(gg[K].nunique().rename('n'), on=['year', 'class'])
    cc['mu'] = cc.mu.where(cc.n.ge(10), cc.year.map(q.groupby('year').citations.mean()))
    cc['ratio'] = cc.citations.div(cc.mu.where(cc.mu.gt(0))).where(cc.mu.ne(0), 0)
    q['influence'] = cc.groupby(K).ratio.mean()
    gi = owners.merge(q[['influence']], left_on=K, right_index=True).groupby('firm').influence
    return gi.count(), gi.mean().where(gi.count().ge(5) & gi.count().div(gi.size()).ge(.8))


def compute_success(f, owners, nat, cutoff):
    # Success: only applications with five years of filing exposure; no recent pending filings as failures.
    g = nat[nat.filing.le(cutoff - pd.DateOffset(years=5)) & nat[K].isin(f.index)].copy()
    g['outcome'] = np.where(g.grant_date.notna(), g.grant_date.le(cutoff).astype(float), np.where(g.granted.eq('N'), 0., np.nan))
    gs = owners.merge(g[[K, 'outcome']], on=K).groupby('firm')
    known = gs.outcome.count()
    sn = owners.merge(g.loc[g.outcome.notna(), [K]].drop_duplicates(), on=K).groupby('firm')[K].nunique()
    return sn, gs.outcome.mean().where(sn.ge(5) & known.div(gs.size()).ge(.8))


def compute_globalization(f, owners, nat, cutoff):
    # Globalization: same three-year window from first publication for every family.
    geo = f[f.pub.le(cutoff - pd.DateOffset(years=3))].copy()
    ng = nat.join(geo[['pub']], on=K, how='inner')
    ng = ng[ng.filing.le(ng.pub + pd.DateOffset(years=3)) & ng.published.le(ng.pub + pd.DateOffset(years=3))]
    geo['globalization'] = ng.groupby(K).office.nunique()
    gl = owners.merge(geo[['globalization']], left_on=K, right_index=True).groupby('firm').globalization
    return gl.count(), gl.mean().where(gl.count().ge(5) & gl.count().div(gl.size()).ge(.8))


def run(original, supplement, review, output):
    m, o, h = read_archive(original, 'extraction_manifest.json')
    sm, s, _ = read_archive(supplement, 'supplement_manifest.json')
    rm, r, _ = read_archive(review, 'review_manifest.json')
    check(m['environment'] == sm['environment'] == rm['environment'] == 'PROD', 'Not PROD')
    check(m['source_sha256'] == sm['source_sha256'] == rm['source_sha256'] == SOURCE_HASH, 'Source mismatch')
    check(h == sm['original_manifest_sha256'] == rm['original_manifest_sha256'], 'Manifest link mismatch')
    check(rm['source_exact_id_match'] and set(o['sector_families'][K]) == set(r['source_ids'][K]), 'Source IDs mismatch')
    cutoff = pd.Timestamp(f"{m['last_complete_year']}-12-31")
    date = lambda x: pd.to_datetime(x, format='%Y-%m-%d', errors='coerce')
    a = r['all_members'].query("ipr_type == 'PI'").copy()
    check(a.appln_id.is_unique and set(a.appln_id) == set(o['applications'].appln_id), 'PI application mismatch')
    check(set(a[K]) == set(s['family_types'].query("ipr_type == 'PI'")[K]), 'PI family mismatch')
    a['filing'], a['priority'] = date(a.appln_filing_date), date(a.earliest_filing_date)
    p = r['publication_dates_grants'].merge(a[['appln_id', K]], on=['appln_id', K], validate='many_to_one')
    p['date'] = date(p.publn_date)
    prior = r['priority_dates'].merge(a[['appln_id', K]], on='appln_id')
    prior['priority'] = date(prior.priority_date)
    f = pd.DataFrame({'priority': pd.concat([a.groupby(K).priority.min(), prior.groupby(K).priority.min()], axis=1).min(axis=1), 'pub': p.groupby(K).date.min()})
    check(f.pub.ge(f.priority).all(), 'Invalid family chronology')
    f['year'] = f.priority.dt.year
    f = f[f.year.between(2010, cutoff.year) & f.pub.le(cutoff)].copy()
    a['published'] = a.appln_id.map(p.groupby('appln_id').date.min())
    a['grant_date'] = a.appln_id.map(p[p.publn_first_grant.eq('Y')].groupby('appln_id').date.min())
    a['office'], a['kind'] = a.appln_auth.str.strip(), a.appln_kind.str.strip()
    nat = a[a.kind.eq('A') & a.office.ne('WO') & a.filing.le(cutoff) & a.published.le(cutoff)].copy()
    x = map_applicants(o['applicants'].merge(a[['appln_id', K]], on='appln_id', validate='many_to_one'))
    owners = x.loc[x.included & x.appln_id.isin(a.loc[a.published.le(cutoff), 'appln_id']), [K, 'firm']].drop_duplicates()
    links = owners.merge(f, left_on=K, right_index=True)
    t = links.groupby('firm')[K].nunique().rename('n_families').to_frame()
    t['volume'] = compute_volume(links, f)
    for start, end in [(2010, 2020), (2021, 2022), (2023, 2025)]:
        t[f'families_{start}_{end}'] = links[links.year.between(start, end)].groupby('firm')[K].nunique().reindex(t.index, fill_value=0)
    citations = pd.concat([r['citation_publication_path'], r['citation_application_path']], ignore_index=True)
    expected_pairs = set(map(tuple, r['family_citation_pairs'].to_numpy()))
    check(expected_pairs == set(map(tuple, o['forward_citations'].to_numpy())), 'Citation pair mismatch')
    for metric, (counts, values) in [
        ('influence', compute_influence(f, owners, citations, s['ipc'], cutoff, expected_pairs)),
        ('success', compute_success(f, owners, nat, cutoff)),
        ('globalization', compute_globalization(f, owners, nat, cutoff)),
    ]:
        t[metric + '_n'] = counts.reindex(t.index, fill_value=0)
        t[metric] = values
    t['identity_status'] = x[x.included].groupby('firm').identity_evidence.agg(lambda v: 'LEGAL_FORM_ONLY' if set(v) == {'LEGAL_FORM_ONLY'} else 'OBSERVED_OR_CURATED')
    t['entity_type'] = np.where(
        t.index.str.contains(INSTITUTE_PATTERN, regex=True) | t.index.isin(INSTITUTE_FIRMS),
        'INSTITUTE_OR_CENTER', 'CORPORATE',
    )
    # Predeclared watchlist brands with at least one observed family remain visible.
    watch = ['UNITREE ROBOTICS', 'FIGURE AI', 'RAINBOW ROBOTICS', 'AGILITY ROBOTICS', 'APPTRONIK', 'FOURIER INTELLIGENCE', 'ZHUJI POWER (LIMX DYNAMICS)']
    t = percentile_scores(t[t.n_families.ge(5) | t.index.isin(watch)])
    t['sparse_portfolio'] = t.n_families.lt(5)
    # Inclusive top-20 shortlist tie rule: never break cut-off ties with a hash.
    recent = t.nlargest(20, 'families_2023_2025', keep='all').index
    total = t.nlargest(20, 'n_families', keep='all').index
    # Include mature historical candidates and the emerging watchlist, not just volume leaders.
    t['shortlist'] = t.index.isin(total.union(recent)) | t.index.isin(watch) | t.families_2010_2020.ge(5)
    t['current_screen_status'] = np.where(t.index == 'ALDEBARAN', 'HISTORICAL_ONLY', 'CANDIDATE_NOT_TITLE_VERIFIED')
    out = Path(output)
    out.mkdir(parents=True, exist_ok=False)
    t.to_csv(out / 'present_scores.csv')
    t[t.shortlist].to_csv(out / 'shortlist_scores.csv')
    # Publish only corporate mapping rows; excluded noncorporate names remain private.
    cols = ['psn_name', 'han_name', 'psn_sector', 'country', 'firm', 'identity_evidence', 'included', 'roster_excluded']
    mapping = x.loc[x.included | x.roster_excluded, cols].drop_duplicates().sort_values(['firm', 'psn_name', 'han_name', 'country'])
    mapping.to_csv(out / 'applicant_mapping.csv', index=False)
    mapping[mapping.firm.isin(t.index) | mapping.roster_excluded].to_csv(out / 'scored_applicant_mapping.csv', index=False)
    # Compact derived score table and candidate roster for shared delivery.
    release_cols = ['n_families', 'families_2010_2020', 'families_2021_2022', 'families_2023_2025', *METRICS, 'influence_n', 'success_n', 'globalization_n', 'metrics_observed', 'present_score', 'present_lower', 'present_upper', 'present_rank', 'evidence_level', 'identity_status', 'entity_type', 'sparse_portfolio', 'shortlist', 'current_screen_status']
    t[['lineage_id', *release_cols]].to_csv(out / 'release_scores.csv', float_format='%.8f')
    handoff = t[t.shortlist & t.current_screen_status.ne('HISTORICAL_ONLY')][['lineage_id', 'n_families', 'present_score', 'present_lower', 'present_upper', 'present_rank', 'evidence_level', 'metrics_observed', 'identity_status', 'entity_type']].copy()
    handoff['future_score'] = np.nan
    handoff['quadrant_ready'] = False
    handoff.to_csv(out / 'quadrant_candidates.csv', float_format='%.8f')
    x[cols].drop_duplicates().to_csv(out / 'PRIVATE_all_applicant_mapping.csv', index=False)
    owners.to_csv(out / 'PRIVATE_family_firm_links.csv', index=False)
    stats = {
        'cutoff': str(cutoff.date()),
        'source_families': len(o['sector_families']),
        'pi_families': a[K].nunique(),
        'observed_families': len(f),
        'firms_scored': len(t),
        'rankable_firms': int(t.present_rank.notna().sum()),
        'four_indicator_firms': int(t.metrics_observed.eq(4).sum()),
        'provisional_firms': int(t.metrics_observed.eq(3).sum()),
        'insufficient_evidence_firms': int(t.metrics_observed.lt(3).sum()),
        'shortlist_firms': int(t.shortlist.sum()),
        'handoff_candidates': len(handoff),
        'low_evidence': int(t.metrics_observed.lt(4).sum()),
        'legal_form_only_firms': int(t.identity_status.eq('LEGAL_FORM_ONLY').sum()),
        'institute_or_center_firms': int(t.entity_type.eq('INSTITUTE_OR_CENTER').sum()),
        'naming_policy_frozen': True,
        'scope': 'model-positive PI families, not reviewed CORE/extended',
        'source_sha256': SOURCE_HASH,
        'input_hashes': {Path(v).name: hashlib.sha256(Path(v).read_bytes()).hexdigest() for v in [original, supplement, review]},
    }
    (out / 'manifest.json').write_text(json.dumps(stats, indent=2))
    print(json.dumps(stats, indent=2))
    return t


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ['original', 'supplement', 'review', 'output']:
        parser.add_argument(arg)
    args = parser.parse_args()
    run(args.original, args.supplement, args.review, args.output)
