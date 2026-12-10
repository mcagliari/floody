''' tests for floody.data.FEMA.prepare on a toy table (no file, no FLOODY_DATA) '''
import numpy as np
import pytest
from astropy.table import Table

from floody.data import FEMA


def _fema(n_zip=40, n_months=12, seed=0):
    ''' FEMA on a toy table: every zipcode-month has a treated row, two in three also a control row '''
    rng = np.random.default_rng(seed)
    rows = [(z, 2010 + m // 6, 1 + m % 6, arm) for z in range(n_zip) for m in range(n_months)
            for arm in (True, False) if arm or (z + m) % 3 != 0]
    zipcode, year, month, treated = map(np.array, zip(*rows))
    n = len(rows)
    t = Table({'ZIPCODE': 10000 + zipcode, 'YEAROFLOSS': year, 'MONTHOFLOSS': month, 'CRS_TREAT': treated,
               'paid_claim_per_policy': 1000. + np.arange(n)})          # distinct outcomes: rows can be traced
    for c in FEMA.COVARIATES:
        t[c] = rng.uniform(1., 100., n)
    f = FEMA.__new__(FEMA)                         # prepare only reads `_data`
    f._data = t
    return f


def _part_of_row(parts, n):
    ''' part name per table row, checking that every row is in exactly one part and arm '''
    where = np.full(n, '', dtype=object)
    for name in parts:
        for arm in ('treated', 'control'):
            idx = parts[name][arm][2]
            assert (where[idx] == '').all(), 'row in two parts'
            where[idx] = name
    assert (where != '').all(), 'row in no part'
    return where


@pytest.mark.parametrize('split_by', ['random', 'zipcode', 'event'])
@pytest.mark.parametrize('seed', [1, 2, 3])
def test_prepare_rows_arms_and_index(split_by, seed):
    f = _fema()
    t = f._data
    parts = f.prepare(split_by=split_by, val_fraction=0.2, test_fraction=0.2, seed=seed)
    _part_of_row(parts, len(t))
    for name in parts:
        for arm in ('treated', 'control'):
            Y, X, idx = parts[name][arm]
            assert len(Y) == len(X) == len(idx) and X.shape[1] == len(FEMA.COVARIATES)
            # index points back to the rows: outcome, covariates (log10 where listed), arm
            assert np.array_equal(Y, np.log10(np.asarray(t['paid_claim_per_policy'][idx])))
            for j, c in enumerate(FEMA.COVARIATES):
                expect = np.asarray(t[c][idx])
                assert np.allclose(X[:, j], np.log10(expect) if c in FEMA.LOG10 else expect)
            assert (np.asarray(t['CRS_TREAT'][idx]) == (arm == 'treated')).all()


@pytest.mark.parametrize('split_by', ['zipcode', 'event'])
@pytest.mark.parametrize('seed', [1, 2, 3])
def test_prepare_groups_and_arm_pairs_stay_together(split_by, seed):
    f = _fema()
    t = f._data
    parts = f.prepare(split_by=split_by, val_fraction=0.2, test_fraction=0.2, seed=seed)
    where = _part_of_row(parts, len(t))
    # no group (zipcode, or year-month) in two parts
    g = f.groups(split_by)
    for label in np.unique(g):
        assert len(set(where[g == label])) == 1
    # the treated and control rows of a zipcode-month are in the same part
    key = np.char.add(np.asarray(t['ZIPCODE']).astype(str),
                      np.char.add('-', (np.asarray(t['YEAROFLOSS']) * 100 + np.asarray(t['MONTHOFLOSS'])).astype(str)))
    pairs = 0
    for k in np.unique(key):
        rows = key == k
        pairs += rows.sum() == 2
        assert len(set(where[rows])) == 1
    assert pairs > 0                               # the toy table does contain both-arm zipcode-months


# ---- forecast_X, rain_share (toy inputs, no file) ----

def _forecast_inputs():
    ''' toy inputs of forecast_X: ZCTA 00001 complete, 00002 without FSF and census; release 2013 (also 2012, to be ignored) '''
    import pandas as pd
    idx = pd.MultiIndex.from_tuples([(z, s) for z in ('00001', '00002') for s in ('ssp245', 'ssp370', 'ssp585')],
                                    names=['zcta', 'ssp'])
    rain = pd.DataFrame({'prism_p50': [100.0] * 3 + [200.0] * 3, 'prism_p90': [150.0] * 3 + [300.0] * 3,
                         'average': [110.0, 120.0, 130.0, 210.0, 220.0, 230.0],
                         'worst': [165.0, 180.0, 195.0, 315.0, 330.0, 345.0]}, index=idx)
    fsf = pd.DataFrame({'pct_fs_risk_2022_100': [10.0], 'pct_fs_risk_2052_100': [12.0], 'count_property': [50]},
                       index=pd.Index(['00001'], name='zip5'))
    cidx = pd.MultiIndex.from_tuples([(2012, '00001'), (2013, '00001')], names=['release', 'zcta'])
    census = pd.DataFrame({'income': [999.0, 100.0], 'population': [1.0, 20.0], 'renter_fraction': [0.9, 0.1],
                           'educated_fraction': [0.9, 0.2], 'white_fraction': [0.9, 0.3], 'acs_match_share': [1.0, 1.0]},
                          index=cidx)
    census['acs_same_code'] = pd.array([True, True], dtype='boolean')
    cpi = pd.Series({2012: 110.0, 2013: 120.0, 2014: 132.0}, name='cpi')
    return dict(rain=rain, fsf=fsf, census=census, cpi=cpi)


def test_rain_share():
    from floody.data import rain_share
    t = [4.0, 1.0, 3.0, 2.0]
    assert rain_share([0.5, 1.0, 2.5, 4.0, 5.0], t).tolist() == [1.0, 1.0, 0.5, 0.25, 0.0]   # share with rain >= value
    with pytest.raises(ValueError):
        rain_share([1.0], [])
    with pytest.raises(ValueError):
        rain_share([np.nan], t)


def test_forecast_X():
    from floody.data import forecast_X, FORECAST_FLAGS
    inp = _forecast_inputs()
    X = forecast_X([1, '00002'], release=2013, base=2014, train_rain=[100.0, 150.0, 200.0, 250.0], **inp)
    assert X.index.names == ['climate', 'scenario', 'zcta'] and len(X) == 4 * 2 * 2
    assert list(X.columns) == FEMA.COVARIATES + list(FORECAST_FLAGS) + ['rain_share', 'rain_extrapolated']
    rain = X['mean_monthly_rainfall']
    assert rain[('baseline', 'average', '00001')] == 100.0 and rain[('baseline', 'worst', '00002')] == 300.0   # p50 / p90
    assert rain[('ssp370', 'average', '00001')] == 120.0 and rain[('ssp585', 'worst', '00002')] == 345.0
    risk = X['flood_risk100']
    assert risk[('baseline', 'worst', '00001')] == 10.0 and risk[('ssp245', 'average', '00001')] == 12.0      # FSF 2022 / 2052
    a = X.xs('00001', level='zcta')
    assert a['median_household_income'].tolist() == pytest.approx([100.0 * 132 / 120] * 8)   # release 2013, 2014 dollars
    assert (a['population'] == 20.0).all() and (a['white_fraction'] == 0.3).all()
    assert not a[list(FORECAST_FLAGS)].to_numpy().any()
    b = X.xs('00002', level='zcta')                                             # kept, flagged, NaN
    assert b['fsf_missing'].all() and b['acs_missing'].all() and b['acs_income_missing'].all()
    assert b['flood_risk100'].isna().all() and b['median_household_income'].isna().all()
    assert X.loc[('baseline', 'average', '00001'), 'rain_share'] == 1.0
    assert X.loc[('baseline', 'worst', '00002'), 'rain_share'] == 0.0 and X.loc[('baseline', 'worst', '00002'), 'rain_extrapolated']
    assert not X.loc[('baseline', 'average', '00002'), 'rain_extrapolated']    # 200 mm: 2 of 4 rows
    assert set(X.attrs['periods']) == {'baseline', 'ssp'}
    assert 'rain_share' not in forecast_X(['00001'], release=2013, base=2014, **inp).columns


def test_forecast_X_raises():
    from floody.data import forecast_X
    inp = _forecast_inputs()
    with pytest.raises(ValueError):                                             # repeated ZCTA
        forecast_X(['00001', 1], release=2013, base=2014, **inp)
    with pytest.raises(ValueError):                                             # no rain for this ZCTA
        forecast_X(['00003'], release=2013, base=2014, **inp)
    with pytest.raises(ValueError):                                             # release not in census
        forecast_X(['00001'], release=2014, base=2014, **inp)
    inp['rain'].loc[('00001', 'ssp370'), 'prism_p50'] = 101.0
    with pytest.raises(ValueError):                                             # baseline rain differs between SSPs
        forecast_X(['00001'], release=2013, base=2014, **inp)
