''' tests for floody.floody.predict with fake flows (no trained model, no file) '''
import numpy as np
import pandas as pd
import pytest
import torch

from floody.data import FEMA


class _Flow:
    ''' fake sbi posterior: log10 Y = value (+ noise with sd `noise`), whatever x '''
    def __init__(self, value, noise=0.0):
        self.value, self.noise = value, noise

    def sample(self, shape, x=None, show_progress_bars=False):
        return self.value + self.noise * torch.randn(shape[0], 1)


class _Support:
    ''' fake support: percentile = 0.1 * row number '''
    def check_support(self, X, Nsample=10000, return_support=False):
        assert return_support
        return 0.1 * np.arange(len(X))


def _models(control, treated):
    from causalflow.causalflow import CausalFlowA
    m = CausalFlowA(device='cpu')
    m.flow_control, m.flow_treated = control, treated
    m.support_control, m.support_treated = _Support(), _Support()
    return m


def _X(n=3):
    X = pd.DataFrame({c: [10.0] * n for c in FEMA.COVARIATES}, index=pd.Index(['%05d' % i for i in range(n)], name='zcta'))
    X.loc['00001', 'median_household_income'] = np.nan                       # not predicted
    return X


def test_covariate_matrix():
    from floody.floody import covariate_matrix
    M = covariate_matrix(_X())
    assert M.dtype == np.float32 and M.shape == (3, 7)
    assert M[0, FEMA.COVARIATES.index('population')] == 1.0 and M[0, 0] == 10.0   # log10 only on FEMA.LOG10
    assert np.isnan(M[1, FEMA.COVARIATES.index('median_household_income')])


def test_predict_constant_members():
    from floody.floody import predict
    # control members: losses 10 and 100; treated members: 10 and 1000 (no noise)
    p = predict(_models([_Flow(1.0), _Flow(2.0)], [_Flow(1.0), _Flow(3.0)]), _X(), Nsample=10, n_repeat=3, Nsupport=5)
    assert p['predicted'].tolist() == [True, False, True]
    r = p.loc['00000']
    assert r['loss_mean'] == pytest.approx(55.0) and r['loss_median'] == pytest.approx(55.0)     # half 10, half 100
    assert r['cate'] == pytest.approx(505.0 - 55.0)
    assert r['loss_mean_mc_se'] == 0 and r['cate_mc_se'] == 0                  # every repeat the same
    assert r['loss_mean_member_sd'] == pytest.approx(np.std([10.0, 100.0], ddof=1))
    assert r['loss_median_member_sd'] == pytest.approx(np.std([10.0, 100.0], ddof=1))
    assert r['cate_member_sd'] == pytest.approx(np.std([0.0, -90.0, 990.0, 900.0], ddof=1))   # all 2 x 2 member pairs
    assert p['support_pct_control'].tolist()[0] == 0.0 and p['support_pct_control'].tolist()[2] == pytest.approx(0.1)
    assert p.loc['00001'].drop('predicted').isna().all()
    with pytest.raises(ValueError):                                           # Nsample not a multiple of the ensemble size
        predict(_models([_Flow(1.0), _Flow(2.0)], [_Flow(1.0)]), _X(), Nsample=11)


def test_predict_mc_error():
    from floody.floody import predict
    torch.manual_seed(0)
    flows = [_Flow(2.0, noise=0.1)]
    p = predict(_models(flows, flows), _X(1), Nsample=2000, n_repeat=20)
    L = 10**(2.0 + 0.1 * np.random.default_rng(0).standard_normal(10**6))
    expected = L.std() / np.sqrt(2000 * 20)                                   # SE of the mean of all draws
    assert 0.5 * expected < p.loc['00000', 'loss_mean_mc_se'] < 1.5 * expected
    assert np.isnan(p.loc['00000', 'loss_mean_member_sd'])                    # one member: no spread
