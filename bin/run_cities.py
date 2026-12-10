#!/bin/python
''' flood loss and CATE of CRS for every city x climate x scenario: `run_floody.run` in a loop, models and forecast X loaded once.

Run: `run_cities.py -d <study dir> -o <out dir> [--cities ...] [--climates ...] [--scenarios ...]` (default: all). Cases whose output
file exists are skipped, so a run stopped by a time limit is resumed by running the same command again.
'''
import argparse
import time

from floody import data as D

from run_floody import add_model_args, city_zctas, load_models, run, training_rain   # bin/ is on the path when run as a script


if __name__ == "__main__":
    rain = D.read_forecast_rain()
    cities = city_zctas(rain)
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument("--cities", nargs='+', default=sorted(cities), choices=sorted(cities))
    parser.add_argument("--climates", nargs='+', default=list(D.FORECAST_CLIMATES), choices=D.FORECAST_CLIMATES)
    parser.add_argument("--scenarios", nargs='+', default=list(D.FORECAST_SCENARIOS), choices=D.FORECAST_SCENARIOS)
    args = add_model_args(parser).parse_args()

    t0 = time.time()
    models = load_models(args)
    zctas = sorted(z for c in args.cities for z in cities[c])
    X = D.forecast_X(zctas, release=args.acs_release, rain=rain, train_rain=training_rain(models))
    print(f'models and forecast X loaded ({len(zctas)} ZCTAs, {time.time() - t0:.0f} s)', flush=True)

    for city in args.cities:
        for climate in args.climates:
            for scenario in args.scenarios:
                t = time.time()
                path = run(models, X, cities[city], city, climate, scenario, args.out, tag=args.tag, nsample=args.nsample,
                           n_repeat=args.n_repeat, nsupport=args.nsupport, seed=args.seed, skip_existing=True,
                           settings=vars(args))
                print(f'{city} {climate} {scenario}: ' + (f'{path} ({time.time() - t:.0f} s)' if path else 'exists, skipped'),
                      flush=True)
