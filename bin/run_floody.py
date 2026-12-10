#!/bin/python
''' flood loss and CATE of CRS per ZCTA of one city, for one forecast case (climate x scenario of `floody.data.forecast_X`).

Run: `run_floody.py <city> --climate <baseline|ssp245|ssp370|ssp585> --scenario <average|worst> -d <study dir> -o <out dir>`.
`run()` does one case with models already loaded; `run_cities.py` imports it and loops over cases with the models loaded once.
Output: one table per case, `floody.<city>.<climate>.<scenario>.<tag>.hdf5` (astropy Table in HDF5, metadata with the studies'
setup and the estimation settings): one row per ZCTA with the covariates of `forecast_X` (flags, `rain_share`,
`rain_extrapolated`) and the columns of `floody.floody.predict` (support percentiles, losses, CATE, Monte Carlo error, member
spread). No support threshold is applied: the cut is decided apart (floody Plan, "After the training file" §4).
'''
import argparse
import json
import os
import time
import warnings

import numpy as np
import torch
from astropy.table import Table

from floody import data as D
from floody import floody as F
from floody.prism import sha256_file


def add_model_args(parser):
    ''' arguments shared by `run_floody.py` and `run_cities.py`: studies, estimation settings, output '''
    parser.add_argument("-d", "--study-dir", required=True, help="directory of the studies (train_causalflow.py -d)")
    parser.add_argument("--flow-control", default='flow.control', help="study name of the control outcome flows")
    parser.add_argument("--flow-treated", default='flow.treated', help="study name of the treated outcome flows")
    parser.add_argument("--support-control", default='support.control', help="study name of the control support flow")
    parser.add_argument("--support-treated", default='support.treated', help="study name of the treated support flow")
    parser.add_argument("--n-ensemble", type=int, default=5, help="best trials per flow study")
    parser.add_argument("--nsample", type=int, default=10000, help="samples per repeat over the ensemble (per member: / n-ensemble)")
    parser.add_argument("--n-repeat", type=int, default=11, help="repeats (Hahn's ncf), for the Monte Carlo error")
    parser.add_argument("--nsupport", type=int, default=10000, help="support-flow samples for the support percentile")
    parser.add_argument("--acs-release", type=int, default=D.FORECAST_RELEASE, help="ACS 5-year release of the census covariates")
    parser.add_argument("--seed", type=int, default=0, help="torch / numpy seed, set at the start of every case")
    parser.add_argument("-t", "--tag", default='v1', help="tag of the output files")
    parser.add_argument("-o", "--out", required=True, help="output directory")
    return parser


def load_models(args):
    ''' the trained flows and supports of the studies named in `args` (`floody.floody.load_models`, studies checked) '''
    return F.load_models(args.study_dir,
                         flows={'control': args.flow_control, 'treated': args.flow_treated},
                         supports={'control': args.support_control, 'treated': args.support_treated},
                         n_ensemble=args.n_ensemble)


def city_zctas(rain=None):
    ''' {city: ZCTAs} of the forecast rain file (`data.read_forecast_rain`; `CityZipcodes` without its repeats) '''
    rain = D.read_forecast_rain() if rain is None else rain
    c = rain.reset_index()[['city', 'zcta']].drop_duplicates()
    return {city: sorted(g['zcta']) for city, g in c.groupby('city')}


def training_rain(models):
    ''' loss-month rain of all rows of the training file recorded in the studies (both arms), for `rain_extrapolated`; refuses a
    file whose sha256 differs from the recorded one '''
    setup = next(iter(models.setups.values()))                  # all studies share the file (checked by load_models)
    fema = D.FEMA(setup['data'])
    if sha256_file(fema.path) != setup['data_sha256']:
        raise ValueError(f'{fema.path}: sha256 differs from the one recorded in the studies')
    return np.asarray(fema._data['mean_monthly_rainfall'], dtype=np.float64)


def out_path(out_dir, city, climate, scenario, tag):
    return os.path.join(out_dir, f'floody.{city}.{climate}.{scenario}.{tag}.hdf5')


def run(models, X, zctas, city, climate, scenario, out_dir, tag='v1', nsample=10000, n_repeat=11, nsupport=10000, seed=0,
        skip_existing=False, settings=None):
    ''' one case: predictions for the ZCTAs `zctas` of `city` at (climate, scenario) of `X` (`data.forecast_X` output), written
    to `out_path(...)`. An existing file raises FileExistsError, or is skipped (returns None) with `skip_existing`.
    `settings`: extra metadata (e.g. the parsed arguments). Returns the path written.
    '''
    path = out_path(out_dir, city, climate, scenario, tag)
    if os.path.exists(path):
        if skip_existing:
            return None
        raise FileExistsError(path)
    torch.manual_seed(seed)
    np.random.seed(seed)
    Xc = X.xs((climate, scenario), level=('climate', 'scenario')).reindex(zctas)
    pred = F.predict(models, Xc, Nsample=nsample, n_repeat=n_repeat, Nsupport=nsupport)
    tab = Table.from_pandas(Xc.join(pred).reset_index())
    tab.meta.update({
        'city': city, 'climate': climate, 'scenario': scenario, 'tag': tag,
        'nsample': nsample, 'n_repeat': n_repeat, 'nsupport': nsupport, 'seed': seed,
        'periods': json.dumps(X.attrs.get('periods', {})),
        'studies': json.dumps({f'{m}.{a}': s for (m, a), s in models.setups.items()}),
        'settings': json.dumps(settings or {}),
        'torch': str(torch.__version__)})
    os.makedirs(out_dir, exist_ok=True)
    part = path + '.part'                                       # written whole, then renamed: a killed run leaves no file
    with warnings.catch_warnings():
        warnings.filterwarnings('ignore', message='table path was not set')
        tab.write(part, path='__astropy_table__', serialize_meta=True, overwrite=True, format='hdf5')
    os.replace(part, path)
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument("city", type=str, help="city (keys of the forecast rain file)")
    parser.add_argument("--climate", required=True, choices=D.FORECAST_CLIMATES)
    parser.add_argument("--scenario", required=True, choices=D.FORECAST_SCENARIOS)
    parser.add_argument("--overwrite", action="store_true", help="replace an existing output file")
    args = add_model_args(parser).parse_args()

    t0 = time.time()
    models = load_models(args)
    zctas = city_zctas()[args.city]
    X = D.forecast_X(zctas, release=args.acs_release, train_rain=training_rain(models))
    path = out_path(args.out, args.city, args.climate, args.scenario, args.tag)
    if args.overwrite and os.path.exists(path):
        os.remove(path)
    path = run(models, X, zctas, args.city, args.climate, args.scenario, args.out, tag=args.tag, nsample=args.nsample,
               n_repeat=args.n_repeat, nsupport=args.nsupport, seed=args.seed, settings=vars(args))
    print(f'{path} ({len(zctas)} ZCTAs, {time.time() - t0:.0f} s)')
