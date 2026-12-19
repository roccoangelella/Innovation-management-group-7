"""Step 3: Present Value Scoring and Report Generation.

Reads the single PATSTAT family-level CSV exported by step3_extract.sql and
produces:
  1. present_scores.csv            -- machine-readable table of all 71 lineages
  2. Step3_Present_Value_Report.pdf -- 4-page visual and methodological report

Usage:
    python step3_present_value.py step3_patstat_families.csv \
        --cutoff 2025-12-31 --start-year 2010 --output outputs/step3

Entity-resolution policy:
- Unit of analysis: operating-entity / brand lineage, not conglomerate roll-ups.
- Merged: normalized legal-form variants (stemmed PSN/HAN matching), documented
  same-entity legal renames or official bilingual equivalents (e.g., Sony Group
  -> Sony Corporation; Humanoid Robot (Shanghai) -> Renxing Robot Shanghai,
  DOCDB family 94568590), dedicated single-brand robotics arms in GROUPS, and
  verified family-specific transfers (FOURIER_TRANSFER_FAMILIES).
- Kept separate: distinct subsidiaries without blanket title transfer (Google /
  X Development / Schaft; Hyundai Motor / Hyundai Rotem / Boston Dynamics;
  Sony Corporation / Sony Interactive Entertainment; SoftBank Group /
  Aldebaran) and distinct regional "Renxing" entities.
- Incorporated research institutes and public-private innovation centers remain
  in the sector distribution and are tagged entity_type = INSTITUTE_OR_CENTER.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import FancyBboxPatch, Patch
import numpy as np
import pandas as pd

K = 'docdb_family_id'
REQUIRED_COLUMNS = {
    K,
    'has_pi',
    'earliest_priority_date',
    'first_publn_date',
    'ipc_subclasses',
    'tls228_citing_count',
    'applicants_json',
    'nat_a_apps_json',
    'citations_json',
}
METRICS = ['influence', 'volume', 'success', 'globalization']
LEGAL_SUFFIX_RE = (
    r' (?:CO LTD|CO LIMITED|CORP LTD|CO|LTD|LIMITED|INC|CORP|CORPORATION|'
    r'COMPANY|LLC|GMBH|SPA|SA|SL|BV|NV|AG|PLC)$'
)

# Explicit operating-entity / brand-lineage aliases.
GROUPS = {
    'ALDEBARAN': [
        'ALDEBARAN ROBOTICS',
        'ALDEBARAN ROBOTIKS',
        'SOFTBANK ROBOTICS EUROPE',
        '软银机器人欧洲公司',
    ],
    'UBTECH ROBOTICS': [
        'SHENZHEN UBTECH TECHNOLOOGY',
        'SHENZHEN UBTECH TECHNOLOGY',
        'SHENZHEN UBTECH',
        'UBTECH EDUCATION SHENZHEN',
        'SHENZHEN YOUSHIJIE ROBOT',
        'SHENZHEN YOUSHIJIE ROBOTICS',
    ],
    'BOSTON DYNAMICS': [],
    'HONDA MOTOR COMPANY': [],
    'HYUNDAI MOTOR COMPANY': [],
    'KAWASAKI HEAVY INDUSTRIES': [
        'KAWASAKI HEAVY IND',
        'KAWASAKI HEAVY INDUSTRY JOINT STOCK AGENCY',
    ],
    'UNITREE ROBOTICS': [
        'HANGZHOU UNITREE TECHNOLOGY',
        'HANGZHOU YUSHU TECHNOLOGY',
        'UNITREE TECHNOLOGY',
    ],
    'FOURIER INTELLIGENCE': [
        'SHANGHAI FOURIER INTELLIGENT TECHNOLOGY',
        'SHANGHAI FOURIER INTELLIGENCE',
    ],
    'ZHUJI POWER (LIMX DYNAMICS)': [
        'SHENZHEN ZHUJI POWER TECHNOLOGY',
        'BEIJING ZHUJI POWER TECHNOLOGY',
    ],
    'XIAOMI': ['BEIJING XIAOMI ROBOT TECHNOLOGY'],
    'FIGURE AI': ['FIGURE AL'],
    'SHANGHAI KEPLER ROBOT': ['SHANGHAI KEPLER EXPLORATION ROBOT'],
    'RAINBOW ROBOTICS': [],
    'AGILITY ROBOTICS': [],
    'APPTRONIK': [],
    'CHENGDU VONXAN AUTOMATION SCIENCE TECHNOLOGY COMPANY': [
        'CHENGDU VONXAN AUTOMATION TECHNOLOGY',
        'CHENGDU VONXAN AUTOMATION SCIENCE TECHNOLOGY',
    ],
    # Legal rename (April 2021): Sony Corporation -> Sony Group Corporation (SIE kept separate).
    'SONY CORPORATION': ['SONY GROUP'],
    # Bilingual CN/PCT filings of the same entity in DOCDB family 94568590.
    'RENXING ROBOT SHANGHAI': ['HUMANOID ROBOT SHANGHAI'],
}

# Family-specific transfers documented in CN116605329A and CN116619361B.
FOURIER_TRANSFER_FAMILIES = {87674064, 87620627}
# Excluded independent-filer entry: 9 of 11 families overlap UBTECH Robotics.
EXCLUDED_DUPLICATE_FILERS = {'UNION BROTHER MACHINERY'}
# Excluded from active candidate handoff after liquidation.
HISTORICAL_ONLY_FIRMS = {'ALDEBARAN'}
# Predeclared emerging-sector watchlist kept visible even below 5 families.
WATCHLIST_FIRMS = (
    'UNITREE ROBOTICS',
    'FIGURE AI',
    'RAINBOW ROBOTICS',
    'AGILITY ROBOTICS',
    'APPTRONIK',
    'FOURIER INTELLIGENCE',
    'ZHUJI POWER (LIMX DYNAMICS)',
)
INSTITUTE_PATTERN = r'\b(?:INSTITUTE|INNOVATION CENTER)\b'
INSTITUTE_FIRMS = {'RENXING ROBOT SHANGHAI'}

# Visual palette for the PDF report.
NAVY = '#0F2942'
SLATE = '#3B5B7C'
TEAL = '#1B7F79'
AMBER = '#D9822B'
MUTED_RED = '#B83B3B'
GRAY = '#64748B'
LIGHT_GRAY = '#E2E8F0'
PANEL_BG = '#F8FAFC'
WHITE = '#FFFFFF'


def norm(value: object) -> str:
    if value is None or pd.isna(value):
        return ''
    text = unicodedata.normalize('NFKC', str(value)).upper()
    return ' '.join(re.sub(r'[^\w]+', ' ', text).split())


def stem(value: object) -> str:
    name = norm(value)
    while re.search(LEGAL_SUFFIX_RE, name):
        name = re.sub(LEGAL_SUFFIX_RE, '', name)
    return name


ALIASES = {
    stem(alias): firm
    for firm, alias_list in GROUPS.items()
    for alias in [firm, *alias_list]
}


def check(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def parse_json_array(raw: object, family_id: int, column: str) -> list[dict]:
    if raw is None or pd.isna(raw) or str(raw).strip() == '':
        return []
    parsed = json.loads(str(raw))
    check(isinstance(parsed, list), f'Expected JSON array in {column} for family {family_id}')
    return parsed


def load_families_csv(path: str | Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Parse the single PATSTAT family CSV into normalized working tables."""
    raw = pd.read_csv(path, dtype=str, keep_default_na=False)
    missing = REQUIRED_COLUMNS - set(raw.columns)
    check(not missing, f'Missing required CSV columns: {sorted(missing)}')

    raw[K] = pd.to_numeric(raw[K], errors='raise').astype(int)
    check(len(raw) > 0, 'Input CSV is empty')
    check(raw[K].gt(0).all(), 'All docdb_family_id values must be positive integers')
    check(raw[K].is_unique, 'Duplicate docdb_family_id rows found in input CSV')

    raw['has_pi'] = pd.to_numeric(raw['has_pi'], errors='raise').astype(int)
    check(raw['has_pi'].isin([0, 1]).all(), 'has_pi must contain only 0 or 1')
    raw['tls228_citing_count'] = pd.to_numeric(raw['tls228_citing_count'], errors='raise').astype(int)
    check(raw['tls228_citing_count'].ge(0).all(), 'tls228_citing_count must be non-negative')

    fam_rows = []
    applicant_rows = []
    nat_rows = []
    citation_rows = []
    ipc_rows = []

    for rec in raw.itertuples(index=False):
        fid = int(getattr(rec, K))
        has_pi = int(rec.has_pi)
        t228_cnt = int(rec.tls228_citing_count)

        cits = parse_json_array(rec.citations_json, fid, 'citations_json')
        check(
            len(cits) <= t228_cnt,
            f'Citation count mismatch for family {fid}: {len(cits)} > {t228_cnt}',
        )
        seen_citing = set()
        for c in cits:
            cf = int(c['f'])
            cd = c.get('d')
            check(cf > 0 and cf != fid, f'Invalid citing family {cf} for cited family {fid}')
            check(cf not in seen_citing, f'Duplicate citing family {cf} for cited family {fid}')
            check(bool(cd), f'Missing citing date for pair ({cf}, {fid})')
            seen_citing.add(cf)
            citation_rows.append((cf, fid, cd))

        if has_pi == 1:
            fam_rows.append((fid, rec.earliest_priority_date or None, rec.first_publn_date or None))

        ipc_raw = rec.ipc_subclasses.strip()
        if ipc_raw:
            for code in dict.fromkeys(x.strip().upper() for x in ipc_raw.split(';') if x.strip()):
                if re.fullmatch(r'[A-H][0-9]{2}[A-Z]', code):
                    ipc_rows.append((fid, code))

        apps = parse_json_array(rec.applicants_json, fid, 'applicants_json')
        for a in apps:
            applicant_rows.append((
                fid,
                int(a['a']),
                a.get('p') or None,
                a.get('psn') or '',
                a.get('han') or '',
                a.get('s') or '',
                a.get('c') or '',
            ))

        nat = parse_json_array(rec.nat_a_apps_json, fid, 'nat_a_apps_json')
        for n in nat:
            nat_rows.append((
                fid,
                int(n['a']),
                str(n.get('o') or '').strip(),
                n.get('f') or None,
                n.get('p') or None,
                n.get('g') or None,
                str(n.get('y') or '').strip().upper(),
            ))

    meta = pd.DataFrame({'source_families': [len(raw)], 'pi_families': [len(fam_rows)]})
    families = pd.DataFrame(fam_rows, columns=[K, 'priority', 'pub'])
    families['priority'] = pd.to_datetime(families['priority'], format='%Y-%m-%d', errors='coerce')
    families['pub'] = pd.to_datetime(families['pub'], format='%Y-%m-%d', errors='coerce')
    valid_both = families['priority'].notna() & families['pub'].notna()
    check(
        families.loc[valid_both, 'pub'].ge(families.loc[valid_both, 'priority']).all(),
        'Invalid family chronology: first_publn_date precedes earliest_priority_date',
    )
    families = families.set_index(K)

    applicants = pd.DataFrame(
        applicant_rows,
        columns=[K, 'appln_id', 'appln_published', 'psn_name', 'han_name', 'psn_sector', 'person_ctry_code'],
    )
    applicants['appln_published'] = pd.to_datetime(applicants['appln_published'], format='%Y-%m-%d', errors='coerce')

    nat_apps = pd.DataFrame(
        nat_rows,
        columns=[K, 'appln_id', 'office', 'filing', 'published', 'grant_date', 'granted'],
    )
    for col in ('filing', 'published', 'grant_date'):
        nat_apps[col] = pd.to_datetime(nat_apps[col], format='%Y-%m-%d', errors='coerce')

    citations = pd.DataFrame(citation_rows, columns=['citing_family', 'cited_family', 'citing_date'])
    citations['citing_date'] = pd.to_datetime(citations['citing_date'], format='%Y-%m-%d', errors='coerce')
    check(citations['citing_date'].notna().all(), 'Unparseable citation date found')

    ipc = pd.DataFrame(ipc_rows, columns=[K, 'class']).drop_duplicates()

    # Keep meta attached via attribute-free return tuple.
    families.attrs['source_families'] = int(meta['source_families'].iloc[0])
    families.attrs['pi_families'] = int(meta['pi_families'].iloc[0])
    return families, applicants, nat_apps, citations, ipc


def map_applicants(applicants: pd.DataFrame) -> pd.DataFrame:
    """Resolve corporate operating entities using normalized PSN/HAN names and legal forms."""
    x = applicants.copy()
    x['psn'] = x['psn_name'].map(norm)
    x['han'] = x['han_name'].map(norm)
    x['han_stem'] = x['han'].map(stem)
    x['name'] = x['psn'].where(x['psn'].ne(''), x['han'])
    x['stem'] = x['name'].map(stem)
    x['country'] = x['person_ctry_code'].fillna('').astype(str).str.strip()

    sector = x['psn_sector'].replace('', np.nan).fillna('UNKNOWN').astype(str)
    company = sector.str.contains('COMPANY', na=False)
    unknown = sector.eq('UNKNOWN')
    explicit = x['stem'].map(ALIASES)
    legal = x['name'].str.contains(LEGAL_SUFFIX_RE, regex=True)

    known = set(x.loc[company, 'stem']) - {''}
    han_pairs = x.loc[company & x['han_stem'].ne(''), ['han_stem', 'stem']].drop_duplicates()
    unique_han = (
        han_pairs.groupby('han_stem')['stem']
        .agg(lambda values: values.iloc[0] if values.nunique() == 1 else None)
        .dropna()
    )
    recovered = x['han_stem'].map(unique_han)

    x['included'] = (
        company | (unknown & (explicit.notna() | x['stem'].isin(known) | recovered.notna() | legal))
    ) & x['name'].ne('')
    x['identity_evidence'] = np.select(
        [company, explicit.notna(), recovered.notna() | x['stem'].isin(known), legal],
        ['PATSTAT_COMPANY', 'CURATED_ALIAS', 'EXACT_PSN_HAN', 'LEGAL_FORM_ONLY'],
        default='NOT_COMPANY',
    )
    x['group_stem'] = x['stem'].where(
        ~(unknown & ~x['stem'].isin(known) & recovered.notna() & explicit.isna()),
        recovered,
    )

    countries = (
        x.loc[x['included'] & x['country'].ne('')]
        .groupby('group_stem')['country']
        .agg(lambda values: sorted(set(values)))
    )
    x['country_key'] = x['country']
    single_country = countries[countries.map(len).eq(1)].map(lambda values: values[0])
    blank = x['country'].eq('')
    x.loc[blank, 'country_key'] = x.loc[blank, 'group_stem'].map(single_country).fillna('')
    multi_country = set(countries[countries.map(len).gt(1)].index)
    x['group_key'] = x['group_stem'].where(
        ~x['group_stem'].isin(multi_country),
        x['group_stem'] + ' [' + x['country_key'] + ']',
    )

    spellings = (
        x.loc[company & x['included']]
        .groupby(['group_key', 'name'])
        .size()
        .rename('n')
        .reset_index()
        .sort_values(['group_key', 'n', 'name'], ascending=[True, False, True])
    )
    preferred = spellings.drop_duplicates('group_key').set_index('group_key')['name']
    x['firm'] = x['group_key'].map(preferred).fillna(x['group_key'])
    x.loc[x['group_stem'].isin(multi_country), 'firm'] = x.loc[x['group_stem'].isin(multi_country), 'group_key']
    x['firm'] = explicit.fillna(x['firm'])

    transferred = x['stem'].eq('FOURIER POWER BEIJING TECHNOLOGY') & x[K].isin(FOURIER_TRANSFER_FAMILIES)
    x.loc[transferred, 'firm'] = 'FOURIER INTELLIGENCE'
    x.loc[transferred, 'identity_evidence'] = 'DOCUMENTED_FAMILY_TRANSFER'

    x['roster_excluded'] = x['stem'].isin(EXCLUDED_DUPLICATE_FILERS) | x['group_stem'].isin(EXCLUDED_DUPLICATE_FILERS)
    x.loc[x['roster_excluded'], 'included'] = False
    return x


def compute_volume(links: pd.DataFrame, families: pd.DataFrame) -> pd.Series:
    return links.groupby('firm')[K].nunique() / len(families)


def compute_influence(
    families: pd.DataFrame,
    owners: pd.DataFrame,
    citations: pd.DataFrame,
    ipc: pd.DataFrame,
    cutoff: pd.Timestamp,
) -> tuple[pd.Series, pd.Series]:
    """One-year forward citations normalized by IPC subclass and priority-year cohort."""
    eligible = families[families['pub'].le(cutoff - pd.DateOffset(years=1))].copy()
    c = citations.join(eligible[['pub']], on='cited_family', how='inner')
    c = c[c['citing_date'].ge(c['pub']) & c['citing_date'].le(c['pub'] + pd.DateOffset(years=1))]
    eligible['citations'] = (
        eligible.index.to_series()
        .map(c.groupby('cited_family')['citing_family'].nunique())
        .fillna(0.0)
    )

    cls = ipc[[K, 'class']].drop_duplicates()
    cc = cls.merge(eligible[['year', 'citations']], left_on=K, right_index=True)
    cc['w'] = 1.0 / cc.groupby(K)['class'].transform('size')
    cc['wx'] = cc['w'] * cc['citations']
    grouped = cc.groupby(['year', 'class'])
    mu = grouped['wx'].sum() / grouped['w'].sum()
    cc = cc.join(mu.rename('mu'), on=['year', 'class']).join(grouped[K].nunique().rename('n'), on=['year', 'class'])
    year_mean = eligible.groupby('year')['citations'].mean()
    cc['mu'] = cc['mu'].where(cc['n'].ge(10), cc['year'].map(year_mean))
    cc['ratio'] = cc['citations'].div(cc['mu'].where(cc['mu'].gt(0))).where(cc['mu'].ne(0), 0.0)
    eligible['influence'] = cc.groupby(K)['ratio'].mean()

    firm_inf = owners.merge(eligible[['influence']], left_on=K, right_index=True).groupby('firm')['influence']
    counts = firm_inf.count()
    values = firm_inf.mean().where(counts.ge(5) & counts.div(firm_inf.size()).ge(0.8))
    return counts, values


def compute_success(
    families: pd.DataFrame,
    owners: pd.DataFrame,
    nat_apps: pd.DataFrame,
    cutoff: pd.Timestamp,
) -> tuple[pd.Series, pd.Series]:
    """Grant share on national/regional kind-A applications with >=5 years of filing exposure."""
    g = nat_apps[
        nat_apps['office'].ne('WO')
        & nat_apps['filing'].le(cutoff - pd.DateOffset(years=5))
        & nat_apps['published'].le(cutoff)
        & nat_apps[K].isin(families.index)
    ].copy()
    g['outcome'] = np.where(
        g['grant_date'].notna(),
        g['grant_date'].le(cutoff).astype(float),
        np.where(g['granted'].eq('N'), 0.0, np.nan),
    )
    firm_grant = owners.merge(g[[K, 'outcome']], on=K).groupby('firm')
    known_apps = firm_grant['outcome'].count()
    known_fams = (
        owners.merge(g.loc[g['outcome'].notna(), [K]].drop_duplicates(), on=K)
        .groupby('firm')[K]
        .nunique()
    )
    values = firm_grant['outcome'].mean().where(known_fams.ge(5) & known_apps.div(firm_grant.size()).ge(0.8))
    return known_fams, values


def compute_globalization(
    families: pd.DataFrame,
    owners: pd.DataFrame,
    nat_apps: pd.DataFrame,
    cutoff: pd.Timestamp,
) -> tuple[pd.Series, pd.Series]:
    """Mean distinct non-WO filing offices within 3 years of first family publication."""
    eligible = families[families['pub'].le(cutoff - pd.DateOffset(years=3))].copy()
    ng = nat_apps[nat_apps['office'].ne('WO') & nat_apps['filing'].le(cutoff) & nat_apps['published'].le(cutoff)].copy()
    ng = ng.join(eligible[['pub']], on=K, how='inner')
    ng = ng[ng['filing'].le(ng['pub'] + pd.DateOffset(years=3)) & ng['published'].le(ng['pub'] + pd.DateOffset(years=3))]
    eligible['globalization'] = ng.groupby(K)['office'].nunique()

    firm_geo = owners.merge(eligible[['globalization']], left_on=K, right_index=True).groupby('firm')['globalization']
    counts = firm_geo.count()
    values = firm_geo.mean().where(counts.ge(5) & counts.div(firm_geo.size()).ge(0.8))
    return counts, values


def percentile_scores(table: pd.DataFrame) -> pd.DataFrame:
    """Average-tie percentile scoring (0-100) with >=3 metric eligibility and conditional bounds."""
    t = table.copy()
    ranks = t[METRICS].rank(method='average', pct=True) * 100.0
    for col in METRICS:
        t[f'{col}_percentile'] = ranks[col]
    t['metrics_observed'] = ranks.notna().sum(axis=1)
    t['present_lower'] = ranks.fillna(0.0).mean(axis=1)
    t['present_upper'] = ranks.fillna(100.0).mean(axis=1)
    t['present_score'] = ((t['present_lower'] + t['present_upper']) / 2.0).where(t['metrics_observed'].ge(3))
    t['evidence_level'] = np.select(
        [t['metrics_observed'].eq(4), t['metrics_observed'].eq(3)],
        ['FOUR_INDICATORS', 'PROVISIONAL'],
        default='INSUFFICIENT_EVIDENCE',
    )
    t['present_rank'] = t['present_score'].rank(method='min', ascending=False).astype('Int64')
    t['lineage_id'] = [
        'lineage-' + hashlib.sha256(name.encode('utf-8')).hexdigest()[:20]
        for name in t.index
    ]
    t['_firm'] = t.index
    return (
        t.sort_values(['present_rank', 'volume', '_firm'], ascending=[True, False, True], na_position='last')
        .drop(columns='_firm')
    )


def compute_scores(
    input_csv: str | Path,
    cutoff: str = '2025-12-31',
    start_year: int = 2010,
) -> tuple[pd.DataFrame, dict]:
    cutoff_ts = pd.Timestamp(cutoff)
    families_all, applicants, nat_apps, citations, ipc = load_families_csv(input_csv)
    source_families = families_all.attrs['source_families']
    pi_families = families_all.attrs['pi_families']

    f = families_all.copy()
    f['year'] = f['priority'].dt.year
    f = f[f['year'].between(start_year, cutoff_ts.year) & f['pub'].le(cutoff_ts)].copy()
    check(len(f) > 0, 'No published PI families found in the requested period')

    mapped = map_applicants(applicants)
    owners = (
        mapped.loc[mapped['included'] & mapped['appln_published'].le(cutoff_ts), [K, 'firm']]
        .drop_duplicates()
    )
    links = owners.merge(f, left_on=K, right_index=True)

    table = links.groupby('firm')[K].nunique().rename('n_families').to_frame()
    table['volume'] = compute_volume(links, f)
    for y0, y1 in [(2010, 2020), (2021, 2022), (2023, 2025)]:
        table[f'families_{y0}_{y1}'] = (
            links[links['year'].between(y0, y1)]
            .groupby('firm')[K]
            .nunique()
            .reindex(table.index, fill_value=0)
        )

    for metric, (counts, values) in [
        ('influence', compute_influence(f, owners, citations, ipc, cutoff_ts)),
        ('success', compute_success(f, owners, nat_apps, cutoff_ts)),
        ('globalization', compute_globalization(f, owners, nat_apps, cutoff_ts)),
    ]:
        table[f'{metric}_n'] = counts.reindex(table.index, fill_value=0).astype(int)
        table[metric] = values

    table['identity_status'] = (
        mapped[mapped['included']]
        .groupby('firm')['identity_evidence']
        .agg(lambda vals: 'LEGAL_FORM_ONLY' if set(vals) == {'LEGAL_FORM_ONLY'} else 'OBSERVED_OR_CURATED')
    )
    table['entity_type'] = np.where(
        table.index.str.contains(INSTITUTE_PATTERN, regex=True) | table.index.isin(INSTITUTE_FIRMS),
        'INSTITUTE_OR_CENTER',
        'CORPORATE',
    )

    table = percentile_scores(table[table['n_families'].ge(5) | table.index.isin(WATCHLIST_FIRMS)])
    table['sparse_portfolio'] = table['n_families'].lt(5)

    # Inclusive top-20 shortlist rule preserves ties at the cutoff.
    recent_top = table.nlargest(20, 'families_2023_2025', keep='all').index
    total_top = table.nlargest(20, 'n_families', keep='all').index
    table['shortlist'] = (
        table.index.isin(total_top.union(recent_top))
        | table.index.isin(WATCHLIST_FIRMS)
        | table['families_2010_2020'].ge(5)
    )
    table['current_screen_status'] = np.where(
        table.index.isin(HISTORICAL_ONLY_FIRMS),
        'HISTORICAL_ONLY',
        'CANDIDATE',
    )
    table['quadrant_candidate'] = table['shortlist'] & table['current_screen_status'].ne('HISTORICAL_ONLY')

    # Order columns cleanly for CSV delivery.
    out_cols = [
        'lineage_id',
        'n_families',
        'families_2010_2020',
        'families_2021_2022',
        'families_2023_2025',
        'influence',
        'volume',
        'success',
        'globalization',
        'influence_n',
        'success_n',
        'globalization_n',
        'influence_percentile',
        'volume_percentile',
        'success_percentile',
        'globalization_percentile',
        'metrics_observed',
        'present_score',
        'present_lower',
        'present_upper',
        'present_rank',
        'evidence_level',
        'identity_status',
        'entity_type',
        'sparse_portfolio',
        'shortlist',
        'quadrant_candidate',
        'current_screen_status',
    ]
    table = table[out_cols]
    table.index.name = 'firm'

    stats = {
        'cutoff': str(cutoff_ts.date()),
        'start_year': int(start_year),
        'source_families': source_families,
        'pi_families': pi_families,
        'observed_families': int(len(f)),
        'firms_scored': int(len(table)),
        'rankable_firms': int(table['present_rank'].notna().sum()),
        'four_indicator_firms': int(table['metrics_observed'].eq(4).sum()),
        'provisional_firms': int(table['metrics_observed'].eq(3).sum()),
        'insufficient_evidence_firms': int(table['metrics_observed'].lt(3).sum()),
        'shortlist_firms': int(table['shortlist'].sum()),
        'quadrant_candidates': int(table['quadrant_candidate'].sum()),
        'legal_form_only_firms': int(table['identity_status'].eq('LEGAL_FORM_ONLY').sum()),
        'institute_or_center_firms': int(table['entity_type'].eq('INSTITUTE_OR_CENTER').sum()),
    }
    return table, stats


def _short_name(name: str, max_len: int = 34) -> str:
    replacements = {
        'ADVANCED TELECOMMUNICATION RESEARCH INSTITUTE INTERNATIONAL': 'ATR International',
        'INSTITUTE OF INTELLIGENT MANUFACTURING TECHNOLOGY JITRI': 'JITRI IIMT',
        'CHINA SOUTH INDUSTRIES GROUP CORPORATION INSTITUTE OF AUTOMATION': 'CSGC Inst. of Automation',
        'BEIJING GUANGNIAN WUXIAN SCIENCE TECHNOLOGY COMPANY': 'Beijing Guangnian Wuxian',
        'JIUGUANG INTELLIGENT BEIJING TECHNOLOGY': 'Jiuguang Intelligent',
        'CHENGDU VONXAN AUTOMATION SCIENCE TECHNOLOGY COMPANY': 'Chengdu Vonxan Automation',
        'SHENZHEN KUANG CHI HEZHONG TECHNOLOGY': 'Shenzhen Kuang-Chi Hezhong',
        'GUILIN KAIGE INFORMATION TECHNOLOGY COMPANY': 'Guilin Kaige Info. Tech.',
        'SHENZHEN XINGZHE ROBOT TECHNOLOGY COMPANY': 'Shenzhen Xingzhe Robot',
        'SHENZHEN GUOXIN TAIFU TECHNOLOGY COMPANY': 'Shenzhen Guoxin Taifu',
        'SHENZHEN YOUBIYE SCIENCE AND TECHNOLOGY': 'Shenzhen Youbiye Sci. & Tech.',
        'LEJU SHENZHEN ROBOT TECHNOLOGY COMPANY': 'Leju (Shenzhen) Robot',
        'SHANGHAI XPARTNER ROBOTICS COMPANY': 'Shanghai Xpartner Robotics',
        'SAMSUNG ELECTRONICS COMPANY': 'Samsung Electronics',
        'TOYOTA MOTOR CORPORATION': 'Toyota Motor',
        'HONDA MOTOR COMPANY': 'Honda Motor',
        'HYUNDAI MOTOR COMPANY': 'Hyundai Motor',
        'KAWASAKI HEAVY INDUSTRIES': 'Kawasaki Heavy Ind.',
        'DISNEY ENTERPRISES': 'Disney Enterprises',
        'BOSTON DYNAMICS': 'Boston Dynamics',
        'UBTECH ROBOTICS': 'UBTECH Robotics',
        'BANDAI COMPANY': 'Bandai',
        'LG ELECTRONICS': 'LG Electronics',
        'INBOT TECHNOLOGY': 'Inbot Technology',
        'SHANGHAI QINGYUN ROBOT': 'Shanghai Qingyun Robot',
        'FOURIER INTELLIGENCE': 'Fourier Intelligence',
        'ZHUJI POWER (LIMX DYNAMICS)': 'Zhuji Power (LimX)',
        'GUANGZHOU LIGONG INDUSTRIAL': 'Guangzhou Ligong Ind.',
        'RENXING ROBOT SHANGHAI': 'Renxing Robot Shanghai',
        'BEIJING RENXING ROBOT INNOVATION CENTER': 'Beijing Renxing Innov. Ctr.',
        'NANJING TIANCHUANG INTELLIGENT TECHNOLOGY': 'Nanjing Tianchuang',
        'SHENZHEN ZHONGQING ROBOT TECHNOLOGY': 'EngineAI / Zhongqing',
        'ZHEJIANG QIANGNAO TECHNOLOGY COMPANY': 'BrainCo / Qiangnao',
        'UNITREE ROBOTICS': 'Unitree Robotics',
        'FIGURE AI': 'Figure AI',
        'AGILITY ROBOTICS': 'Agility Robotics',
        'APPTRONIK': 'Apptronik',
        'RAINBOW ROBOTICS': 'Rainbow Robotics',
        'GOOGLE': 'Google',
        'ALDEBARAN': 'Aldebaran',
    }
    if name in replacements:
        return replacements[name]
    label = name.title()
    for token in (' Co ', ' Ltd', ' Company', ' Corporation', ' Inc'):
        label = label.replace(token, ' ').strip()
    label = ' '.join(label.split())
    return label if len(label) <= max_len else label[: max_len - 1] + '…'


def _draw_header_footer(fig: plt.Figure, page: int, total_pages: int, title: str, subtitle: str, cutoff: str) -> None:
    fig.patch.set_facecolor(WHITE)
    fig.add_artist(plt.Line2D([0.04, 0.96], [0.905, 0.905], color=NAVY, linewidth=2.0))
    fig.text(0.04, 0.955, 'INNOVATION MANAGEMENT 2026/27  ·  HUMANOID ROBOTS FOR ELECTROLUX  ·  GROUP 7',
             fontsize=7.2, fontweight='bold', color=TEAL, va='center')
    fig.text(0.96, 0.955, f'STEP 3  ·  PRESENT VALUE  ·  CUTOFF {cutoff}',
             fontsize=7.2, color=GRAY, ha='right', va='center')
    fig.text(0.04, 0.928, title, fontsize=15.5, fontweight='bold', color=NAVY, va='center')
    fig.text(0.04, 0.884, subtitle, fontsize=8.8, color=GRAY, va='center')

    fig.add_artist(plt.Line2D([0.04, 0.96], [0.048, 0.048], color=LIGHT_GRAY, linewidth=0.9))
    fig.text(0.04, 0.028, 'Source: EPO TIP / PATSTAT (DOCDB patent families)  ·  Operating-entity boundary  ·  Historical technical performance, not financial valuation.',
             fontsize=6.8, color=GRAY, va='center')
    fig.text(0.96, 0.028, f'{page} / {total_pages}', fontsize=7.5, fontweight='bold', color=NAVY, ha='right', va='center')


def _card(fig: plt.Figure, x: float, y: float, w: float, h: float, label: str, value: str, note: str, accent: str) -> None:
    box = FancyBboxPatch(
        (x, y), w, h,
        boxstyle='round,pad=0.004,rounding_size=0.008',
        facecolor=PANEL_BG, edgecolor=LIGHT_GRAY, linewidth=0.9,
        transform=fig.transFigure,
    )
    fig.add_artist(box)
    bar = FancyBboxPatch(
        (x, y + h - 0.007), w, 0.007,
        boxstyle='square,pad=0', facecolor=accent, edgecolor='none',
        transform=fig.transFigure,
    )
    fig.add_artist(bar)
    fig.text(x + 0.012, y + h - 0.024, label.upper(), fontsize=6.8, fontweight='bold', color=GRAY, va='center')
    fig.text(x + 0.012, y + h * 0.48, value, fontsize=17.5, fontweight='bold', color=NAVY, va='center')
    fig.text(x + 0.012, y + 0.017, note, fontsize=6.7, color=GRAY, va='center')


def _render_report(scores: pd.DataFrame, stats: dict, pdf_path: Path) -> None:
    plt.rcParams.update({
        'font.family': 'DejaVu Sans',
        'axes.edgecolor': LIGHT_GRAY,
        'axes.linewidth': 0.8,
        'pdf.fonttype': 42,
    })
    total_pages = 4
    cutoff = stats['cutoff']
    start_year = stats['start_year']

    with PdfPages(pdf_path) as pdf:
        # ------------------------------------------------------------------
        # Page 1: Executive Summary, Funnel & Methodology
        # ------------------------------------------------------------------
        fig = plt.figure(figsize=(11.69, 8.27))
        _draw_header_footer(
            fig, 1, total_pages,
            'Executive Summary, Data Funnel & Scoring Methodology',
            f'Contemporary patent-based present value across published PI families ({start_year}–{cutoff[:4]}, cutoff {cutoff}).',
            cutoff,
        )

        # KPI cards row
        cards = [
            ('Observed PI Families', f"{stats['observed_families']:,}",
             f"from {stats['source_families']:,} source / {stats['pi_families']:,} PI", NAVY),
            ('Applicant Lineages', f"{stats['firms_scored']}",
             f"{stats['legal_form_only_firms']} legal-form-only · {stats['institute_or_center_firms']} institutes", SLATE),
            ('Rankable Lineages', f"{stats['rankable_firms']}",
             f"{stats['four_indicator_firms']} complete (4/4) · {stats['provisional_firms']} provisional (3/4)", TEAL),
            ('Insufficient Evidence', f"{stats['insufficient_evidence_firms']}",
             'blank score/rank · bounds retained', AMBER),
            ('Step 4 Candidates', f"{stats['quadrant_candidates']}",
             f"{stats['shortlist_firms']} shortlisted (Aldebaran excluded)", MUTED_RED),
        ]
        gap = 0.015
        cw = (0.92 - gap * (len(cards) - 1)) / len(cards)
        for i, (lbl, val, note, col) in enumerate(cards):
            _card(fig, 0.04 + i * (cw + gap), 0.725, cw, 0.125, lbl, val, note, col)

        # Left column: Data Funnel chart (leave generous left room for y-tick labels)
        ax_f = fig.add_axes([0.165, 0.475, 0.305, 0.20])
        ax_f.set_facecolor(WHITE)
        fam_labels = ['Source families', 'PI-present', f'Observed ({start_year}–{cutoff[:4]})']
        fam_vals = [stats['source_families'], stats['pi_families'], stats['observed_families']]
        y_pos = np.arange(len(fam_labels))[::-1]
        bars = ax_f.barh(y_pos, fam_vals, color=[SLATE, TEAL, NAVY], height=0.58, edgecolor='none')
        ax_f.set_yticks(y_pos)
        ax_f.set_yticklabels(fam_labels, fontsize=8.5, color=NAVY, fontweight='bold')
        ax_f.set_xlim(0, max(fam_vals) * 1.28)
        ax_f.xaxis.grid(True, linestyle=':', color=LIGHT_GRAY, zorder=0)
        ax_f.set_axisbelow(True)
        for sp in ('top', 'right'):
            ax_f.spines[sp].set_visible(False)
        ax_f.tick_params(axis='x', labelsize=7.5, colors=GRAY)
        for bar, v in zip(bars, fam_vals):
            pct = 100.0 * v / stats['source_families']
            ax_f.text(v + max(fam_vals) * 0.02, bar.get_y() + bar.get_height() / 2,
                      f'{v:,}  ({pct:.1f}%)', va='center', fontsize=8.2, fontweight='bold', color=NAVY)
        ax_f.set_title('Patent-Family Corpus Funnel', fontsize=9.8, fontweight='bold', color=NAVY, loc='left', x=-0.38, pad=8)

        # Mini stacked bar for lineage evidence breakdown
        ax_e = fig.add_axes([0.050, 0.355, 0.42, 0.068])
        ax_e.set_facecolor(WHITE)
        c4, c3, clt = stats['four_indicator_firms'], stats['provisional_firms'], stats['insufficient_evidence_firms']
        ax_e.barh([0], [c4], color=TEAL, height=0.62, label=f'4/4 Complete ({c4})')
        ax_e.barh([0], [c3], left=[c4], color=SLATE, height=0.62, label=f'3/4 Provisional ({c3})')
        ax_e.barh([0], [clt], left=[c4 + c3], color=AMBER, height=0.62, label=f'<3 Insufficient ({clt})')
        ax_e.set_xlim(0, stats['firms_scored'])
        ax_e.set_yticks([])
        ax_e.set_xticks([0, 20, 40, 60, stats['firms_scored']])
        ax_e.tick_params(axis='x', labelsize=7.0, colors=GRAY)
        for sp in ('top', 'right', 'left'):
            ax_e.spines[sp].set_visible(False)
        for left_x, width, txt_col in [(0, c4, WHITE), (c4, c3, WHITE), (c4 + c3, clt, WHITE)]:
            if width >= 5:
                ax_e.text(left_x + width / 2, 0, f'{width}', ha='center', va='center',
                          fontsize=8.2, fontweight='bold', color=txt_col)
        ax_e.set_title(f"Scored Lineage Evidence Breakdown (n = {stats['firms_scored']})",
                       fontsize=9.5, fontweight='bold', color=NAVY, loc='left', pad=6)
        ax_e.legend(loc='upper left', bbox_to_anchor=(0, -0.35), ncol=3, frameon=False, fontsize=7.2)

        # Right column: Four Indicators table
        ax_t = fig.add_axes([0.50, 0.415, 0.46, 0.275])
        ax_t.axis('off')
        ax_t.set_title('Four Present-Value Indicators (Equal Weight: 25% Each)', fontsize=9.8, fontweight='bold',
                       color=NAVY, loc='left', pad=6)
        ind_rows = [
            ['Volume', f"Unique firm PI families ÷ total observed\nfamilies ({stats['observed_families']:,}); full co-applicant counting", 'All scored\nfirms'],
            ['Influence', '1-yr forward citations after 1st pub.,\nfractional IPC subclass × year cohort norm.*', '≥5 fam.,\n≥80% cov.'],
            ['Success', 'Known grants by cutoff ÷ national kind-A\nfilings ≥5 yrs old (pending excluded)', '≥5 fam.,\n≥80% cov.'],
            ['Globalization', 'Mean distinct non-WO filing offices\nwithin 3 yrs of 1st family publication', '≥5 fam.,\n≥80% cov.'],
        ]
        tbl = ax_t.table(
            cellText=ind_rows,
            colLabels=['Indicator', 'Operational Definition', 'Eligibility'],
            colWidths=[0.20, 0.60, 0.20],
            cellLoc='left',
            bbox=[0.0, 0.08, 1.0, 0.88],
        )
        tbl.auto_set_font_size(False)
        tbl.set_fontsize(7.7)
        for (r, c), cell in tbl.get_celld().items():
            cell.set_edgecolor(LIGHT_GRAY)
            cell.set_linewidth(0.7)
            if r == 0:
                cell.set_facecolor(NAVY)
                cell.get_text().set_color(WHITE)
                cell.get_text().set_fontweight('bold')
            else:
                cell.set_facecolor(PANEL_BG if r % 2 == 0 else WHITE)
                cell.get_text().set_color(NAVY if c == 0 else '#1E293B')
                if c == 0:
                    cell.get_text().set_fontweight('bold')
        ax_t.text(0.0, 0.0, '* Year-level mean fallback when an IPC subclass × priority-year cohort has fewer than 10 families.',
                  fontsize=6.5, color=GRAY, va='bottom')

        # Bottom boxes: Scoring rule + Entity Resolution Policy
        box_left = FancyBboxPatch((0.04, 0.08), 0.445, 0.215,
                                  boxstyle='round,pad=0.005,rounding_size=0.008',
                                  facecolor=PANEL_BG, edgecolor=LIGHT_GRAY, linewidth=0.9,
                                  transform=fig.transFigure)
        fig.add_artist(box_left)
        fig.text(0.055, 0.273, 'Composite Score, Eligibility & Shortlist Rule', fontsize=9.4, fontweight='bold', color=NAVY)
        scoring_text = (
            '• Each observed indicator is converted to an average-tie percentile\n'
            '  across firms with an observed value (0–100 scale).\n'
            '• Equal-weight present score and rank are reported only when\n'
            f"  at least 3 of 4 indicators are observed ({stats['rankable_firms']} lineages: {stats['four_indicator_firms']} complete,\n"
            f"  {stats['provisional_firms']} provisional using midpoint 50 for the single missing metric).\n"
            f"• Lineages with <3 indicators ({stats['insufficient_evidence_firms']}) keep blank score/rank and report\n"
            '  conditional bounds: missing metric set to 0 (lower) or 100 (upper).\n'
            '• Inclusive top-20 shortlist (keep all cutoff ties) on total and\n'
            '  2023–25 volume, plus 2010–20 ≥5 families and watchlist brands.\n'
            '• Deterministic ordering: rank asc, volume desc, firm name asc.'
        )
        fig.text(0.055, 0.249, scoring_text, fontsize=7.35, color='#1E293B', va='top', linespacing=1.42)

        box_right = FancyBboxPatch((0.50, 0.08), 0.46, 0.215,
                                   boxstyle='round,pad=0.005,rounding_size=0.008',
                                   facecolor=PANEL_BG, edgecolor=LIGHT_GRAY, linewidth=0.9,
                                   transform=fig.transFigure)
        fig.add_artist(box_right)
        fig.text(0.515, 0.273, 'Entity Resolution & Boundary Policy', fontsize=9.4, fontweight='bold', color=NAVY)
        entity_text = (
            '• Operating-entity boundary: distinct subsidiaries stay separate\n'
            '  (Google / X Development / Schaft; Hyundai Motor / Hyundai Rotem /\n'
            '  Boston Dynamics; Sony Corp. / SIE; SoftBank Group / Aldebaran).\n'
            '• Legal-form & bilingual merges: stemmed PSN/HAN matching unifies\n'
            '  Sony Group variants under SONY CORPORATION (4 families). DOCDB\n'
            '  94568590 unifies Humanoid Robot (Shanghai) & Renxing Shanghai.\n'
            '• Family-specific transfers: Fourier Power CN116605329A / CN116619361B\n'
            '  only. Union Brother excluded (9/11 families overlap UBTECH).\n'
            f"• Sector & type flags: {stats['legal_form_only_firms']} recent Chinese Co., Ltd. filings retained\n"
            f"  (LEGAL_FORM_ONLY). {stats['institute_or_center_firms']} institutes/centers tagged INSTITUTE_OR_CENTER\n"
            '  so M&A screening isolates commercial CORPORATE targets.'
        )
        fig.text(0.515, 0.249, entity_text, fontsize=7.35, color='#1E293B', va='top', linespacing=1.42)

        pdf.savefig(fig)
        plt.close(fig)

        # ------------------------------------------------------------------
        # Page 2: Complete Rankable Leaderboard (25 Lineages) + Indicator Heatmap
        # ------------------------------------------------------------------
        rankable = scores[scores['present_rank'].notna()].sort_values('present_rank').copy()
        fig = plt.figure(figsize=(11.69, 8.27))
        _draw_header_footer(
            fig, 2, total_pages,
            f'Present-Value Leaderboard — All {len(rankable)} Rankable Applicant Lineages',
            'Equal-weight composite percentile score (0–100) and breakdown across the four component percentiles. * = provisional (3/4 metrics).',
            cutoff,
        )

        ax_bar = fig.add_axes([0.275, 0.140, 0.305, 0.675])
        ax_hm = fig.add_axes([0.60, 0.140, 0.225, 0.675])
        ax_meta = fig.add_axes([0.835, 0.140, 0.125, 0.675])

        n_r = len(rankable)
        y = np.arange(n_r)[::-1]
        bar_colors = [
            MUTED_RED if row.entity_type == 'INSTITUTE_OR_CENTER'
            else (AMBER if row.metrics_observed == 3 else (TEAL if idx < 5 else SLATE))
            for idx, row in enumerate(rankable.itertuples())
        ]
        labels = []
        for row in rankable.itertuples():
            star = '*' if row.metrics_observed == 3 else ''
            inst = ' [Inst]' if row.entity_type == 'INSTITUTE_OR_CENTER' else ''
            hist = ' [Hist]' if row.current_screen_status == 'HISTORICAL_ONLY' else ''
            labels.append(f"#{int(row.present_rank):>2}  {_short_name(row.Index, 30)}{star}{inst}{hist}")

        ax_bar.barh(y, rankable['present_score'], color=bar_colors, height=0.72, edgecolor='none')
        for yi, row in zip(y, rankable.itertuples()):
            if row.metrics_observed == 3:
                ax_bar.plot([row.present_lower, row.present_upper], [yi, yi], color=NAVY, lw=1.6, zorder=4)
                ax_bar.scatter([row.present_lower, row.present_upper], [yi, yi], color=NAVY, s=12, zorder=5)
                label_x = row.present_upper + 1.8
            else:
                label_x = row.present_score + 1.2
            ax_bar.text(label_x, yi, f'{row.present_score:.2f}',
                        va='center', fontsize=6.9, fontweight='bold', color=NAVY)
        ax_bar.set_yticks(y)
        ax_bar.set_yticklabels(labels, fontsize=7.5, color=NAVY)
        ax_bar.set_xlim(0, 104)
        ax_bar.set_ylim(-0.6, n_r - 0.4)
        ax_bar.xaxis.grid(True, linestyle=':', color=LIGHT_GRAY)
        ax_bar.set_axisbelow(True)
        ax_bar.set_xlabel('Composite Present Score (0–100)', fontsize=8.0, color=NAVY, fontweight='bold')
        ax_bar.tick_params(axis='x', labelsize=7.3, colors=GRAY)
        for sp in ('top', 'right'):
            ax_bar.spines[sp].set_visible(False)
        ax_bar.set_title('Composite Score (bars = midpoint; whiskers = 3/4 bounds)',
                         fontsize=8.2, fontweight='bold', color=NAVY, loc='left', pad=14)

        # Component percentile heatmap
        hm_cols = [f'{m}_percentile' for m in METRICS]
        hm_vals = rankable[hm_cols].to_numpy(dtype=float)
        cmap = LinearSegmentedColormap.from_list('im_seq', ['#F1F5F9', '#99D5CF', '#1B7F79', '#0F2942'])
        cmap.set_bad('#FDE68A')
        ax_hm.imshow(np.ma.masked_invalid(hm_vals), aspect='auto', cmap=cmap, vmin=0, vmax=100)
        ax_hm.set_xticks(range(4))
        ax_hm.set_xticklabels(['Infl.', 'Vol.', 'Succ.', 'Glob.'], fontsize=7.8, fontweight='bold', color=NAVY)
        ax_hm.xaxis.tick_top()
        ax_hm.set_yticks([])
        for i in range(n_r):
            for j in range(4):
                val = hm_vals[i, j]
                if np.isnan(val):
                    txt, tcol = 'N/A', '#92400E'
                else:
                    txt = f'{val:.0f}'
                    tcol = WHITE if val >= 58 else NAVY
                ax_hm.text(j, i, txt, ha='center', va='center', fontsize=6.6, fontweight='bold', color=tcol)
        for sp in ax_hm.spines.values():
            sp.set_edgecolor(WHITE)
            sp.set_linewidth(0.8)
        ax_hm.set_xticks(np.arange(-0.5, 4, 1), minor=True)
        ax_hm.set_yticks(np.arange(-0.5, n_r, 1), minor=True)
        ax_hm.grid(which='minor', color=WHITE, linewidth=0.9)
        ax_hm.tick_params(which='minor', bottom=False, left=False, top=False)
        ax_hm.set_title('Component Percentiles', fontsize=8.2, fontweight='bold', color=NAVY, pad=22)

        # Metadata columns (N, 23-25 PI, m/4)
        ax_meta.set_xlim(0, 3)
        ax_meta.set_ylim(-0.6, n_r - 0.4)
        ax_meta.axis('off')
        ax_meta.text(0.45, n_r - 0.02, 'Total\nN', ha='center', va='bottom', fontsize=6.8, fontweight='bold', color=NAVY)
        ax_meta.text(1.50, n_r - 0.02, '23–25\nPI', ha='center', va='bottom', fontsize=6.8, fontweight='bold', color=NAVY)
        ax_meta.text(2.50, n_r - 0.02, 'Metr.\nObs.', ha='center', va='bottom', fontsize=6.8, fontweight='bold', color=NAVY)
        for yi, row in zip(y, rankable.itertuples()):
            bg = PANEL_BG if (n_r - 1 - int(yi)) % 2 == 0 else WHITE
            ax_meta.add_patch(plt.Rectangle((0, yi - 0.45), 3, 0.9, facecolor=bg, edgecolor='none'))
            ax_meta.text(0.45, yi, f'{int(row.n_families)}', ha='center', va='center', fontsize=7.0, color=NAVY)
            ax_meta.text(1.50, yi, f'{int(row.families_2023_2025)}', ha='center', va='center',
                         fontsize=7.0, fontweight='bold' if row.families_2023_2025 > 0 else 'normal',
                         color=TEAL if row.families_2023_2025 > 0 else GRAY)
            ax_meta.text(2.50, yi, f'{int(row.metrics_observed)}/4', ha='center', va='center', fontsize=7.0, color=GRAY)

        legend_handles = [
            Patch(facecolor=TEAL, label='Top 5 corporate (4/4)'),
            Patch(facecolor=SLATE, label='Corporate (4/4)'),
            Patch(facecolor=AMBER, label='Provisional (3/4, whiskers = bounds)'),
            Patch(facecolor=MUTED_RED, label='Institute / innovation center'),
            Patch(facecolor='#FDE68A', edgecolor=LIGHT_GRAY, label='N/A indicator'),
        ]
        fig.legend(handles=legend_handles, loc='lower center', bbox_to_anchor=(0.50, 0.056),
                   ncol=5, frameon=False, fontsize=7.1)

        pdf.savefig(fig)
        plt.close(fig)

        # ------------------------------------------------------------------
        # Page 3: Emerging Wave & Conditional Bounds (<3 Indicators)
        # ------------------------------------------------------------------
        insuff = scores[scores['metrics_observed'].lt(3)].copy()
        insuff_focus = (
            insuff[insuff['shortlist'] | insuff['families_2023_2025'].ge(6) | insuff['n_families'].ge(10)]
            .sort_values(['families_2023_2025', 'n_families', 'present_upper'], ascending=[False, False, False])
            .head(20)
        )
        top_refs = scores[scores['present_rank'].notna()].sort_values('present_rank').head(4)
        combined = pd.concat([top_refs, insuff_focus])

        fig = plt.figure(figsize=(11.69, 8.27))
        _draw_header_footer(
            fig, 3, total_pages,
            'Emerging Wave & Conditional Identification Bounds',
            'Lineages with <3 observed indicators receive no point score or rank; horizontal bars span [missing = 0, missing = 100]. Top 4 rankable firms shown for reference.',
            cutoff,
        )

        ax_b = fig.add_axes([0.295, 0.145, 0.485, 0.680])
        ax_bm = fig.add_axes([0.79, 0.145, 0.17, 0.680])
        nc = len(combined)
        yc = np.arange(nc)[::-1]

        ax_b.axhspan(nc - len(top_refs) - 0.5, nc - 0.5, color='#EFF6FF', zorder=0)
        ax_b.axhline(nc - len(top_refs) - 0.5, color=SLATE, linestyle='--', linewidth=0.9, zorder=1)
        ax_b.text(1.5, nc - 0.78, 'Rankable benchmark (4/4 complete)', fontsize=6.6, fontweight='bold', color=SLATE, va='top')

        y_labels = []
        for idx, (yi, row) in enumerate(zip(yc, combined.itertuples())):
            is_ref = idx < len(top_refs)
            inst_tag = ' [Inst]' if row.entity_type == 'INSTITUTE_OR_CENTER' else ''
            if is_ref:
                y_labels.append(f"#{int(row.present_rank)}  {_short_name(row.Index, 29)}{inst_tag}")
                ax_b.scatter([row.present_score], [yi], color=NAVY, s=48, zorder=4)
                ax_b.text(row.present_score + 1.8, yi, f'{row.present_score:.1f}', va='center',
                          fontsize=6.9, fontweight='bold', color=NAVY)
            else:
                y_labels.append(f"{_short_name(row.Index, 31)}{inst_tag}")
                mid = (row.present_lower + row.present_upper) / 2.0
                col = MUTED_RED if row.entity_type == 'INSTITUTE_OR_CENTER' else (TEAL if row.metrics_observed == 2 else AMBER)
                ax_b.plot([row.present_lower, row.present_upper], [yi, yi], color=col, lw=3.6, solid_capstyle='round', zorder=2, alpha=0.82)
                ax_b.scatter([row.present_lower, row.present_upper], [yi, yi], color=col, s=26, zorder=3)
                ax_b.scatter([mid], [yi], color=WHITE, edgecolor=col, lw=1.2, s=28, zorder=4)
                ax_b.text(min(row.present_upper + 1.4, 101.2), yi,
                          f'[{row.present_lower:.0f}–{row.present_upper:.0f}]',
                          va='center', fontsize=6.3, color=NAVY)

        ax_b.set_yticks(yc)
        ax_b.set_yticklabels(y_labels, fontsize=7.4, color=NAVY)
        ax_b.set_xlim(0, 113)
        ax_b.set_ylim(-0.6, nc - 0.3)
        ax_b.set_xticks([0, 20, 40, 60, 80, 100])
        ax_b.xaxis.grid(True, linestyle=':', color=LIGHT_GRAY)
        ax_b.set_axisbelow(True)
        ax_b.set_xlabel('Conditional Present-Score Range (0–100; NOT confidence intervals)', fontsize=8.0, color=NAVY, fontweight='bold')
        ax_b.tick_params(axis='x', labelsize=7.3, colors=GRAY)
        for sp in ('top', 'right'):
            ax_b.spines[sp].set_visible(False)
        ax_b.set_title('Identification Bounds vs. Top 4 Rankable Firms', fontsize=8.6, fontweight='bold', color=NAVY, loc='left', pad=10)

        ax_bm.set_xlim(0, 4)
        ax_bm.set_ylim(-0.6, nc - 0.3)
        ax_bm.axis('off')
        for cx, txt in [(0.45, 'Total\nN'), (1.40, '23–25\nPI'), (2.35, 'Metr.\nObs.'), (3.35, 'Identity\nTag')]:
            ax_bm.text(cx, nc - 0.02, txt, ha='center', va='bottom', fontsize=6.7, fontweight='bold', color=NAVY)
        for idx, (yi, row) in enumerate(zip(yc, combined.itertuples())):
            if idx % 2 == 0 and idx >= len(top_refs):
                ax_bm.add_patch(plt.Rectangle((0, yi - 0.44), 4, 0.88, facecolor=PANEL_BG, edgecolor='none'))
            ax_bm.text(0.45, yi, f'{int(row.n_families)}', ha='center', va='center', fontsize=6.9, color=NAVY)
            ax_bm.text(1.40, yi, f'{int(row.families_2023_2025)}', ha='center', va='center', fontsize=6.9,
                       fontweight='bold' if row.families_2023_2025 >= 10 else 'normal',
                       color=TEAL if row.families_2023_2025 >= 10 else GRAY)
            ax_bm.text(2.35, yi, f'{int(row.metrics_observed)}/4', ha='center', va='center', fontsize=6.9, color=GRAY)
            id_short = 'LEGAL' if row.identity_status == 'LEGAL_FORM_ONLY' else 'OBS.'
            ax_bm.text(3.35, yi, id_short, ha='center', va='center', fontsize=6.3,
                       color=AMBER if id_short == 'LEGAL' else SLATE, fontweight='bold')

        legend_b = [
            Line2D([0], [0], marker='o', color='none', markerfacecolor=NAVY, markersize=7, label='Rankable benchmark (4/4)'),
            Line2D([0], [0], color=TEAL, lw=3.5, label='2/4 indicators (width = 50 pts)'),
            Line2D([0], [0], color=AMBER, lw=3.5, label='1/4 indicator (width = 75 pts)'),
            Line2D([0], [0], color=MUTED_RED, lw=3.5, label='Institute / innovation center'),
            Line2D([0], [0], marker='o', color='none', markerfacecolor=WHITE, markeredgecolor=GRAY, markersize=6, label='Midpoint (missing = 50)'),
        ]
        fig.legend(handles=legend_b, loc='lower center', bbox_to_anchor=(0.50, 0.058),
                   ncol=5, frameon=False, fontsize=7.0)

        pdf.savefig(fig)
        plt.close(fig)

        # ------------------------------------------------------------------
        # Page 4: Sensitivity, Portfolio Age vs Volume & Step 4 Handoff
        # ------------------------------------------------------------------
        fig = plt.figure(figsize=(11.69, 8.27))
        _draw_header_footer(
            fig, 4, total_pages,
            'Missing-Metric Sensitivity, Portfolio Momentum & Step 4 Handoff',
            'Rank sensitivity across missing-indicator assumptions (0–100), total vs. recent filing activity, and downstream integration contract.',
            cutoff,
        )

        # Top-left: Total vs 2023-2025 scatter
        ax_s = fig.add_axes([0.065, 0.455, 0.405, 0.37])
        ax_s.set_facecolor(WHITE)
        for lvl, col, lbl, mk in [
            ('FOUR_INDICATORS', TEAL, f"4/4 Complete ({stats['four_indicator_firms']})", 'o'),
            ('PROVISIONAL', SLATE, f"3/4 Provisional ({stats['provisional_firms']})", 's'),
            ('INSUFFICIENT_EVIDENCE', AMBER, f"<3 Insufficient ({stats['insufficient_evidence_firms']})", '^'),
        ]:
            sub = scores[scores['evidence_level'].eq(lvl)]
            ax_s.scatter(sub['n_families'], sub['families_2023_2025'], s=44, c=col, alpha=0.88,
                         edgecolors=WHITE, linewidths=0.5, marker=mk, label=lbl, zorder=3)
        annotate_firms = [
            ('UBTECH ROBOTICS', (-52, -13), False),
            ('FOURIER INTELLIGENCE', (-60, 7), False),
            ('ZHUJI POWER (LIMX DYNAMICS)', (6, 4), False),
            ('RENXING ROBOT SHANGHAI', (7, -2), False),
            ('SAMSUNG ELECTRONICS COMPANY', (12, 10), True),
            ('FIGURE AI', (7, 5), False),
            ('BOSTON DYNAMICS', (22, -10), True),
        ]
        for fname, (dx, dy), use_arrow in annotate_firms:
            if fname in scores.index:
                r = scores.loc[fname]
                ax_s.annotate(
                    _short_name(fname, 22),
                    (r['n_families'], r['families_2023_2025']),
                    xytext=(dx, dy), textcoords='offset points',
                    fontsize=6.3, color=NAVY, fontweight='bold',
                    arrowprops=(dict(arrowstyle='-', color=GRAY, lw=0.6) if use_arrow else None),
                )
        ax_s.set_xlabel('Total Observed PI Families (2010–2025)', fontsize=8.0, color=NAVY, fontweight='bold')
        ax_s.set_ylabel('Recent PI Families (2023–2025)', fontsize=8.0, color=NAVY, fontweight='bold')
        ax_s.grid(True, linestyle=':', color=LIGHT_GRAY, zorder=0)
        for sp in ('top', 'right'):
            ax_s.spines[sp].set_visible(False)
        ax_s.tick_params(labelsize=7.3, colors=GRAY)
        ax_s.legend(loc='upper left', frameon=True, facecolor=WHITE, edgecolor=LIGHT_GRAY, fontsize=7.0)
        ax_s.set_title('Portfolio Volume vs. Recent Momentum (2023–2025)', fontsize=9.2, fontweight='bold', color=NAVY, loc='left', pad=8)

        # Top-right: Sensitivity table (missing = 0, 25, 50, 75, 100)
        ax_sens = fig.add_axes([0.505, 0.455, 0.455, 0.37])
        ax_sens.axis('off')
        ax_sens.set_title('Rank Sensitivity to Missing-Indicator Imputation (All 71 Lineages)',
                          fontsize=9.1, fontweight='bold', color=NAVY, loc='left', pad=8)
        pct_cols = [f'{m}_percentile' for m in METRICS]
        sens_df = pd.DataFrame(index=scores.index)
        for val in (0, 25, 50, 75, 100):
            s_val = scores[pct_cols].fillna(float(val)).mean(axis=1)
            sens_df[f's{val}'] = s_val
            sens_df[f'r{val}'] = s_val.rank(method='min', ascending=False).astype(int)
        sens_show = [
            'BOSTON DYNAMICS', 'UBTECH ROBOTICS', 'DISNEY ENTERPRISES',
            'SAMSUNG ELECTRONICS COMPANY', 'HONDA MOTOR COMPANY', 'GOOGLE',
            'FOURIER INTELLIGENCE', 'ZHUJI POWER (LIMX DYNAMICS)',
            'RENXING ROBOT SHANGHAI', 'FIGURE AI', 'UNITREE ROBOTICS',
        ]
        sens_show = [n for n in sens_show if n in sens_df.index]
        s_rows = []
        for n in sens_show:
            r = sens_df.loc[n]
            m_obs = int(scores.loc[n, 'metrics_observed'])
            s_rows.append([
                _short_name(n, 26),
                f'{m_obs}/4',
                f"{r['s0']:.1f} (#{int(r['r0'])})",
                f"{r['s25']:.1f} (#{int(r['r25'])})",
                f"{r['s50']:.1f} (#{int(r['r50'])})",
                f"{r['s75']:.1f} (#{int(r['r75'])})",
                f"{r['s100']:.1f} (#{int(r['r100'])})",
            ])
        stbl = ax_sens.table(
            cellText=s_rows,
            colLabels=['Applicant Lineage', 'Metr.', 'm = 0', 'm = 25', 'm = 50', 'm = 75', 'm = 100'],
            colWidths=[0.305, 0.070, 0.125, 0.125, 0.125, 0.125, 0.125],
            cellLoc='center',
            bbox=[0.0, 0.07, 1.0, 0.90],
        )
        stbl.auto_set_font_size(False)
        stbl.set_fontsize(6.9)
        for (ri, ci), cell in stbl.get_celld().items():
            cell.set_edgecolor(LIGHT_GRAY)
            cell.set_linewidth(0.6)
            if ri == 0:
                cell.set_facecolor(NAVY)
                cell.get_text().set_color(WHITE)
                cell.get_text().set_fontweight('bold')
            else:
                cell.set_facecolor(PANEL_BG if ri % 2 == 0 else WHITE)
                if ci == 0:
                    cell.get_text().set_ha('left')
                    cell.get_text().set_fontweight('bold')
                    cell.get_text().set_color(NAVY)
                else:
                    cell.get_text().set_color('#1E293B')
        ax_sens.text(0.0, 0.0,
                     'Illustrative sensitivity only: official present_scores.csv leaves score/rank blank when metrics_observed < 3.',
                     fontsize=6.5, color=GRAY, va='bottom')

        # Bottom-left: Step 4/5 Handoff Contract
        h_box = FancyBboxPatch((0.04, 0.085), 0.445, 0.28,
                               boxstyle='round,pad=0.005,rounding_size=0.008',
                               facecolor=PANEL_BG, edgecolor=LIGHT_GRAY, linewidth=0.9,
                               transform=fig.transFigure)
        fig.add_artist(h_box)
        fig.text(0.055, 0.34, 'Step 4 / Step 5 Integration Contract', fontsize=9.4, fontweight='bold', color=NAVY)
        handoff_text = (
            f"• Input file: present_scores.csv ({stats['firms_scored']} rows, deterministic ordering).\n"
            f"• Candidate filter: quadrant_candidate == True ({stats['quadrant_candidates']} lineages;\n"
            '  historical-only Aldebaran is excluded from active screening).\n'
            '• Join key: join strictly on lineage_id (SHA-256 derived stable key,\n'
            '  never on ad-hoc company spelling).\n'
            f"• Target-type filter: use entity_type == 'CORPORATE' for commercial\n"
            f"  M&A screening; keep 'INSTITUTE_OR_CENTER' ({stats['institute_or_center_firms']}) as ecosystem\n"
            '  or research-partnership benchmarks.\n'
            '• Missing values: do not impute missing present or future scores to\n'
            '  zero. Display insufficient-evidence entrants separately or plot\n'
            '  their conditional bounds [present_lower, present_upper].'
        )
        fig.text(0.055, 0.312, handoff_text, fontsize=7.4, color='#1E293B', va='top', linespacing=1.45)

        # Bottom-right: Limitations & Reproduction
        l_box = FancyBboxPatch((0.505, 0.085), 0.455, 0.28,
                               boxstyle='round,pad=0.005,rounding_size=0.008',
                               facecolor=PANEL_BG, edgecolor=LIGHT_GRAY, linewidth=0.9,
                               transform=fig.transFigure)
        fig.add_artist(l_box)
        fig.text(0.52, 0.34, 'Scope, Methodological Caveats & Reproduction', fontsize=9.4, fontweight='bold', color=NAVY)
        limits_text = (
            '• Scope: measures historical patent-portfolio performance across\n'
            '  model-positive PI DOCDB families — not financial valuation or\n'
            '  verified current legal ownership of individual patent rights.\n'
            '• Truncation: 2023–2025 filings lack sufficient exposure for 1-yr\n'
            '  citations, 5-yr grant outcomes, and 3-yr filing breadth; they\n'
            '  appropriately carry INSUFFICIENT_EVIDENCE status.\n'
            f"• Sector tagging lag: {stats['legal_form_only_firms']} recent Chinese Co., Ltd. entities rely on\n"
            '  LEGAL_FORM_ONLY matching (preserving Agibot, Noetix, EngineAI).\n'
            '• Reproduction:\n'
            '  1. Run step3_extract.sql in EPO TIP → step3_patstat_families.csv\n'
            '  2. python step3_present_value.py step3_patstat_families.csv\n'
            f'     --cutoff {cutoff} --start-year {start_year} --output outputs/step3\n'
            '• References: Hall, Jaffe & Trajtenberg (2001); Squicciarini et al. (2013).'
        )
        fig.text(0.52, 0.312, limits_text, fontsize=7.35, color='#1E293B', va='top', linespacing=1.42)

        pdf.savefig(fig)
        plt.close(fig)


def run(
    input_csv: str | Path,
    output_dir: str | Path,
    cutoff: str = '2025-12-31',
    start_year: int = 2010,
) -> pd.DataFrame:
    scores, stats = compute_scores(input_csv, cutoff=cutoff, start_year=start_year)
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    csv_path = out / 'present_scores.csv'
    pdf_path = out / 'Step3_Present_Value_Report.pdf'
    scores.to_csv(csv_path, float_format='%.8f')
    _render_report(scores, stats, pdf_path)
    print(json.dumps(stats, indent=2))
    print(f'Wrote {csv_path}')
    print(f'Wrote {pdf_path}')
    return scores


def main() -> None:
    parser = argparse.ArgumentParser(description='Compute Step 3 Present Value scores and PDF report.')
    parser.add_argument('input_csv', help='Path to step3_patstat_families.csv exported from step3_extract.sql')
    parser.add_argument('--cutoff', default='2025-12-31', help='Observation cutoff date (YYYY-MM-DD)')
    parser.add_argument('--start-year', type=int, default=2010, help='Earliest priority cohort year to include')
    parser.add_argument('--output', default='outputs/step3', help='Output directory for CSV and PDF report')
    args = parser.parse_args()
    run(args.input_csv, args.output, cutoff=args.cutoff, start_year=args.start_year)


if __name__ == '__main__':
    main()
