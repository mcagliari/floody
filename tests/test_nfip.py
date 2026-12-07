import numpy as np
import pandas as pd

from floody import nfip


def test_zip_number():
    z = pd.Series(['70605-0304', '07758', '985', '', None, '77001.0', 33050, 'abc', '7060-50304'], dtype=object)
    np.testing.assert_array_equal(nfip.zip_number(z).values,
                                  np.array([70605, 7758, 985, np.nan, np.nan, 77001, 33050, np.nan, np.nan]))


def test_negative_payment_flag():
    n = 4
    df = pd.DataFrame({'reportedZipcode': ['77002'] * n, 'state': ['TX'] * n, 'yearOfLoss': [2017] * n, 'dateOfLoss': ['2017-08-27'] * n,
                       'communityRatingSystemDiscount': [5] * n, 'policyCount': [1] * n, 'amountPaidOnBuildingClaim': [-100., 100., 0., np.nan],
                       'amountPaidOnContentsClaim': [50., -20., 0., 30.], 'totalBuildingInsuranceCoverage': [1000] * n, 'totalContentsInsuranceCoverage': [0] * n})
    s = nfip.hahn_selection(df)
    assert s['negative_payment'].tolist() == [True, True, False, False]
    np.testing.assert_allclose(s['paid'].values, [150., 120., 0., 30.])      # absolute values, as Hahn
    assert s['kept'].tolist() == [True, True, False, True]


def test_fully_recovered():
    df = pd.DataFrame({'amountPaidOnBuildingClaim': [0., 100., 100., 0., -50.], 'amountPaidOnContentsClaim': [2500., 0., 0., 0., np.nan],
                       'netBuildingPaymentAmount': [0., 100., 60., 0., 0.], 'netContentsPaymentAmount': [0., 0., 0., 0., 0.]})
    assert nfip.fully_recovered(df).tolist() == [True, False, False, False, False]


def test_net_paid():
    df = pd.DataFrame({'netBuildingPaymentAmount': [100., np.nan, 0.004, -50.], 'netContentsPaymentAmount': [20., 30., 0., np.nan]})
    assert nfip.net_paid(df).tolist() == [120., 30., 0., -50.]
