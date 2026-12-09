''' Build of the training file from the raw OpenFEMA v3 claims (our version of Hahn's `noah` pipeline).

Scheme and the differences with Hahn: workspace `docs/drafts/build_scheme.md`. Stages (one function each):

1. `claims`: raw v3 claims -> one row per kept claim, with its CRS class, its ZCTA and the flags (steps 1-5 below);
2. `rows`: claims -> ZCTA x year x month x arm (default `by='treated'`, user 2026-12-02, kept after the talk with Hahn
   2026-12-04 to reduce noise in the data; `by='cls'`: x CRS class),
   leaving out the claims that carry any of the flags in `EXCLUDE` (user, 2026-12-03: location flags are excluded, not
   cut, so rows can be rebuilt with another choice); multi-unit claims counted per insured unit (file i), as one claim
   (file ii) or left out (file iii);
3. covariates: `add_fsf` (First Street, `raw-fsf/Flood Risk Data.csv`, the only FSF file of the build, user 2026-12-04),
   `add_prism` (PRISM rain of the month of loss, `raw-prism/prism_zcta_months.parquet`), `add_acs` (ACS release of the loss
   year, `read_acs`; income in 2024 dollars, `read_cpi`), then the losses in 2024 dollars (`in_base_dollars`, `paid`, `outcome`;
   nominal columns kept); `add_covariates` chains the four with their default exclusions and returns the step table;
4. `write_compiled`: the file read by `floody.data.FEMA` (table: `compiled`; names `COMPILED_FILES`, metadata `compiled_meta`;
   run: `BUILD_NOTEBOOK`).

Steps of `claims`, in order (each returns its count in the step table):
1. window: date of loss inside `WINDOW` (2004-01-01 ... 2025-12-31; Hahn: from 2004, applied at the end);
2. Hahn's claim selection without his zipcode filter (`nfip.hahn_selection`: state present, paid > 0, coverage > 0),
   then net building + contents > 0 (`nfip.net_paid`; user with Hahn, 2026-12-07: drops the fully recovered claims, net = 0,
   and net < 0; `net_positive=False` skips it); flags kept, no cut: `negative_payment`, `fully_recovered` (net payment = 0,
   all False with the net cut);
3. CRS: class in force on the date of loss (`crs.crs_history` with the rule-8 fixes, `crs.class_at`), by the rated
   community number; drop the claims whose number is not in their state (state prefix, missing number included)
   or is neither in the Status Book nor in the CRS lists (floody Plan 8d); `crs_flag` 'gap' / 'unknown' kept;
4. location: `location.zip_case` (block group vs zipcode); drop the claims left without a ZCTA;
5. multi-unit claims (`policyCount` > 1): flagged only; `rows` chooses how to count them (files i, ii, iii);
6. rated community against the ZCTA (`location.community_reach`, FEMA community layer 2024): flags only,
   `community_mismatch` (the community's polygon shares no area with the ZCTA; T8: errors) and `community_unmapped`
   (the number is not in the layer, which is a gap of the layer, not of the claim).
'''
import os
import numpy as np
import pandas as pd

from floody import acs, crs, location, nfip

WINDOW = ('2004-01-01', '2025-12-31')
# flags whose claims `rows` leaves out by default (user, 2026-12-03): the two location mismatches
EXCLUDE = ('zip_mismatch', 'community_mismatch')
# First Street `Flood Risk Data.csv`: its names cut to 10 characters -> FSF v1.2's names with this file's years, 2022 ("currently")
# and 2052 ("in 30 years"; confirmed by Hahn 2026-12-04; v1.2 itself is 2020 / 2050). The cut rule gives every cut name in the file's
# order from v1.2's order plus `count_fs_fema_difference`; meanings confirmed by values, workspace notebook 34 §9c
FSF_NAMES = dict(zip(
    ['count_prop', 'count_fema', 'pct_fema_s', 'count_fs_r', 'pct_fs_ris', 'count_fs_1', 'pct_fs_r_1', 'count_fs_2', 'pct_fs_r_2',
     'count_fs_3', 'pct_fs_r_3', 'count_fs_4', 'pct_fs_r_4', 'count_fs_5', 'pct_fs_r_5', 'count_fs_f', 'pct_fs_fem', 'avg_risk_s',
     'avg_risk_1', 'avg_risk_f', 'avg_risk_2', 'avg_risk_3', 'avg_risk_4', 'count_floo'] + [f'count_fl_{k}' for k in range(1, 10)],
    ['count_property', 'count_fema_sfha', 'pct_fema_sfha'] + [
        f'{w}_fs_risk_{y}_{rp}' for rp in (5, 100, 500) for y in (2022, 2052) for w in ('count', 'pct')] + [
        'count_fs_fema_difference_2022', 'pct_fs_fema_difference_2022', 'avg_risk_score_all', 'avg_risk_score_2_10',
        'avg_risk_fsf_2022_100', 'avg_risk_fsf_2022_500', 'avg_risk_score_sfha', 'avg_risk_score_no_sfha'] + [
        f'count_floodfactor{k}' for k in range(1, 11)]))
# rows that `add_fsf` leaves out by default (user, 2026-12-04): ZCTA not in the FSF file; zipcode with no counted properties
# (the file then gives 0 everywhere: probably no data, read as "no risk" otherwise)
FSF_EXCLUDE = ('fsf_missing', 'fsf_no_properties')
# rows that `add_prism` leaves out by default: no PRISM value for the ZCTA-month (Hahn also drops rows without rain, `noah/nb/3`)
PRISM_EXCLUDE = ('prism_missing',)
# ACS 5-year releases of the build, named by their last survey year (2011 = 2007-11 ... 2024 = 2020-24; `raw-acs/`, workspace
# notebook 34 §10e); `add_acs` clips the release of a loss year to the first and last of those it is given
ACS_RELEASES = tuple(range(2011, 2025))
# base year of the inflation adjustment (user 2026-12-07): amounts in 2024 dollars, R-CPI-U-RS annual average (`read_cpi`)
CPI_BASE = 2024
# rows that `add_acs` leaves out by default: any census covariate missing (Hahn's `dropna`, user 2026-12-07)
ACS_EXCLUDE = ('acs_missing',)
# census covariates (`acs.COVARIATES`) -> their names in the compiled file read by `floody.data.FEMA`
ACS_NAMES = {'income': 'median_household_income', 'population': 'population', 'renter_fraction': 'renter_fraction',
             'educated_fraction': 'educated_fraction', 'white_fraction': 'white_fraction'}
# compiled file (`write_compiled`): row columns -> names read by `floody.data.FEMA` (Hahn's `floody.fema.compiled.hdf5`); the other
# row columns keep their names. Not written: Hahn's `CRS_SCORE` (his coding, 11 = not in CRS; ours is `cls_mean`, 10 = no discount)
# and `flood_risk_avg_score` (not read)
COMPILED_NAMES = {'year': 'YEAROFLOSS', 'month': 'MONTHOFLOSS', 'lon': 'longitude', 'lat': 'latitude', 'treated': 'CRS_TREAT',
                  'outcome': 'paid_claim_per_policy', 'outcome_nominal': 'paid_claim_per_policy_nominal'}
# exclusion flags of `add_covariates`: all False in its output, so not written
COMPILED_DROP = FSF_EXCLUDE + PRISM_EXCLUDE + ACS_EXCLUDE + ('acs_income_missing',)
# flags carried into the rows as the share of the row's claims that have them; not `fully_recovered` (user, 2026-12-09): all False
# after the net > 0 cut of `claims`, so an all-zero column; it stays on the claims (marks net = 0 with `net_positive=False`)
SHARES = ('gap', 'negative_payment', 'community_unmapped', 'multi_unit')
# the compiled files (user, 2026-12-09): `rows(units=...)` -> file name in `FLOODY_DATA/build/` and its label in the file's metadata
COMPILED_FILES = {'each': ('floody.fema.v3.i.hdf5', '(i) all claims, paid per insured unit (summed policyCount)'),
                  'claim': ('floody.fema.v3.ii.hdf5', '(ii) all claims, paid per claim (a multi-unit claim counts as one)'),
                  'drop': ('floody.fema.v3.iii.hdf5', '(iii) multi-unit claims left out')}
# the notebook that builds the compiled files, named in their metadata (user, 2026-12-09)
BUILD_NOTEBOOK = 'floody/bin/data/build_fema_v3.ipynb'
# input files of the build (paths of the `read_*` functions, relative to FLOODY_DATA); each listed in the `SHA256SUMS` of its top
# folder, checked by `check_inputs` (user, 2026-12-09)
INPUTS = (('raw-fema/NfipClaimsV3.parquet', 'raw-fema/NfipCommunityStatusBook.csv',
           'raw-fema/NfipCommunityLayerNoOverlapsWhole_2024v1.parquet', 'raw-crs/crs_lists_all.csv',
           'raw-census/tab20_zcta520_tabblock20_natl.txt', 'raw-census/tab20_blkgrp20_blkgrp10_natl.txt',
           'raw-census/tab20_zcta510_zcta520_natl.txt')
          + tuple(f'tl_2022_us_zcta520/tl_2022_us_zcta520.{e}' for e in ('shp', 'shx', 'dbf', 'prj', 'cpg'))
          + ('raw-fsf/Flood Risk Data.csv', 'raw-prism/prism_zcta_months.parquet')
          + tuple(f'raw-acs/acs5_{y}.csv' for y in ACS_RELEASES) + ('raw-bls/r-cpi-u-rs-allitems.xlsx',))
# v3 columns read by `claims` (Hahn's selection columns under their v3 names, plus ours)
V3_COLUMNS = [{v: k for k, v in nfip.V3_TO_V1.items()}.get(c, c) for c in nfip.COLUMNS] + [
    'id', 'nfipRatedCommunityNumber', 'censusGeoid', 'netBuildingPaymentAmount', 'netContentsPaymentAmount',
    'latitude', 'longitude']


def check_inputs(path=None, files=INPUTS):
    ''' sha256 of each input file (relative to FLOODY_DATA, or to the directory `path`) against the line for it in the `SHA256SUMS` of
    its top folder -> DataFrame indexed by file: `recorded` (None if no line), `sha256`, `same`. Raises if a file is missing.
    '''
    from floody.data import data_dir
    from floody.prism import sha256_file
    d = path or data_dir()
    out = {}
    for f in files:
        top, rest = f.split('/', 1)
        sums = {}
        with open(os.path.join(d, top, 'SHA256SUMS')) as fh:
            for line in fh:
                if line.strip():
                    sha, name = line.rstrip('\n').split('  ', 1)
                    sums[name] = sha
        sha = sha256_file(os.path.join(d, f))
        out[f] = {'recorded': sums.get(rest), 'sha256': sha, 'same': sums.get(rest) == sha}
    return pd.DataFrame(out).T.rename_axis('file')


def read_v3(path=None):
    ''' v3 claims (the columns `claims` needs) from `raw-fema/NfipClaimsV3.parquet` in FLOODY_DATA '''
    from floody.data import data_dir
    path = path or os.path.join(data_dir(), 'raw-fema', 'NfipClaimsV3.parquet')
    return pd.read_parquet(path, columns=V3_COLUMNS)


def read_inputs(path=None):
    ''' every other input of `claims`, from FLOODY_DATA (or `path`) -> dict of keyword arguments '''
    from floody.data import data_dir
    d = path or data_dir()
    cen = os.path.join(d, 'raw-census')
    zctas20 = location.bg_zctas(os.path.join(cen, 'tab20_zcta520_tabblock20_natl.txt'))
    return {'lists': crs.read_lists(os.path.join(d, 'raw-crs', 'crs_lists_all.csv')),
            'status_book': crs.read_status_book(os.path.join(d, 'raw-fema', 'NfipCommunityStatusBook.csv')),
            'zctas20': zctas20,
            'zctas10': location.bg10_zctas(os.path.join(cen, 'tab20_blkgrp20_blkgrp10_natl.txt'), zctas20),
            'shapes': location.zcta_shapes(os.path.join(d, 'tl_2022_us_zcta520', 'tl_2022_us_zcta520.shp')),
            'communities': location.community_shapes(
                os.path.join(d, 'raw-fema', 'NfipCommunityLayerNoOverlapsWhole_2024v1.parquet'))}


def read_points(path=None):
    ''' ZCTA internal points (2020 ZCTAs, TIGER 2022 shapefile in FLOODY_DATA): DataFrame indexed by zip5 with zlat, zlon '''
    from floody.data import data_dir
    d = path or data_dir()
    return location.zcta_points(os.path.join(d, 'tl_2022_us_zcta520', 'tl_2022_us_zcta520.shp'))[['zlat', 'zlon']]


def read_fsf(path=None):
    ''' First Street per zipcode, `raw-fsf/Flood Risk Data.csv` in FLOODY_DATA (or the file `path`) -> DataFrame indexed by
    zip5 (5 digits; the file stores the zipcode as an int) with FSF v1.2's column names and this file's years 2022 / 2052 (`FSF_NAMES`).
    '''
    from floody.data import data_dir
    path = path or os.path.join(data_dir(), 'raw-fsf', 'Flood Risk Data.csv')
    d = pd.read_csv(path)
    out = d[list(FSF_NAMES)].rename(columns=FSF_NAMES)
    out.index = pd.Index(d['ZIP_CODE'].map(lambda z: '%05d' % z), name='zip5')
    if not out.index.is_unique:
        raise ValueError('zipcodes repeated in the FSF file')
    return out


def add_fsf(rows, fsf, exclude=FSF_EXCLUDE):
    ''' rows (from `rows`) + First Street flood risk of the row's ZCTA, joined on the exact code (`fsf` from `read_fsf`):
    - `flood_risk100`: % of properties in First Street's 100-yr flood, 2022 (`pct_fs_risk_2022_100` = Hahn's `risk100.2022`);
    - flags `fsf_missing` (ZCTA not in the file; `flood_risk100` NaN) and `fsf_no_properties` (`count_property` = 0: the file
      then gives 0 everywhere, probably no data).
    Rows with a flag in `exclude` are left out (default `FSF_EXCLUDE`, both flags, user 2026-12-04); `exclude=()` keeps every row.
    '''
    r = rows.copy()
    hit = r['zcta'].isin(fsf.index)
    props = fsf['count_property'].reindex(r['zcta']).to_numpy()
    r['flood_risk100'] = fsf['pct_fs_risk_2022_100'].reindex(r['zcta']).to_numpy()
    r['fsf_missing'] = ~hit.to_numpy()
    r['fsf_no_properties'] = props == 0
    out = np.zeros(len(r), dtype=bool)
    for flag in exclude:
        out |= r[flag].to_numpy()
    return r[~out]


def read_prism(path=None):
    ''' PRISM monthly rain per ZCTA, `raw-prism/prism_zcta_months.parquet` in FLOODY_DATA (or the file `path`; area-weighted
    means on 2020 ZCTAs, 1990-2025, workspace notebook 35 §2) -> DataFrame indexed by (zcta, year, month) with ppt_mm, frac.
    '''
    from floody.data import data_dir
    path = path or os.path.join(data_dir(), 'raw-prism', 'prism_zcta_months.parquet')
    d = pd.read_parquet(path, columns=['zcta', 'year', 'month', 'ppt_mm', 'frac'])
    d = d.astype({'zcta': str, 'year': np.int64, 'month': np.int64, 'ppt_mm': np.float64, 'frac': np.float64})
    out = d.set_index(['zcta', 'year', 'month'])
    if not out.index.is_unique:
        raise ValueError('ZCTA-months repeated in the PRISM file')
    return out


def read_cpi(path=None):
    ''' BLS R-CPI-U-RS, all items, `raw-bls/r-cpi-u-rs-allitems.xlsx` in FLOODY_DATA (or the file `path`; workspace
    `docs/references.md` [23]; index of ACS income and of the losses, user 2026-12-07) -> annual averages (the sheet's `AVG`
    column, as published) as a Series indexed by year. The layout is found by its labels (header row starting with `YEAR`, one
    `AVG` column); rows without a year or without an average (title block, notes, the base year 1977) are skipped.
    '''
    from floody.data import data_dir
    path = path or os.path.join(data_dir(), 'raw-bls', 'r-cpi-u-rs-allitems.xlsx')
    s = pd.read_excel(path, header=None)
    head = s.index[s.iloc[:, 0].astype(str).str.strip() == 'YEAR']
    if len(head) != 1:
        raise ValueError('CPI file: expected one header row starting with YEAR, found %d' % len(head))
    labels = s.loc[head[0]].astype(str).str.strip()
    if (labels == 'AVG').sum() != 1:
        raise ValueError('CPI file: expected one AVG column')
    body = s.loc[head[0] + 1:]
    year = pd.to_numeric(body.iloc[:, 0], errors='coerce')
    avg = pd.to_numeric(body[labels.index[labels == 'AVG'][0]], errors='coerce')
    keep = year.notna() & avg.notna()
    if (year[keep] % 1 != 0).any():
        raise ValueError('CPI file: non-integer year')
    out = pd.Series(avg[keep].to_numpy(np.float64), index=pd.Index(year[keep].astype(np.int64).to_numpy(), name='year'), name='cpi')
    if not out.index.is_unique:
        raise ValueError('CPI file: years repeated')
    return out


def read_acs(path=None, releases=ACS_RELEASES):
    ''' census covariates of each release on the 2020 ZCTAs, from `raw-acs/acs5_<release>.csv` and the 2010-2020 ZCTA relationship
    file `raw-census/tab20_zcta510_zcta520_natl.txt` in FLOODY_DATA (or the directory `path`) -> DataFrame indexed by
    (release, zcta) with `acs.COVARIATES` (`acs.covariates(dropna=False)`: missing values kept as NaN; income in dollars of the
    release's last year), `acs_match_share` and `acs_same_code`.
    Releases up to 2020 are on the 2010 ZCTAs: moved to the 2020 ZCTAs by rule A (`acs.zcta_match`, `acs.to_2020`, workspace
    notebook 34 §10f), `acs_match_share` = `share20` (share of the 2020 ZCTA's land in its 2010 ZCTA), `acs_same_code` = same code;
    the 2020 ZCTAs without a 2010 ZCTA get NaN. From 2021 the file's own ZCTAs, share 1 and same code True.
    Education from B15003, or B15002 where the release has no B15003 (2011; `acs.education_table`).
    '''
    from floody.data import data_dir
    d = path or data_dir()
    match = acs.zcta_match(os.path.join(d, 'raw-census', 'tab20_zcta510_zcta520_natl.txt'))
    parts = {}
    for year in releases:
        raw = pd.read_csv(os.path.join(d, 'raw-acs', 'acs5_%d.csv' % year), dtype=str, keep_default_na=False)
        cov = acs.covariates(acs.numeric(raw, acs.release_variables(year)), dropna=False,
                             education=acs.education_table(year))
        if year <= 2020:
            cov = acs.to_2020(cov, match)
            cov['acs_match_share'] = match['share20']
            cov['acs_same_code'] = match['same_code'].where(match['zcta10'].notna())
        else:
            cov['acs_match_share'] = 1.0
            cov['acs_same_code'] = True
        parts[year] = cov
    out = pd.concat(parts, names=['release', 'zcta'])
    out['acs_same_code'] = out['acs_same_code'].astype('boolean')
    return out


def in_base_dollars(rows, cpi, base=CPI_BASE):
    ''' rows (from `rows`) with the losses in `base`-year dollars (user with Hahn 2026-12-07; R-CPI-U-RS annual average, `read_cpi`):
    `paid` and `outcome` × cpi[base] / cpi[year], the row's year = year of `dateOfLoss` (all claims of a row share it);
    `paid_nominal`, `outcome_nominal` = as paid. NFIP coverage caps stay nominal (limitation, `docs/data.md`).
    Raises ValueError if the CPI lacks a row's year or `base`, or if the rows were already converted (`paid_nominal` present).
    '''
    if 'paid_nominal' in rows.columns:
        raise ValueError('rows already in base-year dollars')
    years = rows['year'].astype(np.int64).to_numpy()
    missing_cpi = sorted(set(years.tolist() + [base]) - set(cpi.index))
    if missing_cpi:
        raise ValueError('no CPI for the years %s' % missing_cpi)
    factor = cpi[base] / cpi.reindex(years).to_numpy()
    r = rows.copy()
    for c in ('paid', 'outcome'):
        r[c + '_nominal'] = r[c]
        r[c] = r[c].to_numpy() * factor
    return r


def add_acs(rows, census, cpi, exclude=ACS_EXCLUDE, base=CPI_BASE):
    ''' rows (from `rows`) + census covariates of the row's ZCTA from the ACS release of its loss year (`census` from `read_acs`,
    `cpi` from `read_cpi`):
    - `acs_release`: the 5-year release whose centre year is nearest to the loss year (user 2026-12-04): release = year + 2
      (release R covers R-4 ... R, centre R-2), clipped to the first and last release in `census` (2011 and 2024: losses
      2004-2008 -> 2007-11, 2023-2025 -> 2020-24); the releases in `census` must be consecutive years;
    - `median_household_income`: the release's median income in `base`-year dollars, × cpi[base] / cpi[release] (user
      2026-12-07; the release's income is in dollars of its last year); `acs_income_nominal` = as published;
    - `population`, `renter_fraction`, `educated_fraction`, `white_fraction` (names of `floody.data.FEMA`);
    - `acs_match_share`, `acs_same_code` (from `read_acs`; NA where the ZCTA is not in the release);
    - flags `acs_missing` (any of the five covariates missing, or the ZCTA not in the release; Hahn's `dropna`) and
      `acs_income_missing` (median income missing; part of `acs_missing`, kept to count it apart).
    Rows with a flag in `exclude` are left out (default `ACS_EXCLUDE`, user 2026-12-07); `exclude=()` keeps every row.
    '''
    releases = np.sort(census.index.get_level_values('release').unique().to_numpy())
    lo, hi = int(releases[0]), int(releases[-1])
    if releases.tolist() != list(range(lo, hi + 1)):
        raise ValueError('ACS releases not consecutive: %s' % releases.tolist())
    missing_cpi = sorted(set(releases.tolist() + [base]) - set(cpi.index))
    if missing_cpi:
        raise ValueError('no CPI for the years %s' % missing_cpi)
    r = rows.copy()
    r['acs_release'] = np.clip(r['year'].astype(np.int64).to_numpy() + 2, lo, hi)
    key = pd.MultiIndex.from_arrays([r['acs_release'].to_numpy(), r['zcta'].astype(str).to_numpy()], names=['release', 'zcta'])
    a = census.reindex(key)
    factor = cpi[base] / cpi.reindex(r['acs_release']).to_numpy()
    r['acs_income_nominal'] = a['income'].to_numpy()
    for c in acs.COVARIATES:
        r[ACS_NAMES[c]] = a[c].to_numpy() * (factor if c == 'income' else 1)
    r['acs_match_share'] = a['acs_match_share'].to_numpy()
    r['acs_same_code'] = a['acs_same_code'].astype('boolean').array
    r['acs_missing'] = a[acs.COVARIATES].isna().any(axis=1).to_numpy()
    r['acs_income_missing'] = a['income'].isna().to_numpy()
    out = np.zeros(len(r), dtype=bool)
    for flag in exclude:
        out |= r[flag].to_numpy()
    return r[~out]


def add_prism(rows, prism, exclude=PRISM_EXCLUDE):
    ''' rows (from `rows`) + PRISM rain of the row's ZCTA in the row's year and month (`prism` from `read_prism`):
    - `mean_monthly_rainfall`: the month's rain in mm, mean over the ZCTA (Hahn's name and quantity: rain of the month of loss,
      `noah/nb/3`; the name kept so `floody.data.FEMA` reads it unchanged);
    - `prism_frac`: share of the ZCTA's overlap with the grid that has a value (< 1 only on some coastal ZCTAs);
    - flag `prism_missing` (no value for that ZCTA-month: ZCTA outside the grid, or month outside the file).
    Rows with a flag in `exclude` are left out (default `PRISM_EXCLUDE`); `exclude=()` keeps every row.
    '''
    r = rows.copy()
    key = pd.MultiIndex.from_arrays([r['zcta'].astype(str).to_numpy(), r['year'].astype(np.int64).to_numpy(),
                                     r['month'].astype(np.int64).to_numpy()], names=['zcta', 'year', 'month'])
    p = prism.reindex(key)
    r['mean_monthly_rainfall'] = p['ppt_mm'].to_numpy()
    r['prism_frac'] = p['frac'].to_numpy()
    r['prism_missing'] = np.isnan(r['mean_monthly_rainfall'].to_numpy())
    out = np.zeros(len(r), dtype=bool)
    for flag in exclude:
        out |= r[flag].to_numpy()
    return r[~out]


def add_covariates(rows, fsf, prism, census, cpi):
    ''' rows (from `rows`) -> (rows, steps): the joins of build steps 7-9 with their default exclusions, then the losses in 2024
    dollars, in this order: `add_fsf` (`fsf` from `read_fsf`), `add_prism` (`prism` from `read_prism`), `add_acs` (`census` from
    `read_acs`, `cpi` from `read_cpi`), `in_base_dollars`. The order changes only which step a removed row is counted in: each
    exclusion looks at its own row.
    `steps`: rows and claims left after each join, and rows removed by it.
    Raises ValueError if a row left has a covariate of `floody.data.FEMA.COVARIATES` missing.
    '''
    from floody.data import FEMA
    steps = [('rows', len(rows), int(rows['claims'].sum()))]
    r = add_fsf(rows, fsf)
    steps.append(('FSF: ZCTA in the file, with properties', len(r), int(r['claims'].sum())))
    r = add_prism(r, prism)
    steps.append(('PRISM: rain of the month of loss', len(r), int(r['claims'].sum())))
    r = add_acs(r, census, cpi)
    steps.append(('ACS: census covariates complete', len(r), int(r['claims'].sum())))
    r = in_base_dollars(r, cpi)
    missing = r[FEMA.COVARIATES].isna().any(axis=1)
    if missing.any():
        raise ValueError(f'{int(missing.sum())} rows with a covariate missing')
    steps = pd.DataFrame(steps, columns=['after step', 'rows', 'claims'])
    steps['removed rows'] = (-steps['rows'].diff()).fillna(0).astype(int)
    return r, steps


def compiled(rows):
    ''' rows (from `add_covariates`) -> the table of the compiled file (DataFrame): `ZIPCODE` (int of the ZCTA) and the row columns
    renamed by `COMPILED_NAMES`, first the columns `floody.data.FEMA` reads (Hahn's order), then the others; the exclusion flags
    (`COMPILED_DROP`, all False) left out. Raises ValueError unless every row has what `FEMA.prepare` needs: an outcome > 0, all
    `FEMA.COVARIATES` finite and those it takes the log10 of > 0, a boolean `CRS_TREAT`, one row per ZCTA x year x month x arm.
    '''
    from floody.data import FEMA
    for flag in COMPILED_DROP:
        if rows[flag].any():
            raise ValueError(f'rows with {flag}: not the output of add_covariates')
    t = rows.drop(columns=list(COMPILED_DROP)).rename(columns=COMPILED_NAMES)
    t.insert(0, 'ZIPCODE', t['zcta'].astype(str).astype(np.int64))
    t['CRS_TREAT'] = t['CRS_TREAT'].astype(bool)
    t['acs_same_code'] = t['acs_same_code'].astype(bool)
    y = t['paid_claim_per_policy'].to_numpy(np.float64)
    if not (np.isfinite(y) & (y > 0)).all():
        raise ValueError('outcome not finite and > 0 in every row')
    x = t[FEMA.COVARIATES].to_numpy(np.float64)
    if not np.isfinite(x).all():
        raise ValueError('a covariate missing or infinite')
    if not (t[FEMA.LOG10].to_numpy(np.float64) > 0).all():
        raise ValueError(f'{FEMA.LOG10} not > 0 in every row')
    if t.duplicated(['ZIPCODE', 'YEAROFLOSS', 'MONTHOFLOSS', 'CRS_TREAT']).any():
        raise ValueError('rows repeated for a ZCTA x year x month x arm')
    first = ['ZIPCODE', 'YEAROFLOSS', 'MONTHOFLOSS', 'longitude', 'latitude', 'CRS_TREAT', 'paid_claim_per_policy'] + FEMA.COVARIATES
    return t[first + [c for c in t.columns if c not in first]].reset_index(drop=True)


def compiled_meta(units):
    ''' `units` of `rows` ('each' | 'claim' | 'drop') -> metadata of its compiled file (dict for `write_compiled`). One definition for
    every notebook that writes the files, so that the same rows give the same bytes (same sha256) wherever they are written.
    '''
    if units not in COMPILED_FILES:
        raise ValueError(f'units must be one of {list(COMPILED_FILES)}')
    return {'source': 'OpenFEMA FIMA NFIP Redacted Claims v3 (raw-fema/NfipClaimsV3.parquet)',
            'file': COMPILED_FILES[units][1],
            'rows': 'ZCTA x year x month x arm (treated = CRS class <= 9 on the date of loss)',
            'dollars': '2024 dollars, BLS R-CPI-U-RS annual average (paid, outcome, income); *_nominal as paid / published',
            'code': f'floody.build (claims, rows, add_covariates, compiled_meta, write_compiled), {BUILD_NOTEBOOK}'}


def write_compiled(rows, path, meta=None, overwrite=False):
    ''' rows (from `add_covariates`) -> compiled file at `path` (astropy Table in HDF5, dataset `__astropy_table__`, as Hahn's
    `floody.fema.compiled.hdf5`, so `Table.read` and `floody.data.FEMA` read it unchanged; with astropy's metadata, so text columns
    read back as text); `meta` (dict) is stored with the table. Refuses an existing file unless `overwrite`.
    -> (table written, sha256 of the file)
    '''
    import hashlib
    import warnings
    from astropy.table import Table
    if os.path.exists(path) and not overwrite:
        raise FileExistsError(path)
    t = compiled(rows)
    cols = {c: (t[c].to_numpy(dtype=str) if pd.api.types.is_string_dtype(t[c]) else t[c].to_numpy()) for c in t.columns}
    tab = Table(cols, meta=dict(meta or {}))
    with warnings.catch_warnings():
        # astropy warns whenever the dataset is named `__astropy_table__`, even when given explicitly as here
        warnings.filterwarnings('ignore', message='table path was not set')
        tab.write(path, path='__astropy_table__', serialize_meta=True, overwrite=overwrite)
    with open(path, 'rb') as f:
        sha = hashlib.sha256(f.read()).hexdigest()
    return t, sha


def claims(v3, lists, status_book, zctas20, zctas10, shapes, communities, window=WINDOW,
           set_class=crs.RULE8_SET_CLASS, follow=crs.RULE8_FOLLOW, net_positive=True):
    ''' raw v3 claims -> (table, steps, dropped).

    `table`: one row per kept claim (index of `v3`) with
    - id, loss (date), year, month, state, policyCount, paid (building + contents, absolute values), lat, lon;
    - flags: negative_payment, fully_recovered, multi_unit (policyCount > 1);
    - CRS: community (rated number, 6 digits), cls (class on the date of loss; NaN = unknown), crs_flag
      ('' | 'gap' | 'unknown'), treated (cls <= 9), crs_hahn (the claim's own class field, missing -> 11, as Hahn);
    - location: zip_reported (5 digits), zcta (the one to use), case, zip_assigned, zip_mismatch, bg_vintage,
      community_mismatch, community_unmapped (`communities` from `location.community_shapes`).
    `steps`: claims left after each step and claims removed by it.
    `dropped`: reason of each claim removed (index of `v3`), the first step that removes it: 'loss outside the window'
    (or no date), 'no state', 'paid = 0', 'coverage = 0', 'net <= 0', 'community not in the claim state', 'community in no list',
    'no ZCTA'. Every claim of `v3` is either in `table` or in `dropped` (2026-12-09).
    `set_class`, `follow`: the per-community fixes of `crs.crs_history` (default: rule 8).
    `net_positive`: step 2 keeps only net building + contents > 0 (default, 2026-12-07); False = Hahn's selection alone.
    The outcome stays `paid`, not net (user, 2026-12-07).
    '''
    steps = [('raw v3 claims', len(v3))]

    # 1. window on the date of loss
    loss = pd.to_datetime(v3['dateOfLoss'].astype(str).str[:10], errors='coerce')
    inside = (loss >= window[0]) & (loss <= window[1])
    dropped = [pd.Series('loss outside the window', index=v3.index[~inside])]
    v3 = v3[inside]
    steps.append((f'1. loss {window[0]} ... {window[1]}', len(v3)))

    # 2. Hahn's selection (state, paid > 0, coverage > 0), no zipcode cut; then net > 0
    sel = nfip.hahn_selection(v3)
    keep = pd.Series(True, index=v3.index)
    cuts = [('has_state', '2. state present', 'no state'), ('paid_ok', '2. paid > 0', 'paid = 0'),
            ('covered', '2. coverage > 0', 'coverage = 0')]
    if net_positive:
        sel['net_ok'] = nfip.net_paid(v3) > 0
        cuts.append(('net_ok', '2. net building + contents > 0', 'net <= 0'))
    for flag, label, reason in cuts:
        dropped.append(pd.Series(reason, index=v3.index[keep & ~sel[flag]]))
        keep &= sel[flag]
        steps.append((label, int(keep.sum())))
    v3 = v3[keep]
    sel = sel[keep]

    out = pd.DataFrame(index=v3.index)
    out['id'] = v3['id']
    out['loss'] = loss.loc[out.index]
    out['year'] = out['loss'].dt.year
    out['month'] = out['loss'].dt.month
    out['state'] = sel['state']
    out['policyCount'] = sel['policyCount']
    out['paid'] = sel['paid']
    out['lat'] = pd.to_numeric(v3['latitude'], errors='coerce').astype(float)
    out['lon'] = pd.to_numeric(v3['longitude'], errors='coerce').astype(float)
    out['negative_payment'] = sel['negative_payment']
    out['fully_recovered'] = nfip.fully_recovered(v3)
    out['multi_unit'] = out['policyCount'] > 1

    # 3. CRS class on the date of loss, by the rated community number
    out['community'] = v3['nfipRatedCommunityNumber'].astype('string').str.strip().str.zfill(6)
    history, entry = crs.crs_history(lists, status_book, set_class=set_class, follow=follow)
    dated = crs.class_at(history, entry, out['community'].fillna(''), out['loss'], crs.full_list_dates(lists))
    out['cls'] = dated['cls'].to_numpy()
    out['crs_flag'] = dated['flag'].to_numpy()
    out['treated'] = out['cls'] <= 9
    out['crs_hahn'] = sel['crs']
    fips = out['state'].map(location.STATE_FIPS)
    prefix_ok = (out['community'].str[:2] == fips).fillna(False).astype(bool)
    known = out['community'].isin(set(status_book['community']) | set(lists['community'])).fillna(False).astype(bool)
    steps.append(('3. community number in the claim state', int(prefix_ok.sum())))
    steps.append(('3. and in the Status Book or the CRS lists', int((prefix_ok & known).sum())))
    reason = np.where(~prefix_ok, 'community not in the claim state', 'community in no list')
    dropped.append(pd.Series(reason, index=out.index)[~(prefix_ok & known)])
    out = out[prefix_ok & known]
    v3 = v3.loc[out.index]
    sel = sel.loc[out.index]

    # 4. location: zipcode against the census block group
    cl = pd.DataFrame({'zip5': sel['zip'].map(lambda z: '%05d' % z if pd.notna(z) else None),
                       'bg': v3['censusGeoid'].astype('string').str.zfill(12)}, index=out.index)
    out['zip_reported'] = cl['zip5'].astype('string')
    zc = location.zip_case(cl, zctas20, zctas10, shapes)
    out = out.join(zc[['zcta', 'case', 'zip_assigned', 'zip_mismatch', 'bg_vintage']])
    dropped.append(pd.Series('no ZCTA', index=out.index[out['zcta'].isna()]))
    out = out[out['zcta'].notna()]
    steps.append(('4. a ZCTA to use (zip_case)', len(out)))

    # 6. rated community against the ZCTA: flags only
    reach = location.community_reach(out['zcta'], out['community'], shapes, communities)
    out['community_unmapped'] = ~out['community'].isin(communities.index).fillna(False).astype(bool)
    out['community_mismatch'] = (~reach).fillna(False).astype(bool)

    steps = pd.DataFrame(steps, columns=['after step', 'claims'])
    steps['removed'] = (-steps['claims'].diff()).fillna(0).astype(int)
    return out, steps, pd.concat(dropped)


def rows(claims, points, by='treated', units='each', exclude=EXCLUDE):
    ''' claim table (from `claims`) -> (rows, steps).

    One row per ZCTA x year x month x arm (`by='treated'`, default, user 2026-12-04 after the talk with Hahn: to reduce noise in the
    data) or x CRS class (`by='cls'`).
    A class row lies inside one arm (treated = class <= 9), so class rows add up to the arm rows.
    - `units`: 'each' = file (i), Hahn: outcome = summed paid / summed `policyCount` (each unit of a multi-unit claim
      counts); 'claim' = file (ii): outcome = summed paid / claims (a multi-unit claim counts as one; same rows as (i), the
      outcome differs only in rows holding a multi-unit claim; user with Hahn and Cano, 2026-12-09); 'drop' = file (iii):
      multi-unit claims left out. `policies` is the summed `policyCount` in all three.
    - `exclude`: claims with any of these flags are left out (default `EXCLUDE`, the two location mismatches).
    - `points`: ZCTA internal points (`read_points`): the row coordinates.

    `rows` columns: zcta, year, month, treated, [cls], claims, policies (summed `policyCount`), paid (summed),
    outcome (paid / policies; paid / claims for `units='claim'`), communities (rated numbers in the row, sorted, ';'-joined), cls_min, cls_max, cls_mean
    (mean over the row's claims), the share of the row's claims with each flag of `SHARES` (`gap` = `crs_flag` 'gap'),
    lat, lon. `steps`: claims left after each cut and claims removed by it.
    Raises ValueError on a claim without a class (Hahn would count it as control), a claim without a `policyCount` >= 1
    (a missing one is skipped by the sum, here and in Hahn's nb0: the outcome counts the claim's payment but not its units, and a row
    where no claim has one gets paid / 0 here, NaN in Hahn's; workspace notebook 34 §8c) or a ZCTA without a point.
    '''
    if by not in ('cls', 'treated'):
        raise ValueError("by must be 'cls' or 'treated'")
    if units not in ('each', 'claim', 'drop'):
        raise ValueError("units must be 'each', 'claim' or 'drop'")

    c = claims
    steps = [('claims', len(c))]
    out = pd.Series(False, index=c.index)
    for flag in exclude:
        out |= c[flag].astype(bool)
        steps.append((f'left out: {flag}', int((~out).sum())))
    if units == 'drop':
        out |= c['multi_unit'].astype(bool)
        steps.append(('left out: multi-unit (file iii)', int((~out).sum())))
    c = c[~out]

    if c['cls'].isna().any():
        raise ValueError(f"{int(c['cls'].isna().sum())} claims without a CRS class")
    no_units = ~(c['policyCount'] >= 1)
    if no_units.any():
        raise ValueError(f"{int(no_units.sum())} claims without a policyCount >= 1")
    c = c.assign(gap=c['crs_flag'].eq('gap'))

    keys = ['zcta', 'year', 'month', 'treated'] + (['cls'] if by == 'cls' else [])
    r = c.groupby(keys).agg(
        claims=('id', 'size'), policies=('policyCount', 'sum'), paid=('paid', 'sum'),
        communities=('community', lambda s: ';'.join(sorted(s.unique()))),
        cls_min=('cls', 'min'), cls_max=('cls', 'max'), cls_mean=('cls', 'mean'),
        **{f: (f, 'mean') for f in SHARES}).reset_index()
    r['outcome'] = r['paid'] / (r['claims'] if units == 'claim' else r['policies'])

    missing = ~r['zcta'].isin(points.index)
    if missing.any():
        raise ValueError(f"{int(missing.sum())} rows with a ZCTA without a point")
    r['lat'] = points.loc[r['zcta'], 'zlat'].to_numpy()
    r['lon'] = points.loc[r['zcta'], 'zlon'].to_numpy()

    steps = pd.DataFrame(steps, columns=['after step', 'claims'])
    steps['removed'] = (-steps['claims'].diff()).fillna(0).astype(int)
    return r, steps
