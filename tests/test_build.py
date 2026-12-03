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


def test_claims():
    from floody.build import claims
    out, steps, dropped = claims(_v3(), **_inputs(), set_class=(), follow=())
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
    assert dropped.to_dict() == {3: 'community not in the claim state', 4: 'community in no list', 5: 'no ZCTA'}
