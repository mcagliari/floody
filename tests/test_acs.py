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


def test_agreement_exact_and_relative():
    ref = acs.covariates(acs.numeric(_raw()), dropna=False).iloc[:1]
    ours = ref.copy()
    ours['white_fraction'] *= 1 + 1e-7       # within rtol
    ours['renter_fraction'] *= 1 + 1e-5      # outside
    table, ok = acs.agreement(ours, ref)
    assert table.loc['white_fraction', 'share'] == 1.0
    assert table.loc['renter_fraction', 'share'] == 0.0
    assert table.loc['income', 'share'] == 1.0
