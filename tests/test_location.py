from floody.location import STATE_FIPS


def test_state_fips():
    assert len(STATE_FIPS) == 56 and len(set(STATE_FIPS.values())) == 56
    assert all(len(v) == 2 and v.isdigit() for v in STATE_FIPS.values())
    assert (STATE_FIPS['AL'], STATE_FIPS['DC'], STATE_FIPS['TX'], STATE_FIPS['WY'], STATE_FIPS['PR']) == \
        ('01', '11', '48', '56', '72')


import numpy as np
import pandas as pd
import pytest


def _shapes():
    gpd = pytest.importorskip('geopandas')
    from shapely.geometry import box
    # three 1 km squares: 00001 and 00002 share a border, 00003 lies 1 km from 00002
    return gpd.GeoDataFrame({'zip5': ['00001', '00002', '00003']},
                            geometry=[box(0, 0, 1000, 1000), box(1000, 0, 2000, 1000), box(3000, 0, 4000, 1000)],
                            crs=5070).set_index('zip5')


def test_bg_readers(tmp_path):
    from floody.location import bg_zctas, bg10_zctas
    f20 = tmp_path / 'blocks.txt'
    f20.write_text('﻿GEOID_ZCTA5_20|GEOID_TABBLOCK_20\n00001|010010201001000\n00002|010010201001001\n'
                   '|010010201002000\n00003|010010201003000\n', encoding='utf-8')
    z20 = bg_zctas(f20)
    assert z20['010010201001'] == frozenset({'00001', '00002'})
    assert z20['010010201002'] == frozenset()
    f10 = tmp_path / 'bg.txt'
    f10.write_text('﻿GEOID_BLKGRP_20|GEOID_BLKGRP_10|AREALAND_PART\n010010201001|019990000001|500\n'
                   '010010201003|019990000001|10\n010010201003|019990000002|0\n', encoding='utf-8')
    z10 = bg10_zctas(f10, z20)
    assert z10['019990000001'] == frozenset({'00001', '00002', '00003'})
    assert '019990000002' not in z10.index      # water only


def test_zip_case():
    from floody.location import zip_case
    shapes = _shapes()
    z20 = pd.Series({'000000000001': frozenset({'00001'}), '000000000002': frozenset({'00001', '00003'}),
                     '000000000003': frozenset()})
    z10 = pd.Series({'100000000001': frozenset({'00003'})})
    cl = pd.DataFrame({'zip5': ['00001', '00002', '00003', '12345', '12345', None, '99999', '00003', '00001', '00001', '00002'],
                       'bg': ['000000000001', '000000000001', '000000000001', '000000000001', '000000000002', '000000000001',
                              None, '100000000001', '999999999999', '000000000003', '100000000001']})
    r = zip_case(cl, z20, z10, shapes)
    assert list(r['case']) == ['OK', 'B', 'B', 'A', 'A', 'C', 'C', 'OK', 'unknown', 'unknown', 'B']
    assert list(r['bg_vintage']) == ['2020'] * 6 + ['', '2010', '', '2020', '2010']
    assert list(r['zcta'].fillna('-')) == ['00001', '00002', '00003', '00001', '-', '00001', '-', '00003', '00001', '00001', '00002']
    assert list(r['zip_assigned']) == [False, False, False, True, False, True] + [False] * 5
    assert list(r['zip_mismatch']) == [False, False, True] + [False] * 7 + [True]
    assert r['gap_m'].iloc[1] == 0 and r['gap_m'].iloc[2] == 2000 and r['gap_m'].iloc[10] == 1000
    assert np.isnan(r['gap_m'].iloc[0])
