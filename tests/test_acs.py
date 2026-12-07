import numpy as np
import pandas as pd

from floody import acs


def _raw():
    # strings as the API returns them; ZCTA 00002 has no income (-666666666) and population 0
    v = {'B19013_001E': ['50000', '-666666666', '72000'],
         'B01003_001E': ['1000', '0', '400'],
         'B25008_001E': ['990', '0', '400'],
         'B25008_003E': ['300', '0', '100'],
         'B15003_001E': ['700', '0', '0'],
         'B15003_022E': ['100', '0', '0'],
         'B15003_023E': ['50', '0', '0'],
         'B15003_024E': ['10', '0', '0'],
         'B15003_025E': ['5', '0', '0'],
         'B02001_001E': ['1000', '0', '400'],
         'B02001_002E': ['800', '0', '200'],
         'state': ['72', '72', '06'],
         'zip code tabulation area': ['00001', '00002', '90001']}
    return pd.DataFrame(v)


def test_release_url_state_wildcard_before_2020():
    assert acs.release_url(2019).endswith('&in=state:*')
    assert 'in=state' not in acs.release_url(2020)
    assert 'key' not in acs.release_url(2019)


def test_numeric_negative_codes_and_index():
    n = acs.numeric(_raw())
    assert n.index.tolist() == ['00001', '00002', '90001']
    assert np.isnan(n.loc['00002', 'B19013_001E'])
    assert n.loc['00001', 'B19013_001E'] == 50000.0


def test_covariates_hahn_formulas_and_masks():
    c = acs.covariates(acs.numeric(_raw()), dropna=False)
    assert c.loc['00001', 'renter_fraction'] == 0.3
    assert c.loc['00001', 'educated_fraction'] == 165 / 700
    assert c.loc['00001', 'white_fraction'] == 0.8
    assert np.isnan(c.loc['00002', 'renter_fraction'])          # population 0
    assert np.isnan(c.loc['90001', 'educated_fraction'])        # no population 25+
    assert acs.covariates(acs.numeric(_raw())).index.tolist() == ['00001']


def test_education_b15002_sums_both_sexes():
    raw = _raw()
    b2 = {v: ['0', '0', '0'] for v in acs.B15002_VARIABLES}
    b2['B15002_001E'] = ['700', '0', '0']
    b2['B15002_015E'] = ['60', '0', '0']     # male bachelor's
    b2['B15002_018E'] = ['5', '0', '0']      # male doctorate
    b2['B15002_032E'] = ['40', '0', '0']     # female bachelor's
    b2['B15002_033E'] = ['60', '0', '0']     # female master's
    raw = raw.assign(**b2)
    n = acs.numeric(raw, acs.VARIABLES + acs.B15002_VARIABLES)
    e2 = acs.education_counts(n, 'B15002')
    e3 = acs.education_counts(n, 'B15003')
    assert e2.loc['00001'].tolist() == e3.loc['00001'].tolist() == [700.0, 165.0]
    c2 = acs.covariates(n, dropna=False, education='B15002')
    assert c2.loc['00001', 'educated_fraction'] == 165 / 700
    assert np.isnan(c2.loc['90001', 'educated_fraction'])


def test_release_variables_by_year():
    assert acs.release_variables(2012) == acs.VARIABLES
    v11 = acs.release_variables(2011)
    assert not any(v.startswith('B15003') for v in v11)
    assert set(acs.B15002_VARIABLES) <= set(v11) and len(v11) == 15
    assert acs.education_table(2011) == 'B15002' and acs.education_table(2024) == 'B15003'


def test_zcta_match_rule_a_and_groups(tmp_path):
    hdr = 'OID_ZCTA5_10|GEOID_ZCTA5_10|AREALAND_ZCTA5_10|GEOID_ZCTA5_20|AREALAND_ZCTA5_20|AREALAND_PART\n'
    lines = ['1|00001|1000|00001|1000|1000',      # identical -> G1
             '2|00002|1000|00002|1000|950',       # same code, 95% both ways -> G2
             '3|00003|1000|00002|1000|50',
             '4|00003|1000|00005|1000|600',       # other code, 60% -> G3
             '5|00004|1000|00005|1000|400',
             '6|00006|1000|00007|1000|500',       # tie 50/50 -> lower code 00006, G4
             '7|00008|1000|00007|1000|500',
             '|||00009|1000|1000']               # no 2010 ZCTA
    f = tmp_path / 'rel.txt'
    f.write_text('﻿' + hdr + '\n'.join(lines) + '\n')
    m = acs.zcta_match(f)
    assert m['group'].to_dict() == {'00001': 'G1', '00002': 'G2', '00005': 'G3', '00007': 'G4', '00009': 'none'}
    assert m.loc['00005', 'zcta10'] == '00003' and m.loc['00005', 'share20'] == 0.6
    assert m.loc['00007', 'zcta10'] == '00006'
    v10 = pd.DataFrame({'income': [1.0, 2.0, 3.0]}, index=pd.Index(['00001', '00002', '00003'], name='zcta'))
    v20 = acs.to_2020(v10, m)
    assert v20.loc['00005', 'income'] == 3.0 and np.isnan(v20.loc['00007', 'income']) and np.isnan(v20.loc['00009', 'income'])


def test_agreement_exact_and_relative():
    ref = acs.covariates(acs.numeric(_raw()), dropna=False).iloc[:1]
    ours = ref.copy()
    ours['white_fraction'] *= 1 + 1e-7       # within rtol
    ours['renter_fraction'] *= 1 + 1e-5      # outside
    table, ok = acs.agreement(ours, ref)
    assert table.loc['white_fraction', 'share'] == 1.0
    assert table.loc['renter_fraction', 'share'] == 0.0
    assert table.loc['income', 'share'] == 1.0
