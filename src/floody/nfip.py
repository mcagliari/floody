''' NFIP claims: Hahn's selection (workspace `noah/`), on the raw OpenFEMA claims of either version.

Reproduces `noah/bin/make_catalog.py::fema_catalog` (raw claims -> `fema.trimed.csv`) and the zipcode filters of
`noah/nb/0` (moved here 2026-11-24 from workspace notebooks 10 / 11 / 08; counts reproduced). Field names of the
Aug-2020 snapshot (OpenFEMA v1) and of v3 are both accepted (`V3_TO_V1`). Each step is returned as its own flag
so a notebook can show what every cut removes; the selection may change after the step-by-step review (floody
Plan, Next steps 7).

Steps, in Hahn's order:
1. `has_state`  : `state` present;
2. `paid_ok`    : building + contents paid > 0 (each `abs()`: negative = uncashed, re-issued check; missing -> 0;
                  increased-cost-of-compliance payments excluded);
3. `covered`    : building + contents coverage > 0 (missing -> 0);
   (1-3 = `fema_catalog`; CRS class missing -> 11 there, i.e. counted as "not in CRS" -- kept as `crs_missing`)
4. `zip_ok`     : notebook 0 — zipcode present and not one of the "weird" values (77571 in NJ, 0, 99999).
`kept` = all four.
'''
import numpy as np
import pandas as pd

V3_TO_V1 = {'reportedZipCode': 'reportedZipcode', 'crsClassCode': 'communityRatingSystemDiscount',
            'primaryResidenceIndicator': 'primaryResidence', 'ratedFloodZone': 'floodZone'}
COLUMNS = ['reportedZipcode', 'state', 'yearOfLoss', 'dateOfLoss', 'communityRatingSystemDiscount', 'policyCount',
           'amountPaidOnBuildingClaim', 'amountPaidOnContentsClaim', 'totalBuildingInsuranceCoverage',
           'totalContentsInsuranceCoverage']                    # v1 names; for v3 files read the V3_TO_V1 keys
STEPS = ['has_state', 'paid_ok', 'covered', 'zip_ok']


def _num(s):
    return pd.to_numeric(s.replace('', np.nan) if s.dtype == object else s, errors='coerce')


def zip_number(zipcode):
    ''' zipcode as a number (leading zeros lost as in Hahn; missing -> NaN); ZIP+4 (v3: 278 claims such as
    '70605-0304', 2004-2025) -> first five digits, which Hahn's selection would drop. '''
    z = zipcode.astype(object).where(zipcode.notna(), np.nan)
    return _num(z.map(lambda v: v[:5] if isinstance(v, str) and len(v) == 10 and v[5] == '-' else v))


def weird_zip(zip_num, state):
    ''' notebook 0's "weird" zipcodes: 77571 reported in NJ, 0, 99999 '''
    return ((zip_num == 77571) & (state == 'NJ')) | (zip_num == 0) | (zip_num == 99999)


def zip_filter(zip_num, state):
    ''' notebook 0's zipcode filter: zipcode present and not weird '''
    return zip_num.notna() & ~weird_zip(zip_num, state)


def hahn_selection(df):
    ''' raw claims (snapshot or v3 field names) -> DataFrame on the same index with
    zip (int, leading zeros lost as in Hahn), state, year, month, crs (missing -> 11), crs_missing, policyCount,
    paid, coverage, negative_payment (a payment stored with a minus sign: `paid` uses its absolute value, as Hahn;
    107 of the 2004-2025 v3 claims), the step flags (`STEPS`) and `kept`. '''
    df = df.rename(columns=V3_TO_V1)
    out = pd.DataFrame(index=df.index)
    out['zip'] = zip_number(df['reportedZipcode'])
    out['state'] = df['state'].replace('', np.nan)
    out['year'] = _num(df['yearOfLoss'])
    out['month'] = pd.to_datetime(df['dateOfLoss'].astype(str).str[:10], errors='coerce').dt.month
    crs = _num(df['communityRatingSystemDiscount'])
    out['crs_missing'] = crs.isna()
    out['crs'] = crs.fillna(11)
    out['policyCount'] = _num(df['policyCount'])
    b, c = _num(df['amountPaidOnBuildingClaim']), _num(df['amountPaidOnContentsClaim'])
    out['negative_payment'] = (b < 0) | (c < 0)
    out['paid'] = b.abs().fillna(0) + c.abs().fillna(0)
    out['coverage'] = _num(df['totalBuildingInsuranceCoverage']).fillna(0) + _num(df['totalContentsInsuranceCoverage']).fillna(0)
    out['has_state'] = out['state'].notna()
    out['paid_ok'] = out['paid'] > 0
    out['covered'] = out['coverage'] > 0
    out['zip_ok'] = zip_filter(out['zip'], out['state'])
    out['kept'] = out['has_state'] & out['paid_ok'] & out['covered'] & out['zip_ok']
    return out


def net_paid(df):
    ''' v3 only: net building + contents payment (each coverage's paid minus its payment recovery; missing -> 0), in dollars
    rounded to cents. `build.claims` keeps net > 0 (user with Hahn, 2026-12-07). Float Series on df.index. '''
    return sum(_num(df[c]).fillna(0) for c in ['netBuildingPaymentAmount', 'netContentsPaymentAmount']).round(2)


def fully_recovered(df):
    ''' v3 only: something was paid but the net amount (payment minus recoveries, building + contents) is zero, i.e. a
    recovery equal to the payment. Net = paid minus the coverage's own payment recovery (salvage and subrogation not
    subtracted; workspace notebook 32 §7). The TRRP Plan defines that recovery as "for reasons other than salvage or subrogation"
    (OpenFEMA's field list says salvage; workspace docs/references.md #17). For the 2005 Katrina payments of $2,500 (reason 20
    'no demonstrable damage'), a recovered advance is our inference (claims manual 2019: an advance above the covered loss is repaid);
    11,411 of the 2004-2025 claims kept by `hahn_selection`. Boolean Series on df.index. '''
    paid = sum(_num(df[c]).abs().fillna(0) for c in ['amountPaidOnBuildingClaim', 'amountPaidOnContentsClaim'])
    net = net_paid(df)
    negative = (_num(df['amountPaidOnBuildingClaim']) < 0) | (_num(df['amountPaidOnContentsClaim']) < 0)
    return (paid > 0) & (net.abs() < 0.01) & ~negative


def selection_table(sel):
    ''' claims left after each step, in Hahn's order '''
    m = pd.Series(True, index=sel.index)
    rows = [('raw claims', len(sel))]
    for f, label in [('has_state', 'state present'), ('paid_ok', 'paid > 0'), ('covered', 'coverage > 0'),
                     ('zip_ok', 'zipcode present, not weird (notebook 0)')]:
        m &= sel[f]
        rows.append((label, int(m.sum())))
    return pd.DataFrame(rows, columns=['after step', 'claims'])
