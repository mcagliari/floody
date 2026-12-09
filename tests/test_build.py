import numpy as np
import pandas as pd
import pytest


def _inputs():
    gpd = pytest.importorskip('geopandas')
    from shapely.geometry import box
    # three 1 km squares: 00001 and 00002 share a border, 00003 lies 2 km from 00001
    shapes = gpd.GeoDataFrame({'zip5': ['00001', '00002', '00003']},
                              geometry=[box(0, 0, 1000, 1000), box(1000, 0, 2000, 1000), box(3000, 0, 4000, 1000)],
                              crs=5070).set_index('zip5')
    zctas20 = pd.Series({'010010201001': frozenset({'00001'}), '010010201002': frozenset({'00001', '00002'})})
    zctas10 = pd.Series(dtype=object)
    # CRS: 010001 in the lists (class 8 from 2008-10); 010002 only in the Status Book (class 9 from 2009-06)
    lists = pd.DataFrame({'list_date': ['2008-10', '2009-05'], 'as_of': pd.to_datetime(['2008-10-01', '2009-05-01']),
                          'community': ['010001', '010001'], 'entry_date': pd.to_datetime(['2005-10-01'] * 2),
                          'effective_date': pd.to_datetime(['2008-10-01'] * 2), 'cls': [8, 8], 'partial': [False, False]})
    sb = pd.DataFrame({'community': ['010001', '010002'], 'cls': [8.0, 9.0],
                       'entry_date': pd.to_datetime(['2005-10-01', '2009-01-01']),
                       'effective_date': pd.to_datetime(['2008-10-01', '2009-06-01'])})
    # community layer: 010001 = the square of 00001; 010002 is not in the layer
    communities = gpd.GeoDataFrame({'community': ['010001']}, geometry=[box(0, 0, 1000, 1000)], crs=5070).set_index('community')
    return dict(lists=lists, status_book=sb, zctas20=zctas20, zctas10=zctas10, shapes=shapes, communities=communities)


def _v3():
    rows = [  # id, zipcode, community, block group, loss, building paid, policies, net building
        (0, '00001', '010001', '010010201001', '2010-01-01', 1000, 1, 1000),   # OK
        (1, '00001', '010001', '010010201001', '2003-06-01', 1000, 1, 1000),   # outside the window
        (2, '00001', '010001', '010010201001', '2010-01-01', 0, 1, 0),         # nothing paid
        (3, '00001', '020001', '010010201001', '2010-01-01', 1000, 1, 1000),   # number from another state
        (4, '00001', '019999', '010010201001', '2010-01-01', 1000, 1, 1000),   # number nowhere
        (5, '99999', '010001', '010010201002', '2010-01-01', 1000, 1, 1000),   # C, two ZCTAs: dropped
        (6, '00003', '010001', '010010201001', '2010-01-01', 1000, 1, 1000),   # B, 2 km away: flagged
        (7, '00002', '010002', '010010201002', '2010-01-01', 1000, 5, 0),      # multi-unit, net 0, Status Book class
        (8, '00001', '010001', '010010201001', '2010-01-01', -100, 1, -100),   # negative payment
    ]
    t = pd.DataFrame(rows, columns=['id', 'reportedZipCode', 'nfipRatedCommunityNumber', 'censusGeoid', 'dateOfLoss',
                                    'amountPaidOnBuildingClaim', 'policyCount', 'netBuildingPaymentAmount'])
    t['dateOfLoss'] = pd.to_datetime(t['dateOfLoss'])
    t['yearOfLoss'] = t['dateOfLoss'].dt.year
    t['state'] = 'AL'
    t['crsClassCode'] = np.nan
    t['amountPaidOnContentsClaim'] = 0.0
    t['netContentsPaymentAmount'] = 0.0
    t['totalBuildingInsuranceCoverage'] = 100000
    t['totalContentsInsuranceCoverage'] = 0
    t['latitude'] = 30.0
    t['longitude'] = -88.0
    return t


def test_claims_net_cut():
    from floody.build import claims
    v3 = _v3()
    v3['netBuildingPaymentAmount'] = v3['netBuildingPaymentAmount'].astype(float)
    v3.loc[0, 'netBuildingPaymentAmount'] = 0.004                    # rounds to 0 cents: cut
    v3.loc[6, ['netBuildingPaymentAmount', 'netContentsPaymentAmount']] = [np.nan, 0.01]   # missing -> 0; one cent: kept
    out, steps, dropped = claims(v3, **_inputs(), set_class=(), follow=())
    assert steps['after step'].tolist()[5] == '2. net building + contents > 0'
    assert steps['claims'].tolist() == [9, 8, 8, 7, 7, 4, 3, 2, 1]
    assert out['id'].tolist() == [6]                                  # 0 (net ~0), 7 (net 0), 8 (net < 0) cut at step 2
    assert not out['fully_recovered'].any()
    assert dropped.to_dict() == {0: 'net <= 0', 1: 'loss outside the window', 2: 'paid = 0', 3: 'community not in the claim state',
                                 4: 'community in no list', 5: 'no ZCTA', 7: 'net <= 0', 8: 'net <= 0'}
    assert out.index.intersection(dropped.index).empty and out.index.union(dropped.index).equals(v3.index)


def test_claims():
    from floody.build import claims
    out, steps, dropped = claims(_v3(), **_inputs(), set_class=(), follow=(), net_positive=False)
    assert steps['claims'].tolist() == [9, 8, 8, 7, 7, 6, 5, 4]
    assert steps['removed'].tolist() == [0, 1, 0, 1, 0, 1, 1, 1]
    assert out['id'].tolist() == [0, 6, 7, 8]
    assert out['zcta'].tolist() == ['00001', '00003', '00002', '00001']
    assert out['case'].tolist() == ['OK', 'B', 'OK', 'OK']
    assert out['zip_mismatch'].tolist() == [False, True, False, False]
    assert out['community_mismatch'].tolist() == [False, True, False, False]   # 00003 lies 2 km from 010001
    assert out['community_unmapped'].tolist() == [False, False, True, False]   # 010002 not in the layer
    assert out['cls'].tolist() == [8, 8, 9, 8]
    assert out['treated'].all()
    assert (out['crs_hahn'] == 11).all()                       # Hahn: missing class -> 11
    assert out['multi_unit'].tolist() == [False, False, True, False]
    assert out['fully_recovered'].tolist() == [False, False, True, False]
    assert out['negative_payment'].tolist() == [False, False, False, True]
    assert out['paid'].tolist() == [1000, 1000, 1000, 100]
    assert dropped.to_dict() == {1: 'loss outside the window', 2: 'paid = 0', 3: 'community not in the claim state',
                                 4: 'community in no list', 5: 'no ZCTA'}


def _claims():
    rows = [  # zcta, community, cls, paid, policyCount, crs_flag, zip_mismatch
        ('00001', '010001', 8, 1000., 1, '', False),      # treated, class 8
        ('00001', '010003', 7, 3000., 1, '', False),      # treated, class 7: same ZCTA-month, other class
        ('00001', '010004', 8, 2000., 2, '', False),      # treated, class 8, multi-unit
        ('00001', '010002', 10, 500., 1, 'gap', False),   # control
        ('00001', '010005', 10, 1500., 1, '', False),     # control, second community
        ('00002', '010001', 8, 9000., 1, '', True),       # location mismatch: left out
    ]
    c = pd.DataFrame(rows, columns=['zcta', 'community', 'cls', 'paid', 'policyCount', 'crs_flag', 'zip_mismatch'])
    c['id'] = range(len(c))
    c['year'] = 2010
    c['month'] = 1
    c['treated'] = c['cls'] <= 9
    c['multi_unit'] = c['policyCount'] > 1
    for f in ['community_mismatch', 'fully_recovered', 'negative_payment', 'community_unmapped']:
        c[f] = False
    return c


def _points():
    return pd.DataFrame({'zlat': [30.0, 31.0], 'zlon': [-88.0, -89.0]}, index=pd.Index(['00001', '00002'], name='zip5'))


def test_rows_by_class():
    from floody.build import rows
    r, steps = rows(_claims(), _points(), by='cls')
    assert steps['claims'].tolist() == [6, 5, 5]
    assert steps['removed'].tolist() == [0, 1, 0]
    assert r['cls'].tolist() == [10, 7, 8]                     # sorted by arm, then class
    r = r.set_index('cls').sort_index()
    assert r['treated'].tolist() == [True, True, False]
    assert r['claims'].tolist() == [1, 2, 2]
    assert r['policies'].tolist() == [1, 3, 2]
    assert r['paid'].tolist() == [3000, 3000, 2000]
    assert r['outcome'].tolist() == [3000, 1000, 1000]
    assert r['communities'].tolist() == ['010003', '010001;010004', '010002;010005']
    assert r['gap'].tolist() == [0, 0, 0.5]
    assert r['multi_unit'].tolist() == [0, 0.5, 0]
    assert 'fully_recovered' not in r.columns                           # all False after the net cut: not carried (2026-12-09)
    assert (r['zcta'] == '00001').all() and (r['lat'] == 30.0).all() and (r['lon'] == -88.0).all()


def test_rows_by_arm_and_units():
    from floody.build import rows
    r, _ = rows(_claims(), _points(), by='treated')
    t = r.set_index('treated').loc[True]
    assert (t['claims'], t['policies'], t['paid'], t['outcome']) == (3, 4, 6000, 1500)
    assert (t['cls_min'], t['cls_max']) == (7, 8) and np.isclose(t['cls_mean'], 23 / 3)
    assert t['communities'] == '010001;010003;010004'
    r, steps = rows(_claims(), _points(), by='treated', units='drop')
    assert steps['claims'].tolist() == [6, 5, 5, 4]
    t = r.set_index('treated').loc[True]
    assert (t['claims'], t['paid'], t['outcome']) == (2, 4000, 2000)
    r, _ = rows(_claims(), _points(), exclude=())
    assert set(r['zcta']) == {'00001', '00002'}
    each, _ = rows(_claims(), _points(), by='treated')
    r, _ = rows(_claims(), _points(), by='treated', units='claim')      # file (ii): same rows as (i), outcome per claim
    assert r.drop(columns='outcome').equals(each.drop(columns='outcome'))
    t = r.set_index('treated').loc[True]
    assert (t['claims'], t['policies'], t['paid'], t['outcome']) == (3, 4, 6000, 2000)
    assert r.set_index('treated').loc[False, 'outcome'] == each.set_index('treated').loc[False, 'outcome']   # no multi-unit claim
    with pytest.raises(ValueError, match='units must be'):
        rows(_claims(), _points(), units='unit')


def test_rows_guards():
    from floody.build import rows
    c = _claims()
    c.loc[0, 'cls'] = np.nan
    with pytest.raises(ValueError, match='without a CRS class'):
        rows(c, _points())
    with pytest.raises(ValueError, match='without a point'):
        rows(_claims(), _points().iloc[:1], exclude=())
    for value in [np.nan, 0]:
        c = _claims()
        c.loc[0, 'policyCount'] = value
        with pytest.raises(ValueError, match='without a policyCount >= 1'):
            rows(c, _points())
    c = _claims()
    c.loc[5, 'policyCount'] = np.nan                           # on a claim left out by the exclusions: no error
    rows(c, _points())


def test_read_fsf(tmp_path):
    from floody.build import FSF_NAMES, read_fsf
    header = ['ZIP_CODE', 'PO_NAME', 'STATE'] + list(FSF_NAMES) + ['Shape *']
    values = {c: 0 for c in FSF_NAMES}
    values.update({'count_prop': 200, 'count_fs_2': 30, 'pct_fs_r_2': 15.0, 'pct_fs_r_3': 17.5})
    lines = [','.join(header),
             ','.join(['601', 'Adjuntas', 'PR'] + [str(values[c]) for c in FSF_NAMES] + ['Polygon']),
             ','.join(['77001', 'Houston', 'TX'] + ['0'] * len(FSF_NAMES) + ['Polygon'])]
    f = tmp_path / 'fsf.csv'
    f.write_text('\n'.join(lines) + '\n')
    fsf = read_fsf(str(f))
    assert fsf.index.tolist() == ['00601', '77001']                 # leading zeros restored
    assert fsf.loc['00601', 'count_property'] == 200
    assert fsf.loc['00601', 'count_fs_risk_2022_100'] == 30
    assert fsf.loc['00601', 'pct_fs_risk_2022_100'] == 15.0          # pct_fs_r_2 = 100-yr %, 2022
    assert fsf.loc['00601', 'pct_fs_risk_2052_100'] == 17.5          # pct_fs_r_3 = 100-yr %, 2052
    assert len(FSF_NAMES) == 33 and len(set(FSF_NAMES.values())) == 33


def test_add_fsf():
    from floody.build import add_fsf
    fsf = pd.DataFrame({'count_property': [200, 0], 'pct_fs_risk_2022_100': [15.0, 0.0]},
                       index=pd.Index(['00001', '00002'], name='zip5'))
    rows = pd.DataFrame({'zcta': ['00001', '00001', '00002', '00003'], 'claims': [1, 2, 3, 4]})
    assert add_fsf(rows, fsf)['claims'].tolist() == [1, 2]          # default: both flags left out
    r = add_fsf(rows, fsf, exclude=())
    assert len(r) == 4 and r['claims'].tolist() == [1, 2, 3, 4]       # no row removed, order kept
    assert r['flood_risk100'].tolist()[:3] == [15.0, 15.0, 0.0] and np.isnan(r['flood_risk100'].iloc[3])
    assert r['fsf_missing'].tolist() == [False, False, False, True]
    assert r['fsf_no_properties'].tolist() == [False, False, True, False]
    assert 'flood_risk100' not in rows.columns                       # input not changed


def test_read_and_add_prism(tmp_path):
    from floody.build import add_prism, read_prism
    d = pd.DataFrame({'zcta': ['00601', '00601', '77001'], 'year': np.array([2005, 2005, 2005], dtype=np.int16),
                      'month': np.array([8, 9, 8], dtype=np.int8), 'ppt_mm': np.array([120.5, 80.0, np.nan], dtype=np.float32),
                      'frac': np.array([1.0, 1.0, 0.7], dtype=np.float32)})
    f = tmp_path / 'p.parquet'
    d.to_parquet(f)
    prism = read_prism(str(f))
    assert prism.loc[('00601', 2005, 9), 'ppt_mm'] == 80.0
    rows = pd.DataFrame({'zcta': ['00601', '00601', '77001', '99999', '00601'], 'year': [2005, 2005, 2005, 2005, 2026],
                         'month': [9, 8, 8, 8, 8], 'claims': [1, 2, 3, 4, 5]})
    assert add_prism(rows, prism)['claims'].tolist() == [1, 2]          # default: rows without rain left out
    r = add_prism(rows, prism, exclude=())
    assert r['claims'].tolist() == [1, 2, 3, 4, 5]                      # no row removed, order kept
    assert r['mean_monthly_rainfall'].tolist()[:2] == [80.0, 120.5]     # matched on ZCTA, year and month
    assert r['prism_missing'].tolist() == [False, False, True, True, True]  # NaN value, ZCTA not in file, year not in file
    assert r['prism_frac'].tolist()[:3] == [1.0, 1.0, pytest.approx(0.7)]
    assert 'mean_monthly_rainfall' not in rows.columns                 # input not changed
    with pytest.raises(ValueError):
        dup = tmp_path / 'dup.parquet'
        pd.concat([d, d]).to_parquet(dup)
        read_prism(str(dup))


def test_read_cpi(tmp_path):
    from floody.build import read_cpi
    months = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUNE', 'JULY', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC']
    blank = [None] * 13
    sheet = [['Consumer Price Index Retroactive Series (R-CPI-U-RS)'] + blank, ['December 1977=100'] + blank,
             ['YEAR'] + months + ['AVG'],
             [1977] + [None] * 11 + [100, None],                                  # base year: December only, no average
             [2024] + [460.0] * 12 + [462.511167],
             [2025] + [470.0] * 9 + ['-'] + [478.0] * 2 + [474.994083],          # a missing month, average as published
             [None] * 14, ['Note: the Oct 2025 data values are not available.'] + blank]
    f = tmp_path / 'cpi.xlsx'
    pd.DataFrame(sheet).to_excel(f, header=False, index=False)
    cpi = read_cpi(str(f))
    assert cpi.index.tolist() == [2024, 2025]                                    # title, base year and note rows skipped
    assert cpi.loc[2024] == 462.511167 and cpi.loc[2025] == 474.994083         # the AVG column, not a mean of the months
    assert cpi.index.dtype == np.int64
    dup = tmp_path / 'dup.xlsx'
    pd.DataFrame(sheet + [sheet[4]]).to_excel(dup, header=False, index=False)
    with pytest.raises(ValueError):
        read_cpi(str(dup))
    nohead = tmp_path / 'nohead.xlsx'
    pd.DataFrame([r for r in sheet if r[0] != 'YEAR']).to_excel(nohead, header=False, index=False)
    with pytest.raises(ValueError):
        read_cpi(str(nohead))


def test_rows_default_by_arm():
    from floody.build import rows
    r, _ = rows(_claims(), _points())
    assert 'cls' not in r.columns and sorted(r['treated'].tolist()) == [False, True]


def test_read_acs(tmp_path):
    from floody import acs
    from floody.build import read_acs
    (tmp_path / 'raw-census').mkdir()
    (tmp_path / 'raw-acs').mkdir()
    hdr = 'OID_ZCTA5_10|GEOID_ZCTA5_10|AREALAND_ZCTA5_10|GEOID_ZCTA5_20|AREALAND_ZCTA5_20|AREALAND_PART\n'
    lines = ['1|00001|1000|00001|900|900',        # 2020 00001 = 2010 00001 (same code, share 1)
             '2|00001|1000|00002|1000|100',
             '3|00003|1000|00002|1000|900',       # 2020 00002: 90% in 2010 00003 -> other code
             '|||00009|1000|1000']               # no 2010 ZCTA
    (tmp_path / 'raw-census' / 'tab20_zcta510_zcta520_natl.txt').write_text('﻿' + hdr + '\n'.join(lines) + '\n')
    # release 2011 (2010 ZCTAs, B15002 education): 00001 and 00003
    v11 = {'B19013_001E': ['40000', '30000'], 'B01003_001E': ['1000', '500'], 'B25008_001E': ['1000', '500'],
           'B25008_003E': ['200', '100'], 'B02001_001E': ['1000', '500'], 'B02001_002E': ['500', '250'],
           'B15002_001E': ['600', '300']}
    v11.update({v: ['10', '5'] for v in acs.B15002_BACHELOR_OR_MORE})
    t11 = pd.DataFrame(v11)[acs.release_variables(2011)]
    t11['state'] = ['01', '01']
    t11['zip code tabulation area'] = ['00001', '00003']
    t11.to_csv(tmp_path / 'raw-acs' / 'acs5_2011.csv', index=False)
    # release 2021 (2020 ZCTAs, B15003): 00002 without median income
    v21 = {'B19013_001E': ['60000', '-666666666'], 'B01003_001E': ['1100', '400'], 'B25008_001E': ['1100', '400'],
           'B25008_003E': ['220', '40'], 'B15003_001E': ['700', '200'], 'B15003_022E': ['100', '20'],
           'B15003_023E': ['50', '0'], 'B15003_024E': ['10', '0'], 'B15003_025E': ['5', '0'],
           'B02001_001E': ['1100', '400'], 'B02001_002E': ['600', '100']}
    t21 = pd.DataFrame(v21)[acs.VARIABLES]
    t21['zip code tabulation area'] = ['00001', '00002']
    t21.to_csv(tmp_path / 'raw-acs' / 'acs5_2021.csv', index=False)

    c = read_acs(str(tmp_path), releases=(2011, 2021))
    assert c.index.names == ['release', 'zcta']
    assert c.loc[(2011, '00001'), 'income'] == 40000 and c.loc[(2011, '00001'), 'educated_fraction'] == pytest.approx(80 / 600)
    assert c.loc[(2011, '00001'), 'acs_match_share'] == 1.0 and c.loc[(2011, '00001'), 'acs_same_code']
    assert c.loc[(2011, '00002'), 'income'] == 30000                    # rule A: from 2010 00003
    assert c.loc[(2011, '00002'), 'acs_match_share'] == 0.9 and not c.loc[(2011, '00002'), 'acs_same_code']
    assert np.isnan(c.loc[(2011, '00009'), 'income']) and pd.isna(c.loc[(2011, '00009'), 'acs_same_code'])
    assert c.loc[(2021, '00001'), 'educated_fraction'] == pytest.approx(165 / 700)
    assert np.isnan(c.loc[(2021, '00002'), 'income']) and c.loc[(2021, '00002'), 'population'] == 400  # missing kept as NaN
    assert c.loc[(2021, '00002'), 'acs_match_share'] == 1.0 and c.loc[(2021, '00002'), 'acs_same_code']
    assert str(c['acs_same_code'].dtype) == 'boolean'


def _census():
    cov = {'income': [100.0, 200.0, 300.0, np.nan], 'population': [10.0, 20.0, 30.0, 40.0], 'renter_fraction': [0.1] * 4,
           'educated_fraction': [0.2] * 4, 'white_fraction': [0.3] * 4, 'acs_match_share': [1.0, 0.9, 1.0, 1.0]}
    idx = pd.MultiIndex.from_tuples([(2011, '00001'), (2012, '00001'), (2013, '00001'), (2013, '00002')],
                                    names=['release', 'zcta'])
    out = pd.DataFrame(cov, index=idx)
    out['acs_same_code'] = pd.array([True, False, True, True], dtype='boolean')
    return out


def test_add_acs():
    from floody.build import add_acs
    cpi = pd.Series({2011: 100.0, 2012: 110.0, 2013: 120.0, 2014: 130.0}, name='cpi')
    rows = pd.DataFrame({'zcta': ['00001', '00001', '00001', '00001', '00002', '00003'],
                         'year': [2004, 2010, 2011, 2025, 2011, 2011], 'claims': [1, 2, 3, 4, 5, 6]})
    assert add_acs(rows, _census(), cpi, base=2013)['claims'].tolist() == [1, 2, 3, 4]   # default: missing census left out
    r = add_acs(rows, _census(), cpi, exclude=(), base=2013)
    assert r['claims'].tolist() == [1, 2, 3, 4, 5, 6]                       # no row removed, order kept
    assert r['acs_release'].tolist() == [2011, 2012, 2013, 2013, 2013, 2013]  # year + 2, clipped to 2011 ... 2013
    assert r['acs_income_nominal'].tolist()[:4] == [100.0, 200.0, 300.0, 300.0]
    assert r['median_household_income'].tolist()[:4] == pytest.approx([120.0, 200.0 * 120 / 110, 300.0, 300.0])
    assert r['population'].tolist()[:5] == [10.0, 20.0, 30.0, 30.0, 40.0]  # not adjusted
    assert r['acs_match_share'].tolist()[:2] == [1.0, 0.9]
    assert r['acs_same_code'].tolist()[:2] == [True, False] and pd.isna(r['acs_same_code'].iloc[5])
    assert r['acs_missing'].tolist() == [False, False, False, False, True, True]        # no income; ZCTA not in the release
    assert r['acs_income_missing'].tolist() == [False, False, False, False, True, True]
    assert 'acs_release' not in rows.columns                                # input not changed
    with pytest.raises(ValueError):                                         # no CPI for the base year
        add_acs(rows, _census(), cpi, base=2024)
    with pytest.raises(ValueError):                                         # releases not consecutive
        add_acs(rows, _census().drop(2012, level='release'), cpi, base=2013)


def test_in_base_dollars():
    from floody.build import in_base_dollars
    cpi = pd.Series({2010: 100.0, 2012: 120.0, 2013: 125.0}, name='cpi')
    rows = pd.DataFrame({'year': [2010, 2012, 2013], 'paid': [1000.0, 600.0, 50.0], 'outcome': [500.0, 600.0, 25.0]},
                        index=[7, 3, 5])
    r = in_base_dollars(rows, cpi, base=2012)
    assert r['paid'].tolist() == pytest.approx([1200.0, 600.0, 48.0])      # × cpi[2012] / cpi[year]
    assert r['outcome'].tolist() == pytest.approx([600.0, 600.0, 24.0])
    assert r['paid_nominal'].tolist() == [1000.0, 600.0, 50.0] and r['outcome_nominal'].tolist() == [500.0, 600.0, 25.0]
    assert r.index.tolist() == [7, 3, 5] and 'paid_nominal' not in rows.columns   # order kept, input not changed
    with pytest.raises(ValueError):                                         # already converted
        in_base_dollars(r, cpi, base=2012)
    with pytest.raises(ValueError):                                         # no CPI for 2011
        in_base_dollars(rows.assign(year=[2011, 2012, 2013]), cpi, base=2012)
    with pytest.raises(ValueError):                                         # no CPI for the base year
        in_base_dollars(rows, cpi, base=2024)


def test_add_covariates():
    from floody.build import add_covariates
    # 4 rows: 00001 complete; 00002 without FSF; 00003 without rain; 00004 without census
    rows = pd.DataFrame({'zcta': ['00001', '00002', '00003', '00004'], 'year': [2011] * 4, 'month': [8] * 4,
                         'treated': [True, False, False, True], 'claims': [1, 2, 3, 4], 'paid': [1000.0] * 4,
                         'outcome': [500.0] * 4})
    fsf = pd.DataFrame({'count_property': [10, 10, 10], 'pct_fs_risk_2022_100': [5.0, 6.0, 7.0]},
                       index=pd.Index(['00001', '00003', '00004'], name='zip5'))
    prism = pd.DataFrame({'ppt_mm': [100.0, 120.0], 'frac': [1.0, 1.0]},
                         index=pd.MultiIndex.from_tuples([('00001', 2011, 8), ('00004', 2011, 8)], names=['zcta', 'year', 'month']))
    census = pd.DataFrame({'income': [50000.0, 60000.0], 'population': [100.0, 200.0], 'renter_fraction': [0.1, 0.2],
                           'educated_fraction': [0.3, 0.4], 'white_fraction': [0.5, 0.6], 'acs_match_share': [1.0, 1.0]},
                          index=pd.MultiIndex.from_tuples([(2013, '00001'), (2013, '00002')], names=['release', 'zcta']))
    census['acs_same_code'] = pd.array([True, True], dtype='boolean')
    cpi = pd.Series({2011: 100.0, 2013: 110.0, 2024: 150.0})
    r, steps = add_covariates(rows, fsf, prism, census, cpi)
    assert r['zcta'].tolist() == ['00001']
    assert r['paid'].iloc[0] == pytest.approx(1500.0) and r['median_household_income'].iloc[0] == pytest.approx(50000 * 150 / 110)
    assert r['flood_risk100'].iloc[0] == 5.0 and r['mean_monthly_rainfall'].iloc[0] == 100.0
    assert steps['rows'].tolist() == [4, 3, 2, 1] and steps['claims'].tolist() == [10, 8, 5, 1]
    assert steps['removed rows'].tolist() == [0, 1, 1, 1]


def _covariated(n=10):
    ''' `add_covariates` output for n complete rows (ZCTAs 00001 ... , loss 2011-08, both arms) '''
    from floody.build import add_covariates
    z = ['%05d' % (k + 1) for k in range(n)]
    rows = pd.DataFrame({'zcta': pd.array(z, dtype='string'), 'year': [2011] * n, 'month': [8] * n,
                         'treated': [k % 2 == 0 for k in range(n)], 'claims': [1] * n, 'policies': [1] * n,
                         'paid': [1000.0 + k for k in range(n)], 'communities': pd.array(['010001;010002'] * n, dtype='string'),
                         'cls_mean': [8.0 if k % 2 == 0 else 10.0 for k in range(n)], 'lat': [30.0] * n, 'lon': [-90.0] * n,
                         'outcome': [1000.0 + k for k in range(n)]})
    fsf = pd.DataFrame({'count_property': [10] * n, 'pct_fs_risk_2022_100': [5.0] * n}, index=pd.Index(z, name='zip5'))
    prism = pd.DataFrame({'ppt_mm': [100.0] * n, 'frac': [1.0] * n},
                         index=pd.MultiIndex.from_tuples([(k, 2011, 8) for k in z], names=['zcta', 'year', 'month']))
    census = pd.DataFrame({'income': [50000.0] * n, 'population': [100.0] * n, 'renter_fraction': [0.1] * n,
                           'educated_fraction': [0.3] * n, 'white_fraction': [0.5] * n, 'acs_match_share': [1.0] * n},
                          index=pd.MultiIndex.from_tuples([(2013, k) for k in z], names=['release', 'zcta']))
    census['acs_same_code'] = pd.array([True] * n, dtype='boolean')
    cpi = pd.Series({2011: 100.0, 2013: 110.0, 2024: 150.0})
    return add_covariates(rows, fsf, prism, census, cpi)[0]


def test_compiled_columns_and_guards():
    from floody.build import COMPILED_DROP, compiled
    from floody.data import FEMA
    r = _covariated()
    t = compiled(r)
    assert t.columns[:14].tolist() == ['ZIPCODE', 'YEAROFLOSS', 'MONTHOFLOSS', 'longitude', 'latitude', 'CRS_TREAT',
                                       'paid_claim_per_policy'] + FEMA.COVARIATES
    assert t['ZIPCODE'].tolist()[:2] == [1, 2] and t['zcta'].tolist()[:2] == ['00001', '00002']
    assert t['paid_claim_per_policy'].iloc[0] == pytest.approx(1500.0) and t['paid_claim_per_policy_nominal'].iloc[0] == 1000.0
    assert 'CRS_SCORE' not in t.columns and not set(COMPILED_DROP) & set(t.columns)
    for bad in [r.assign(outcome=0.0), r.assign(population=0.0), r.assign(white_fraction=np.nan),
                r.assign(acs_missing=True), pd.concat([r, r.iloc[:1]])]:
        with pytest.raises(ValueError):
            compiled(bad)


def test_write_compiled_read_by_fema(tmp_path):
    pytest.importorskip('h5py')
    from astropy.table import Table
    from floody.build import write_compiled
    from floody.data import FEMA
    r = _covariated()
    path = str(tmp_path / 'c.hdf5')
    t, sha = write_compiled(r, path, meta={'source': 'test'})
    assert len(sha) == 64
    back = Table.read(path)
    assert back.colnames == t.columns.tolist() and len(back) == len(t)
    assert back['zcta'][0] == '00001' and back['communities'][0] == '010001;010002'   # text read back as text
    assert back.meta['source'] == 'test'
    f = FEMA(path)                                 # an absolute path is used as is (not under data_dir)
    assert f.file == path and f.path == path and len(f._data) == len(t)
    parts = f.prepare(split_by='zipcode', val_fraction=0.2, test_fraction=0.2, seed=1)
    n = sum(len(parts[s][a][0]) for s in parts for a in parts[s])
    assert n == len(t)
    with pytest.raises(FileExistsError):
        write_compiled(r, path)


def test_check_inputs(tmp_path):
    from floody.build import INPUTS, check_inputs
    assert len(INPUTS) == len(set(INPUTS)) and all('/' in f for f in INPUTS)
    (tmp_path / 'raw-a').mkdir()
    (tmp_path / 'raw-a' / 'x.csv').write_text('1')
    (tmp_path / 'raw-a' / 'y y.csv').write_text('2')
    (tmp_path / 'raw-a' / 'z.csv').write_text('3')
    sha1 = '6b86b273ff34fce19d6b804eff5a3f5747ada4eaa22f1d49c01e52ddb7875b4b'   # sha256 of b'1'
    (tmp_path / 'raw-a' / 'SHA256SUMS').write_text(f'{sha1}  x.csv\n{sha1}  y y.csv\n')
    t = check_inputs(str(tmp_path), files=('raw-a/x.csv', 'raw-a/y y.csv', 'raw-a/z.csv'))
    assert t['same'].tolist() == [True, False, False] and t.loc['raw-a/z.csv', 'recorded'] is None
    with pytest.raises(FileNotFoundError):
        check_inputs(str(tmp_path), files=('raw-a/w.csv',))


def test_compiled_meta(tmp_path):
    pytest.importorskip('h5py')
    from floody.build import COMPILED_FILES, BUILD_NOTEBOOK, compiled_meta, write_compiled
    assert list(COMPILED_FILES) == ['each', 'claim', 'drop']
    names = [n for n, _ in COMPILED_FILES.values()]
    assert names == ['floody.fema.v3.i.hdf5', 'floody.fema.v3.ii.hdf5', 'floody.fema.v3.iii.hdf5']
    assert compiled_meta('claim')['file'].startswith('(ii)') and BUILD_NOTEBOOK in compiled_meta('each')['code']
    with pytest.raises(ValueError):
        compiled_meta('cls')
    # same rows + same metadata -> same bytes, wherever written
    sha = [write_compiled(_covariated(), str(tmp_path / f'{k}.hdf5'), meta=compiled_meta('each'))[1] for k in range(2)]
    assert sha[0] == sha[1]


@pytest.mark.parametrize('col, value', [('paid_claim_per_policy', 0.0), ('median_household_income', -1.0),
                                        ('population', 0.0), ('flood_risk100', np.nan)])
def test_prepare_refuses_non_finite(tmp_path, col, value):
    pytest.importorskip('h5py')
    from floody.build import write_compiled
    from floody.data import FEMA
    path = str(tmp_path / 'c.hdf5')
    write_compiled(_covariated(), path)
    f = FEMA(path)
    f._data[col][3] = value                        # log10 of <= 0 (outcome, income, population) or a missing value
    with pytest.raises(ValueError, match='1 rows .* first rows: \\[3\\]'):
        f.prepare(split_by='random', val_fraction=0.2, test_fraction=0.2, seed=1)
