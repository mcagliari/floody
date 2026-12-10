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
