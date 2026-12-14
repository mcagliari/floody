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


# monitor read and rule (workspace docs/drafts/monitor_set_design.md §4) on toy trial tables, in order of completion
def _trials(value, monitor, seen=None, number=None):
    n = len(value)
    return pd.DataFrame({'number': np.arange(n) if number is None else np.asarray(number),
                         'value': np.asarray(value, float),
                         'datetime_complete': pd.date_range('2026-12-11', periods=n, freq='min'),
                         'user_attrs_monitor_loss': np.asarray(monitor, float),
                         'user_attrs_seen_loss': 0.5 * np.arange(n) if seen is None else np.asarray(seen, float)})


def test_monitor_read_top_worst_on_monitor():
    from floody.floody import monitor_read
    v = np.arange(20.)
    r = monitor_read(_trials(v, -v))
    assert r['top'] == [0, 1, 2, 3, 4]
    assert r['q'] < 0.001 and r['rho'] == -1 and r['overlap'] == 0 and r['rho_seen'] == -1


def test_monitor_read_top_best_on_monitor():
    from floody.floody import monitor_read
    v = np.arange(20.)
    r = monitor_read(_trials(v, v, seen=2 * v))
    # every random set is >= the top, the one equal to it included
    assert r['q'] == 1 and r['rho'] == 1 and r['overlap'] == 5 and r['rho_seen'] == 1
    # gap = -v: the top has the largest gaps; the gap falls with the trial number
    assert r['q_gap'] < 0.001 and r['rho_drift'] == -1


def test_monitor_read_first_n_ties_and_errors():
    from floody.floody import monitor_read
    t = _trials(np.arange(30.)[::-1], np.arange(30.))                       # later trials better
    r = monitor_read(t, n_first=10)
    assert r['n'] == 10 and r['top'] == [5, 6, 7, 8, 9]
    assert r['last_complete'] == t['datetime_complete'].iloc[9]
    # equal objectives across the cut: lowest numbers first (as best_trials), whatever the completion order
    ties = _trials([1, 1, 1, 1, 1, 1, 0], np.arange(7.), number=[3, 1, 0, 2, 5, 4, 6])
    assert monitor_read(ties)['top'] == [0, 1, 2, 3, 6]
    with pytest.raises(ValueError):
        monitor_read(t, n_first=31)
    with pytest.raises(ValueError):
        monitor_read(t, n_first=5)
    for column, bad in (('value', np.inf), ('user_attrs_seen_loss', np.nan)):  # optuna records an infinite objective as COMPLETE
        b = t.copy()
        b.loc[3, column] = bad
        with pytest.raises(ValueError):
            monitor_read(b)


def test_monitor_read_top_is_best_trials(tmp_path):
    import optuna
    from causalflow import study as Study
    from floody.floody import monitor_read
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    st = optuna.create_study(study_name='s', storage=Study.storage(str(tmp_path), 's'))
    rng = np.random.default_rng(1)
    for k in range(12):
        t = st.ask()
        t.set_user_attr('monitor_loss', float(rng.normal()))
        t.set_user_attr('seen_loss', float(rng.normal()))
        if k == 4:
            st.tell(t, state=optuna.trial.TrialState.FAIL)
        else:
            st.tell(t, float(rng.normal()))
    r = monitor_read(Study.trials(str(tmp_path), 's'))
    assert r['n'] == 11
    assert r['top'] == sorted(Study.best_trials(str(tmp_path), 's', n=5))


def test_monitor_rule():
    from floody.floody import monitor_rule

    def arms(treated, control):
        return {'treated': dict(zip(('q', 'rho'), treated)), 'control': dict(zip(('q', 'rho'), control))}
    assert monitor_rule(arms((0.0499, 1.), (1., 1.))) == 'Exploit'
    assert monitor_rule(arms((0.05, 0.), (0.05, 0.))) == 'Ambiguous'
    assert monitor_rule(arms((0.5, 0.5), (0.5, 0.5))) == 'None'
    assert monitor_rule(arms((0.5, 0.5), (0.5, 0.4999))) == 'Ambiguous'
    assert monitor_rule(arms((0.4999, 0.9), (0.9, 0.9))) == 'Ambiguous'
    with pytest.raises(ValueError):
        monitor_rule({'control': {'q': 0.9, 'rho': 0.9}})


class _GaussNet:
    ''' fake sbi density estimator: y ~ N(mu = x[:, 0], sd) in log10 dollars; `loss` = -log density per row, as sbi's '''
    def __init__(self, sd):
        self.sd = sd

    def eval(self):
        return self

    def loss(self, y, x):
        z = (y[:, 0] - x[:, 0]) / self.sd
        return 0.5 * z ** 2 + np.log(self.sd) + 0.5 * np.log(2 * np.pi)


class _GaussFlow:
    def __init__(self, sd):
        self.posterior_estimator = _GaussNet(sd)


def test_grid_mean_dollars_gaussian():
    from floody.floody import grid_mean_dollars
    # mean of 10^y for y ~ N(mu, sd): exp(mu ln10 + (sd ln10)^2 / 2); the range [0, 6.5] cuts < 1e-9 of the mass here
    mu = np.array([2.0, 3.0, 4.5])
    sd = 0.3
    X = np.column_stack([mu, np.zeros(3)])
    got = grid_mean_dollars(_GaussFlow(sd), X, [[0.], [6.5]], step=0.005, chunk=2)
    want = np.exp(mu * np.log(10) + (sd * np.log(10)) ** 2 / 2)
    assert np.allclose(got, want, rtol=1e-4)
