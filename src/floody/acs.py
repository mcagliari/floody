''' American Community Survey (ACS) 5-year estimates by ZCTA from the Census Data API, and the census covariates.

Source (checked 2026-12-04, workspace `docs/references.md` [20]): `https://api.census.gov/data/<year>/acs/acs5`, where <year> is the
last survey year of the release (2020 = 2016–2020). ZCTAs are offered for 2011 … 2024. Every data request needs a key (free,
registered by e-mail), read here from the environment variable `CENSUS_API_KEY` and never written to files. Up to 2019 the ZCTAs
are listed under states: `in=state:*` returns them all in one request, each ZCTA once (a ZCTA crossing a state line appears under
one state only). Releases up to 2020 use the 2010 ZCTAs, from 2021 the 2020 ZCTAs. Missing values are negative codes (median
income not computable = -666666666); all variables used here are counts or medians, so every negative value means missing.
'''
import os

import numpy as np
import pandas as pd
import requests

API = 'https://api.census.gov/data'

# API variables behind Hahn's census covariates (`floody/bin/data/census.ipynb`, Social Explorer codes in his export):
# income B19013_001 (SE_A14006_001), population B01003_001 (SE_A00001_001), renter population B25008_003 (SE_A10062B_001),
# population 25+ B15003_001 and bachelor's or more B15003_022..025 (SE_A12002_001, _005), white alone B02001_002 (SE_A03001_002).
# B15003 starts with the 2012 release; 2011 (2007–2011) has only B15002 (sex by educational attainment, population 25+):
# bachelor's, master's, professional, doctorate = _015–_018 (male), _032–_035 (female) (labels: workspace `docs/references.md` [21];
# equivalence to B15003 checked on release 2012, workspace notebook 34 §10d).
VARIABLES = ['B19013_001E', 'B01003_001E', 'B25008_001E', 'B25008_003E', 'B15003_001E',
             'B15003_022E', 'B15003_023E', 'B15003_024E', 'B15003_025E', 'B02001_001E', 'B02001_002E']
BACHELOR_OR_MORE = ['B15003_022E', 'B15003_023E', 'B15003_024E', 'B15003_025E']
B15002_BACHELOR_OR_MORE = ['B15002_015E', 'B15002_016E', 'B15002_017E', 'B15002_018E',
                           'B15002_032E', 'B15002_033E', 'B15002_034E', 'B15002_035E']
B15002_VARIABLES = ['B15002_001E'] + B15002_BACHELOR_OR_MORE
EDUCATION = {'B15003': ('B15003_001E', BACHELOR_OR_MORE), 'B15002': ('B15002_001E', B15002_BACHELOR_OR_MORE)}
COVARIATES = ['income', 'population', 'renter_fraction', 'educated_fraction', 'white_fraction']


def education_table(year):
    ''' education table of a release: B15003 from release 2012 on, B15002 before (release 2011) '''
    return 'B15003' if year >= 2012 else 'B15002'


def release_variables(year):
    ''' variables requested for a release: `VARIABLES`, with the B15003 ones replaced by `B15002_VARIABLES` before 2012 '''
    if education_table(year) == 'B15003':
        return list(VARIABLES)
    return [v for v in VARIABLES if not v.startswith('B15003')] + B15002_VARIABLES


def release_url(year, variables=VARIABLES, api=API):
    ''' data request for all ZCTAs of one 5-year release (without the key) '''
    url = '%s/%d/acs/acs5?get=%s&for=zip%%20code%%20tabulation%%20area:*' % (api, year, ','.join(variables))
    if year < 2020:
        url += '&in=state:*'
    return url


def fetch(year, variables=VARIABLES, key=None, timeout=600):
    ''' one release from the API -> DataFrame of the strings as returned (columns = variables + geography columns) '''
    key = key or os.environ.get('CENSUS_API_KEY')
    if not key:
        raise RuntimeError('no Census API key: set CENSUS_API_KEY')
    r = requests.get(release_url(year, variables), params={'key': key}, timeout=timeout)
    if r.status_code != 200 or not r.text.startswith('['):
        raise RuntimeError('ACS %d: HTTP %d, %r' % (year, r.status_code, r.text[:200].replace(key, '<key>')))
    rows = r.json()
    return pd.DataFrame(rows[1:], columns=rows[0])


def release(year, out_dir, variables=VARIABLES, key=None):
    ''' one release, saved as `acs5_<year>.csv` in `out_dir` (strings as returned); an existing file is read, not re-requested
    -> (DataFrame of strings, path, fetched: bool)
    '''
    path = os.path.join(out_dir, 'acs5_%d.csv' % year)
    if os.path.exists(path):
        return pd.read_csv(path, dtype=str, keep_default_na=False), path, False
    t = fetch(year, variables, key)
    os.makedirs(out_dir, exist_ok=True)
    t.to_csv(path, index=False)
    return t, path, True


def numeric(raw, variables=VARIABLES):
    ''' strings as returned -> floats indexed by ZCTA (5 digits, name `zcta`); negative codes and empty values -> NaN '''
    out = raw[variables].apply(pd.to_numeric, errors='coerce').astype(float)
    out = out.where(out >= 0)
    out.index = pd.Index(raw['zip code tabulation area'].astype(str).str.zfill(5), name='zcta')
    if not out.index.is_unique:
        raise ValueError('ZCTAs repeated in the release')
    return out


def education_counts(acs, table='B15003'):
    ''' population 25+ and those with a bachelor's degree or more, from education table `table` ('B15003' or 'B15002')
    -> DataFrame indexed by ZCTA with `total`, `bachelor_or_more` (NaN if any of its parts is missing)
    '''
    total, parts = EDUCATION[table]
    return pd.DataFrame({'total': acs[total],
                         'bachelor_or_more': acs[parts].sum(axis=1, min_count=len(parts))}, index=acs.index)


def covariates(acs, dropna=True, education='B15003'):
    ''' Hahn's census covariates from the API variables (`numeric` output) -> DataFrame indexed by ZCTA with `COVARIATES`.
    Fractions are NaN where their denominator is 0 (Hahn's masks); `dropna` drops ZCTAs with any NaN, as Hahn's file does.
    `education`: table of educated_fraction (B15003 = Hahn's; 'B15002' for release 2011, which has no B15003).
    '''
    pop = acs['B01003_001E']
    edu = education_counts(acs, education)
    out = pd.DataFrame({
        'income': acs['B19013_001E'],
        'population': pop,
        'renter_fraction': acs['B25008_003E'] / pop.where(pop > 0),
        'educated_fraction': edu['bachelor_or_more'] / edu['total'].where(edu['total'] > 0),
        'white_fraction': acs['B02001_002E'] / pop.where(pop > 0),
    }, index=acs.index)
    return out.dropna() if dropna else out


def zcta_match(relfile):
    ''' Census 2010–2020 ZCTA relationship file (`tab20_zcta510_zcta520_natl.txt`, land areas only) -> rule A, DataFrame indexed by
    2020 ZCTA (`zcta`): `zcta10` = the 2010 ZCTA holding the largest share of its land (ties: lower code), `share20` = that share,
    `share10` = share of that 2010 ZCTA's land lying in this 2020 ZCTA, `same_code`, `group`: G1 same code and both shares >= 0.99;
    G2 same code and both >= 0.9; G3 other cases with share20 > 0.5; G4 share20 <= 0.5; `none` = no 2010 ZCTA overlaps.
    '''
    cols = ['GEOID_ZCTA5_10', 'GEOID_ZCTA5_20', 'AREALAND_ZCTA5_10', 'AREALAND_ZCTA5_20', 'AREALAND_PART']
    r = pd.read_csv(relfile, sep='|', dtype=str, usecols=cols, encoding='utf-8-sig').dropna(subset=['GEOID_ZCTA5_20'])
    for c in cols[2:]:
        r[c] = pd.to_numeric(r[c])
    zctas20 = pd.Index(sorted(r['GEOID_ZCTA5_20'].unique()), name='zcta')
    p = r.dropna(subset=['GEOID_ZCTA5_10']).copy()
    p['share20'] = p['AREALAND_PART'] / p['AREALAND_ZCTA5_20'].where(p['AREALAND_ZCTA5_20'] > 0)
    p['share10'] = p['AREALAND_PART'] / p['AREALAND_ZCTA5_10'].where(p['AREALAND_ZCTA5_10'] > 0)
    p = p.sort_values(['GEOID_ZCTA5_20', 'share20', 'GEOID_ZCTA5_10'], ascending=[True, False, True])
    best = p.groupby('GEOID_ZCTA5_20').first()
    out = pd.DataFrame({'zcta10': best['GEOID_ZCTA5_10'], 'share20': best['share20'], 'share10': best['share10']}).reindex(zctas20)
    out['same_code'] = out.index == out['zcta10']
    both = np.minimum(out['share20'], out['share10'])
    out['group'] = np.select(
        [out['zcta10'].isna(), out['same_code'] & (both >= 0.99), out['same_code'] & (both >= 0.9), out['share20'] > 0.5],
        ['none', 'G1', 'G2', 'G3'], default='G4')
    return out


def to_2020(values10, match):
    ''' values on 2010 ZCTAs (index = ZCTA) -> the same columns on the 2020 ZCTAs of `match` (rule A: each takes the row of its
    `zcta10`); NaN where that 2010 ZCTA is not in `values10` or there is none '''
    out = values10.reindex(match['zcta10'].to_numpy())
    out.index = match.index
    return out


def agreement(ours, ref, exact=('income', 'population'), rtol=1e-6):
    ''' per covariate on the ZCTAs in both: share of ZCTAs that agree (equal for `exact`, else |relative difference| <= rtol;
    relative to the reference, absolute where the reference is 0) -> (table per covariate, boolean frame per ZCTA)
    '''
    common = ours.index.intersection(ref.index)
    a = ours.loc[common, COVARIATES]
    b = ref.loc[common, COVARIATES]
    ok = pd.DataFrame(index=common)
    for c in COVARIATES:
        if c in exact:
            ok[c] = a[c].to_numpy() == b[c].to_numpy()
        else:
            scale = np.where(b[c].to_numpy() != 0, np.abs(b[c].to_numpy()), 1.0)
            ok[c] = np.abs(a[c].to_numpy() - b[c].to_numpy()) <= rtol * scale
    table = pd.DataFrame({'zctas': len(common), 'agree': ok.sum(), 'share': ok.mean()})
    return table, ok
