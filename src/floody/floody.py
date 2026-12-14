'''

module for main calculations: flood losses and CRS savings from trained flows

Models are loaded once (`load_models`) from the Optuna studies written by `bin/causalflow/train_causalflow.py` (layout:
`causalflow.study`) and passed to `flood_loss` / `flood_saving`.
'''
import numpy as np
import warnings

from causalflow import causalflow
from causalflow import support as Support

# keys of the setup that `train_causalflow.py` records in every study (study attributes) and that all studies combined into one
# prediction must share: same compiled file, same split; flow studies also share `outcome_range`
SHARED_SETUP = ('data', 'data_sha256', 'split_by', 'split_seed', 'val_fraction', 'test_fraction')


def study_setups(study_dir, studies):
    ''' recorded setup of each study, checked for consistency.

    args:
        study_dir: directory of the studies
        studies: {(model, arm): study name}, model 'flow' | 'support', arm 'control' | 'treated'

    returns:
        {(model, arm): setup dict}. Raises ValueError if a study's recorded model / arm differ from its key, if the studies differ
        in `SHARED_SETUP`, or if the flow studies differ in `outcome_range`.
    '''
    import optuna
    from causalflow import study as Study

    setups = {}
    for (model, arm), name in studies.items():
        s = optuna.load_study(study_name=name, storage=Study.storage(study_dir, name)).user_attrs
        if s.get('model') != model or s.get('sample') != arm:
            raise ValueError(f'{name}: recorded model {s.get("model")}, sample {s.get("sample")}; expected {model}, {arm}')
        setups[(model, arm)] = s
    first = next(iter(setups.values()))
    for key, s in setups.items():
        diff = [k for k in SHARED_SETUP if s[k] != first[k]]
        if diff:
            raise ValueError(f'{studies[key]} differs from {next(iter(studies.values()))} in {diff}')
    ranges = {str(s['outcome_range']) for (model, _), s in setups.items() if model == 'flow'}
    if len(ranges) > 1:
        raise ValueError(f'flow studies differ in outcome_range: {ranges}')
    return setups


# reading the monitor of the flow studies (`monitor_loss`, `seen_loss` logged per trial by `train_causalflow.py`): criterion agreed
# with the user 2026-12-10, not to be re-cut (workspace docs/drafts/monitor_set_design.md §4)
MONITOR_TOP = 5             # Optuna's top 5 by objective = the ensemble `load_models` loads (n_ensemble=5)
MONITOR_SETS = 10000        # random sets of MONITOR_TOP completed trials
MONITOR_Q_EXPLOIT = 0.05    # Exploit if q < this in either arm
MONITOR_Q_NONE = 0.5        # None if q >= this and rho >= MONITOR_RHO_NONE in both arms
MONITOR_RHO_NONE = 0.5


def monitor_read(trials, n_first=None, n_top=MONITOR_TOP, n_sets=MONITOR_SETS, seed=0):
    ''' the monitor of one flow study (one arm), read as agreed (workspace docs/drafts/monitor_set_design.md §4).

    args:
        trials: the study's completed trials in order of completion, as `causalflow.study.trials` returns them (columns `number`,
            `value`, `datetime_complete`, `user_attrs_monitor_loss`, `user_attrs_seen_loss`)
        n_first: read the first n_first completed trials only (None = all), e.g. 100 for the read at ~100 trials: the read can be
            repeated from the final journal

    returns:
        dict: `n` trials read and `last_complete` (completion time of the last one); `top` = numbers of the n_top trials with the
        lowest objective among them (= `causalflow.study.best_trials` on the same trials); deciding: `q` = share of n_sets random
        sets of n_top trials (numpy `default_rng(seed)`) whose mean monitor_loss is >= the top's, `rho` = Spearman correlation of
        objective and monitor_loss; reported only: `q_gap` (the same share for the gap monitor_loss - seen_loss, same sets),
        `overlap` (top trials also among the n_top with the lowest monitor_loss), `rho_drift` (Spearman, gap vs trial number),
        `rho_seen` (Spearman, seen_loss vs monitor_loss: the monitor rows are part of the objective's rows, which pushes `rho` and
        `q` toward None; seen and monitor rows share none; user 2026-12-11).
        Raises ValueError with fewer than n_first or than n_top + 1 trials, or if an objective, monitor_loss or seen_loss is
        missing or not finite (optuna records an infinite objective as COMPLETE).
    '''
    from scipy.stats import spearmanr

    t = trials if n_first is None else trials.iloc[:n_first]
    n = len(t)
    if n_first is not None and n < n_first:
        raise ValueError(f'{n} completed trials, {n_first} requested')
    if n <= n_top:
        raise ValueError(f'{n} completed trials: the read needs more than {n_top}')
    value = t['value'].to_numpy(float)
    monitor = t['user_attrs_monitor_loss'].to_numpy(float)
    seen = t['user_attrs_seen_loss'].to_numpy(float)
    gap = monitor - seen
    number = t['number'].to_numpy()
    bad = ~(np.isfinite(value) & np.isfinite(gap))
    if bad.any():
        raise ValueError(f'trials {list(number[bad])}: objective, monitor_loss or seen_loss missing or not finite')

    # top by objective, ties by number (as best_trials); positions sorted, so a random set equal to the top gives the same mean
    top = np.sort(np.lexsort((number, value))[:n_top])
    rng = np.random.default_rng(seed)
    sets = np.sort([rng.choice(n, n_top, replace=False) for _ in range(n_sets)], axis=1)
    by_monitor = np.lexsort((number, monitor))[:n_top]
    return {'n': n,
            'last_complete': t['datetime_complete'].iloc[-1],
            'top': sorted(number[top].tolist()),
            'q': float(np.mean(monitor[sets].mean(axis=1) >= monitor[top].mean())),
            'rho': float(spearmanr(value, monitor).statistic),
            'q_gap': float(np.mean(gap[sets].mean(axis=1) >= gap[top].mean())),
            'overlap': len(set(top) & set(by_monitor)),
            'rho_drift': float(spearmanr(gap, number).statistic),
            'rho_seen': float(spearmanr(seen, monitor).statistic)}


def monitor_rule(reads):
    ''' verdict of the agreed rule (workspace docs/drafts/monitor_set_design.md §4) from `monitor_read` of both arms,
    reads = {'treated': read, 'control': read}: 'Exploit' if q < MONITOR_Q_EXPLOIT in either arm; 'None' if q >= MONITOR_Q_NONE and
    rho >= MONITOR_RHO_NONE in both arms; 'Ambiguous' otherwise. Raises ValueError for another set of arms.
    '''
    if set(reads) != {'treated', 'control'}:
        raise ValueError(f'the rule reads both arms, got {sorted(reads)}')
    if any(r['q'] < MONITOR_Q_EXPLOIT for r in reads.values()):
        return 'Exploit'
    if all(r['q'] >= MONITOR_Q_NONE and r['rho'] >= MONITOR_RHO_NONE for r in reads.values()):
        return 'None'
    return 'Ambiguous'


def study_rows(study_dir, study, model, arm, part='val'):
    ''' the rows of one arm that a study's setup defines, rebuilt from the setup (data file, split), with its checks.

    args:
        part: 'train' | 'val' | 'test'

    returns:
        dict: `setup` (the study's attributes), `Y`, `X`, `index` (rows of the compiled file), `month` (`event` group per row),
        `monitor` (bool per row: zipcode not in the arm's training rows, as `train_causalflow.py` defines its monitor rows).
        Raises ValueError if the data file's sha256 or the training-row count differ from the setup's, or, for the validation rows
        of a flow study, the monitor-row count.
    '''
    from floody import data as D
    from floody.prism import sha256_file
    from causalflow.split import unseen

    setup = study_setups(study_dir, {(model, arm): study})[(model, arm)]
    fema = D.FEMA(setup['data'])
    if sha256_file(fema.path) != setup['data_sha256']:
        raise ValueError(f'{fema.path}: sha256 differs from the one recorded in {study}')
    parts = fema.prepare(split_by=setup['split_by'], val_fraction=setup['val_fraction'],
                         test_fraction=setup['test_fraction'], seed=setup['split_seed'])
    if len(parts['train'][arm][0]) != setup['n_train']:
        raise ValueError(f'{len(parts["train"][arm][0])} training rows, {study} recorded {setup["n_train"]}')
    Y, X, index = parts[part][arm]
    monitor = unseen(fema.groups('zipcode'), parts['train'][arm][2], index)
    if part == 'val' and setup.get('n_monitor') is not None and monitor.sum() != setup['n_monitor']:
        raise ValueError(f'{monitor.sum()} monitor rows, {study} recorded {setup["n_monitor"]}')
    return {'setup': setup, 'Y': Y, 'X': X, 'index': index, 'month': fema.groups('event')[index], 'monitor': monitor}


def grid_mean_dollars(flow, X, outcome_range, step=0.005, chunk=200, cflow=None):
    ''' mean loss in dollars, E[10^y | x], per row of X under one outcome flow: its density of y = log10 loss on a grid over
    `outcome_range` (1-D), normalised on the range (sbi keeps only samples inside it), trapezoid rule. No sampling error; grid
    error checked in workspace notebook 36 (step 0.005 vs 0.00125: 5e-7 relative).

    args:
        cflow: object whose `validation_loss(flow, Y, X, batch_size, per_row=True)` gives -log q(y | x) (default: a CPU
            `CausalFlowA`)
    '''
    if cflow is None:
        cflow = causalflow.CausalFlowA(device='cpu')
    lo, hi = float(np.ravel(outcome_range[0])[0]), float(np.ravel(outcome_range[1])[0])
    grid = np.linspace(lo, hi, int(round((hi - lo) / step)) + 1)
    means = np.empty(len(X))
    for i in range(0, len(X), chunk):
        x = X[i:i + chunk]
        nll = cflow.validation_loss(flow, np.tile(grid, len(x)), np.repeat(x, len(grid), axis=0), batch_size=100000,
                                    per_row=True)
        logp = -nll.reshape(len(x), len(grid))
        # scaled per row before exp (the scale cancels in the ratio)
        w = np.exp(logp - logp.max(axis=1, keepdims=True))
        means[i:i + chunk] = np.trapezoid(w * 10 ** grid, grid, axis=1) / np.trapezoid(w, grid, axis=1)
    return means


def compare_top(study_dir, study, rows, n_first=100, n_ensemble=5, step=0.005):
    ''' how much the answer moves if a flow search stops early: ensemble of the n_ensemble best of the first n_first completed
    trials ('early') vs of all completed trials ('all'), equal weights as `predict` (criterion agreed 2026-12-11, workspace
    notebook 36 "Top 5 at 100 trials vs at 426").

    args:
        rows: `study_rows` of the study (the rows to compare on)

    returns:
        dict: `top` {'early', 'all'}: trial numbers; `flows` {number: flow}; `rows`: DataFrame, one row per row of `rows`, with
        `mean_early` / `mean_all` (ensemble mean loss in dollars, `grid_mean_dollars` averaged over members), `member_sd_all`
        (SD of the 'all' members' means, ddof 1, as `predict`'s member spread), `r` = |mean_early - mean_all| / member_sd_all,
        `nll_early` / `nll_all` (loss of the equal-weight mixture at the observed y), and `mean_trial<n>` per flow.
        Raises ValueError if the top of all trials differs from `causalflow.study.best_trials` (the ensemble `load_models` loads).
    '''
    import pandas as pd
    from scipy.special import logsumexp
    from causalflow import study as Study

    trials = Study.trials(study_dir, study)
    top = {'early': monitor_read(trials, n_first=n_first, n_top=n_ensemble)['top'],
           'all': monitor_read(trials, n_top=n_ensemble)['top']}
    if sorted(top['all']) != sorted(Study.best_trials(study_dir, study, n=n_ensemble)):
        raise ValueError(f'{study}: top {n_ensemble} of all trials differs from best_trials')
    cflow = causalflow.CausalFlowA(device='cpu')
    flows = {n: cflow._torch_load_flow(Study.trial_file(study_dir, study, n)) for n in sorted(set(top['early']) | set(top['all']))}

    Y, X, outcome_range = rows['Y'], rows['X'], rows['setup']['outcome_range']
    member_mean = {n: grid_mean_dollars(f, X, outcome_range, step=step, cflow=cflow) for n, f in flows.items()}
    member_nll = {n: cflow.validation_loss(f, Y, X, per_row=True) for n, f in flows.items()}
    ens_mean = {k: np.mean([member_mean[n] for n in top[k]], axis=0) for k in top}
    ens_nll = {k: -(logsumexp(-np.array([member_nll[n] for n in top[k]]), axis=0) - np.log(len(top[k]))) for k in top}
    member_sd = np.std([member_mean[n] for n in top['all']], axis=0, ddof=1)

    table = pd.DataFrame({'row_index': rows['index'], 'month': rows['month'], 'monitor': rows['monitor'], 'y': Y,
                          'mean_early': ens_mean['early'], 'mean_all': ens_mean['all'], 'member_sd_all': member_sd,
                          'r': np.abs(ens_mean['early'] - ens_mean['all']) / member_sd,
                          'nll_early': ens_nll['early'], 'nll_all': ens_nll['all']})
    for n in flows:
        table[f'mean_trial{n}'] = member_mean[n]
    return {'top': top, 'flows': flows, 'rows': table}


def load_models(study_dir, flows, supports, n_ensemble=5, device=None):
    ''' load the trained flows and support flows once, for `flood_loss` / `flood_saving`.

    args:
        study_dir: directory of the studies (`train_causalflow.py -d`)
        flows: {arm: study name} of the outcome flows ('control' needed by `flood_loss`, both by `flood_saving`)
        supports: {arm: study name} of the support flows, same arms as `flows`

    kwargs:
        n_ensemble: best trials per flow study (the ensemble); a support flow is the best trial of its study
        device: torch device (default: cuda if available)

    returns:
        `causalflow.CausalFlowA` with `flow_<arm>` and `support_<arm>` set for the arms given, and `setups` (the studies'
        recorded setup, from `study_setups`, which also checks them).
    '''
    if set(flows) != set(supports):
        raise ValueError(f'flows for {sorted(flows)}, supports for {sorted(supports)}: give both for the same arms')
    studies = {**{('flow', arm): name for arm, name in flows.items()},
               **{('support', arm): name for arm, name in supports.items()}}
    setups = study_setups(study_dir, studies)

    models = causalflow.CausalFlowA(device=device)
    for arm in flows:
        setattr(models, f'flow_{arm}', models._load_flows_optuna(flows[arm], study_dir, n_ensemble=n_ensemble))
        sup = Support.Support(device=models.device)
        sup.load_optuna(supports[arm], study_dir)
        setattr(models, f'support_{arm}', sup)
    models.setups = setups
    return models


def covariates(mon_rain, flood_risk100, income, population, rent_frac, edu_frac, white_frac):
    ''' covariate vector in the order and scale the flows were trained on ('mean_monthly_rainfall', 'flood_risk100',
    log10 'median_household_income', log10 'population', 'renter_fraction', 'educated_fraction', 'white_fraction') '''
    return np.array([mon_rain, flood_risk100, np.log10(income), np.log10(population), rent_frac, edu_frac, white_frac],
                    dtype=np.float32)


def flood_loss(models, mon_rain, flood_risk100, income, population, rent_frac, edu_frac, white_frac,
        Nsample=10000, support_threshold=0.95):
    """ flood loss samples (dollars per claimed policy) at one covariate vector, from the control flows: the loss without
    CRS. `models` from `load_models` (control arm needed). Warns if X is outside the control support.
    """
    X = covariates(mon_rain, flood_risk100, income, population, rent_frac, edu_frac, white_frac)
    if models.flow_control is None or models.support_control is None:
        raise ValueError('flood_loss needs the control flows and support (load_models)')

    in_support = models.support_control.check_support(X, Nsample=Nsample, threshold=support_threshold)[0]
    if not in_support: warnings.warn("X is out of support")

    return 10**models._sample(models.flow_control, X, Nsample=Nsample)


def flood_saving(models, mon_rain, flood_risk100, income, population, rent_frac, edu_frac, white_frac,
        Nsample=10000, Nsupport=10000, support_threshold=0.95):
    """ CATE (dollars per claimed policy, treated - control) at one covariate vector: `CausalFlowA.CATE` with both arms'
    flows and supports. `models` from `load_models` (both arms needed). Warns if X is outside either arm's support.
    """
    X = covariates(mon_rain, flood_risk100, income, population, rent_frac, edu_frac, white_frac)
    if models.flow_treated is None or models.support_treated is None:
        raise ValueError('flood_saving needs both arms (load_models)')

    return models.CATE(X, Nsample=Nsample, Nsupport=Nsupport,
            support_threshold=support_threshold, progress_bar=False, transf=lambda x: 10**x)


def covariate_matrix(X):
    ''' (n, 7) float32 array in the flows' order and scale from a table with the raw `FEMA.COVARIATES` (e.g. `data.forecast_X`):
    log10 of `FEMA.LOG10`, as `FEMA.prepare` does for training. '''
    from floody.data import FEMA
    return np.column_stack([np.log10(np.asarray(X[c], dtype=np.float64)) if c in FEMA.LOG10 else np.asarray(X[c], dtype=np.float64)
                            for c in FEMA.COVARIATES]).astype(np.float32)


def _losses(models, flows, x, n, n_repeat):
    ''' losses in dollars (10**Y) drawn from each flow of an ensemble alone at one covariate vector: (members, n_repeat, n) '''
    return np.stack([10**models._sample([f], x, Nsample=n * n_repeat).astype(np.float64).reshape(n_repeat, n) for f in flows])


def _sd(v):
    ''' sample SD (ddof 1); NaN for fewer than 2 values (e.g. a one-member ensemble) '''
    return float(np.std(v, ddof=1)) if len(v) > 1 else np.nan


def predict(models, X, Nsample=10000, n_repeat=11, Nsupport=10000):
    ''' flood loss (control arm: loss without CRS) and CATE of CRS (treated - control), dollars per claimed policy, at many
    covariate vectors. `models` from `load_models` (both arms); `X` a table with the raw `FEMA.COVARIATES` (`data.forecast_X`).

    Estimation per point (user, 2026-12-10): each member m of each arm's ensemble draws n = Nsample / members samples per repeat,
    n_repeat repeats (Hahn's `ncf`: Nsample per repeat over the ensemble, 11 repeats).
    - estimates from all draws pooled: `loss_mean`, `loss_median` (control losses), `cate` = mean treated - mean control;
    - `<stat>_mc_se`: Monte Carlo error = SD over the repeats of the statistic computed per repeat (members pooled) / sqrt(n_repeat);
    - `<stat>_member_sd`: model disagreement = SD of the statistic computed per member from all its draws (loss: over the control
      members; cate: over every treated x control pair of members).
    - `support_pct_<arm>`: `Support.check_support(..., return_support=True)` of that arm, one call for all points (share of the
      support flow's samples more probable than X; no threshold applied here: the cut is decided apart).
    Points with a non-finite covariate (after log10) are not predicted (`predicted` False, outputs NaN).

    returns:
        DataFrame with the index of `X`.
    '''
    import pandas as pd
    if models.flow_treated is None or models.flow_control is None or models.support_treated is None or models.support_control is None:
        raise ValueError('predict needs both arms (load_models)')
    for arm in ('control', 'treated'):
        if Nsample % len(getattr(models, f'flow_{arm}')):
            raise ValueError(f'Nsample {Nsample} not a multiple of the {arm} ensemble size')
    M = covariate_matrix(X)
    ok = np.isfinite(M).all(axis=1)
    cols = ['loss_mean', 'loss_median', 'cate']
    out = pd.DataFrame(np.nan, index=X.index, columns=['support_pct_control', 'support_pct_treated'] + [
        c + s for c in cols for s in ('', '_mc_se', '_member_sd')])
    out.insert(0, 'predicted', ok)
    if not ok.any():
        return out
    for arm in ('control', 'treated'):
        out.loc[ok, f'support_pct_{arm}'] = getattr(models, f'support_{arm}').check_support(M[ok], Nsample=Nsupport,
                                                                                            return_support=True)
    nc, nt = Nsample // len(models.flow_control), Nsample // len(models.flow_treated)
    for i in np.flatnonzero(ok):
        Lc = _losses(models, models.flow_control, M[i], nc, n_repeat)          # (members, repeats, n)
        Lt = _losses(models, models.flow_treated, M[i], nt, n_repeat)
        per_rep_c = Lc.transpose(1, 0, 2).reshape(n_repeat, -1)                # members pooled per repeat
        per_rep_t = Lt.transpose(1, 0, 2).reshape(n_repeat, -1)
        mem_c, mem_t = Lc.reshape(len(Lc), -1), Lt.reshape(len(Lt), -1)        # repeats pooled per member
        rep = {'loss_mean': per_rep_c.mean(1), 'loss_median': np.median(per_rep_c, axis=1),
               'cate': per_rep_t.mean(1) - per_rep_c.mean(1)}
        mem = {'loss_mean': mem_c.mean(1), 'loss_median': np.median(mem_c, axis=1),
               'cate': (mem_t.mean(1)[:, None] - mem_c.mean(1)[None, :]).ravel()}
        est = {'loss_mean': Lc.mean(), 'loss_median': np.median(Lc), 'cate': Lt.mean() - Lc.mean()}
        for c in cols:
            out.iloc[i, out.columns.get_loc(c)] = est[c]
            out.iloc[i, out.columns.get_loc(c + '_mc_se')] = _sd(rep[c]) / np.sqrt(n_repeat)
            out.iloc[i, out.columns.get_loc(c + '_member_sd')] = _sd(mem[c])
    return out
