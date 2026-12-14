#!/usr/bin/env python
''' Optuna hyper-parameter search for the outcome flow q(Y|X) (`flow`) or the
support flow p(X) (`support`) of one treatment arm.

The objective is the loss on an external validation set, split from the
training data by `--split-by` (random rows, zipcode or event); the flows'
internal early-stopping split stays random. Study files: `causalflow.study`.

Outcome flows also log, per trial, the loss on the validation rows whose
zipcode has no row in the arm's training rows (`monitor_loss`, a place new to
the flow) and on the others (`seen_loss`), with their standard errors: a
monitor read after the search, never the objective (workspace
docs/drafts/monitor_set_design.md, option B, user 2026-12-10).

example:
    python train_causalflow.py flow control flow.control.zipcode -d $SCRATCH/floody/flow --split-by zipcode \
        --data build/floody.fema.v3.i.hdf5
'''
import argparse
import hashlib
import os
import subprocess
import time
from importlib.metadata import version

import numpy as np
import torch
import optuna
from floody import data as D
from floody.prism import sha256_file
from causalflow import causalflow
from causalflow import support as Support
from causalflow import study as Study
from causalflow.split import unseen

# log10 claim range (user, 2026-12-09): upper above the NFIP limit of 1,000,000 per insured unit x the largest factor to 2024
# dollars (log10 6.2226, workspace notebook 34 §15c); sbi trains on every row but rejects samples outside the box
OUTCOME_RANGE = [[0.], [6.5]]
# search ranges, recorded in the study setup: optuna accepts a changed low / high for a parameter name without a word (it refuses
# only another kind, log flag or categorical choices; optuna 4.8 `check_distribution_compatibility`), so the setup check is
# what refuses a resume with other ranges (user, 2026-12-14). Until 2026-12-11: flow n_comp 1-5; support n_blocks 2-5, n_hidden
# 32-128, lr up to 1e-3 (widened by the user as the best trials sat at or near the tops)
SEARCH_SPACE = {
    'flow': {'n_hidden': {'low': 32, 'high': 128, 'log': True},
             'n_comp': {'low': 1, 'high': 10, 'log': False},
             'lr': {'low': 5e-6, 'high': 1e-3, 'log': True}},
    'support': {'n_blocks': {'low': 2, 'high': 10, 'log': False},
                'n_hidden': {'low': 32, 'high': 256, 'log': True},
                'lr': {'low': 5e-6, 'high': 1e-2, 'log': True}}}
# early-stopping patience in epochs: flow 50 (user, 2026-12-14: its internal loss is noisy; 20 before, sbi's default), passed to
# sbi's `train`; the support's is fixed at 20 inside `causalflow.support` (not a setting)
PATIENCE = {'flow': 50, 'support': None}


def code_version(module):
    ''' the code a worker runs, for the study setup (user, 2026-12-14): commit of the git repository holding `module` and sha256 of
    `git diff HEAD` (uncommitted changes to tracked files; None if there are none), so a resume under other code is refused. Untracked
    files are not covered. None for both if the module is not in a git checkout (e.g. a non-editable install).
    '''
    where = os.path.dirname(os.path.abspath(module.__file__))
    try:
        commit = subprocess.run(['git', '-C', where, 'rev-parse', 'HEAD'], capture_output=True, text=True, check=True).stdout.strip()
        diff = subprocess.run(['git', '-C', where, 'diff', 'HEAD'], capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return {'commit': None, 'diff_sha256': None}
    return {'commit': commit, 'diff_sha256': hashlib.sha256(diff).hexdigest() if diff else None}


def suggest(trial, space):
    ''' one value per hyperparameter of `space` (SEARCH_SPACE entry): integers if both bounds are int, else floats '''
    values = {}
    for name, r in space.items():
        if isinstance(r['low'], int) and isinstance(r['high'], int):
            values[name] = trial.suggest_int(name, r['low'], r['high'], log=r['log'])
        else:
            values[name] = trial.suggest_float(name, r['low'], r['high'], log=r['log'])
    return values


# --stop-at (user, 2026-12-14): a worker does not start a trial when less time is left before the job's end than the GUARD_QUANTILE
# of the study's complete trial lengths, so a job ends with (almost) no trial killed and left RUNNING (TPE's constant_liar treats
# RUNNING trials as bad points forever). It saves no allocation (the node is charged until its last worker ends): a stopped worker
# idles at most one such length. Below GUARD_MIN_COMPLETE complete trials the quantile is not trusted and workers always start.
GUARD_QUANTILE = 0.9
GUARD_MIN_COMPLETE = 10


def trial_length(study):
    ''' GUARD_QUANTILE of the complete trials' lengths (s), or None below GUARD_MIN_COMPLETE complete trials '''
    done = study.get_trials(deepcopy=False, states=(optuna.trial.TrialState.COMPLETE,))
    if len(done) < GUARD_MIN_COMPLETE: return None
    return float(np.quantile([(t.datetime_complete - t.datetime_start).total_seconds() for t in done], GUARD_QUANTILE))


def out_of_time(study, stop_at):
    ''' message if a new trial would likely not finish before `stop_at` (epoch seconds; None = no limit), else None '''
    if stop_at is None: return None
    left = stop_at - time.time()
    length = trial_length(study)
    if left <= 0 or (length is not None and left < length):
        return 'stop: %.0f s left before the job ends, p%i of complete trial lengths %s s' % (
            left, round(100 * GUARD_QUANTILE), 'n/a' if length is None else '%.0f' % length)
    return None


def time_guard(stop_at):
    ''' optuna callback: after each trial, stop this worker if the next one would likely not finish (`out_of_time`) '''
    def callback(study, trial):
        message = out_of_time(study, stop_at)
        if message:
            print(message, flush=True)
            study.stop()
    return callback


def subset_losses(loss, rows):
    ''' mean and standard error of the per-row losses `loss[rows]` (None if too few rows) '''
    n = int(rows.sum())
    mean = float(loss[rows].mean()) if n > 0 else None
    se = float(loss[rows].std(ddof=1) / np.sqrt(n)) if n > 1 else None
    return mean, se


def flow_objective(train, val, device, study_dir, study_name, max_epochs=None, inverse_cdf=False, monitor=None):
    ''' objective for the outcome flow; `made` (sbi 0.25) only uses the number
    of hidden features and of mixture components among its architecture
    arguments, so only those are searched (plus the learning rate).

    monitor: bool per validation row (True = zipcode unseen in the arm's training
        rows); logs `monitor_loss` / `seen_loss` and their `_se`. Not the objective.
    '''
    (Y, X, _), (Y_val, X_val, _) = train, val
    train_kwargs = {'stop_after_epochs': PATIENCE['flow']}
    if max_epochs is not None: train_kwargs['max_num_epochs'] = max_epochs

    def objective(trial):
        p = suggest(trial, SEARCH_SPACE['flow'])

        cflow = causalflow.CausalFlowA(device=device)
        cflow.set_architecture(arch='made', nhidden=p['n_hidden'], num_mixture_components=p['n_comp'])
        flow, internal_loss = cflow._train_flow(Y, X, outcome_range=OUTCOME_RANGE, inverse_cdf=inverse_cdf,
                training_batch_size=50, learning_rate=p['lr'], seed=trial.number, **train_kwargs)

        trial.set_user_attr('internal_loss', float(internal_loss))
        # loss per epoch (training batches, sbi's internal validation rows): the learning curve of the trial
        trial.set_user_attr('training_loss_epochs', cflow.train_history['training_loss'])
        trial.set_user_attr('internal_loss_epochs', cflow.train_history['validation_loss'])
        torch.save(flow, Study.trial_file(study_dir, study_name, trial.number))
        loss = cflow.validation_loss(flow, Y_val, X_val, per_row=True)
        if monitor is not None:
            for name, rows in (('monitor', monitor), ('seen', ~monitor)):
                mean, se = subset_losses(loss, rows)
                trial.set_user_attr(name + '_loss', mean)
                trial.set_user_attr(name + '_loss_se', se)
        return float(loss.mean())
    return objective


def support_objective(train, val, device, study_dir, study_name, max_epochs=None, inverse_cdf=False):
    ''' objective for the support flow (nflows MAF) '''
    (_, X, _), (_, X_val, _) = train, val

    def objective(trial):
        p = suggest(trial, SEARCH_SPACE['support'])

        torch.manual_seed(trial.number)     # weight initialization
        sup = Support.Support(device=device)
        sup.set_architecture(X.shape[1], nhidden=p['n_hidden'], nblock=p['n_blocks'])
        flow, internal_loss = sup._train(X, inverse_cdf=inverse_cdf, batch_size=50, learning_rate=p['lr'],
                num_iter=300 if max_epochs is None else max_epochs, clip_max_norm=1)

        trial.set_user_attr('internal_loss', float(internal_loss))
        # loss per epoch (training batches, the internal 10%): the learning curve of the trial
        trial.set_user_attr('training_loss_epochs', sup.train_history['training_loss'])
        trial.set_user_attr('internal_loss_epochs', sup.train_history['validation_loss'])
        torch.save(flow, Study.trial_file(study_dir, study_name, trial.number))
        return sup.validation_loss(flow, X_val)
    return objective


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("model", choices=['flow', 'support'])
    parser.add_argument("sample", choices=['treated', 'control'])
    parser.add_argument("study", help="optuna study name (new name for every setup)")
    parser.add_argument("-d", "--dir", required=True, help="directory of the studies")
    parser.add_argument("--data", default='floody.fema.compiled.hdf5',
                        help="compiled FEMA file, relative to FLOODY_DATA or absolute (default: Hahn's)")
    # `event` (user, 2026-12-09, workspace Plan 3b): the forecast asks for losses at known places (city ZCTAs) under future rain,
    # so validation holds out storms (calendar months) and keeps places. It scores new storms within the observed rain range, not
    # heavier rain (`rain_extrapolated` flags that), nor drift in time; the other arm's flow meets places it never saw (savings,
    # control losses at CRS zipcodes): hence `monitor_loss`. Another application may need another grouping.
    parser.add_argument("--split-by", default='event', choices=['random', 'zipcode', 'event'])
    parser.add_argument("--split-seed", type=int, default=2)  # chosen 2026-12-14 (S1–S3), workspace notebook 06 §1e, §1h; 1 before
    parser.add_argument("--n-trials", type=int, default=1000,
                        help="trials in the study, all workers together (finished: complete or failed)")
    parser.add_argument("--max-epochs", type=int, default=None, help="cap on training epochs (tests)")
    parser.add_argument("--stop-at", type=float, default=None,
                        help="job end, epoch seconds (ls6.py sets it): no new trial when one would likely not finish before")
    parser.add_argument("--inverse-cdf", action="store_true",
                        help="inverse-CDF transform of the data before training (not implemented yet in causalflow)")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()
    # remove once causalflow implements it: refuse before a study file is written
    if args.inverse_cdf: parser.error('--inverse-cdf is not implemented yet in causalflow')

    device = "cuda:0" if torch.cuda.is_available() else "cpu"
    val_fraction, test_fraction = 0.1, 0.1

    fema = D.FEMA(args.data)
    parts = fema.prepare(split_by=args.split_by, val_fraction=val_fraction,
                         test_fraction=test_fraction, seed=args.split_seed)
    train, val = parts['train'][args.sample], parts['val'][args.sample]
    if args.verbose: print('Ntrain = %i, Nval = %i' % (len(train[0]), len(val[0])))

    if args.model == 'flow':
        monitor = unseen(fema.groups('zipcode'), train[2], val[2])
        objective = flow_objective(train, val, device, args.dir, args.study, max_epochs=args.max_epochs,
                                   inverse_cdf=args.inverse_cdf, monitor=monitor)
    else:
        monitor = None
        objective = support_objective(train, val, device, args.dir, args.study, max_epochs=args.max_epochs,
                                      inverse_cdf=args.inverse_cdf)
    if args.verbose and monitor is not None: print('Nmonitor = %i' % monitor.sum())

    setup = {'model': args.model, 'sample': args.sample, 'data': args.data,
             'data_sha256': sha256_file(fema.path), 'split_by': args.split_by,
             'split_seed': args.split_seed, 'val_fraction': val_fraction,
             'test_fraction': test_fraction, 'n_train': len(train[0]), 'n_val': len(val[0]),
             'monitor': None if monitor is None else 'val rows, zipcode not in the arm training rows',
             'n_monitor': None if monitor is None else int(monitor.sum()),
             'arch': 'sbi made' if args.model == 'flow' else 'nflows MAF',
             'outcome_range': OUTCOME_RANGE if args.model == 'flow' else None,
             'max_epochs': args.max_epochs, 'inverse_cdf': args.inverse_cdf,
             'search_space': SEARCH_SPACE[args.model], 'patience': PATIENCE[args.model],
             'code': {'floody': code_version(D), 'causalflow': code_version(causalflow)},
             'versions': {p: version(p) for p in ('torch', 'sbi', 'nflows', 'optuna')}}

    sampler = optuna.samplers.TPESampler(n_startup_trials=20, constant_liar=True)
    study = optuna.create_study(study_name=args.study, sampler=sampler, direction="minimize",
                                storage=Study.storage(args.dir, args.study), load_if_exists=True)
    # resuming is fine, mixing setups in one study is not. A worker started at the same moment (ls6.py) may find the setup
    # half written: a recorded key with another value, or a key this setup lacks, refuses. A study that already holds trials
    # has its whole setup written (each worker writes it before its first trial), so there a missing key refuses too: studies
    # made before a key existed (e.g. `search_space`, 2026-12-14) cannot be resumed with code that records it. Trials are
    # read before the setup: trials seen now mean the setup was complete before this read.
    has_trials = len(study.get_trials(deepcopy=False)) > 0
    recorded = study.user_attrs
    if any(key not in setup or setup[key] != value for key, value in recorded.items()):
        raise ValueError('study %s exists with a different setup: %s' % (args.study, recorded))
    missing = [key for key in setup if key not in recorded]
    if missing and has_trials:
        raise ValueError('study %s holds trials but its setup lacks %s (made by older code)' % (args.study, missing))
    for key, value in setup.items():
        study.set_user_attr(key, value)

    # --n-trials = trials in the study, all workers together (user, 2026-12-10): finished ones count, complete or failed; a
    # trial killed at the job's time limit stays RUNNING and does not count. Each worker stops after its current trial once the
    # study holds n_trials, so several workers may overshoot by one trial each.
    finished = (optuna.trial.TrialState.COMPLETE, optuna.trial.TrialState.FAIL)
    # --stop-at is a property of the job, not of the study: kept out of the setup.
    n_finished = len(study.get_trials(deepcopy=False, states=finished))
    message = out_of_time(study, args.stop_at)
    if message:
        print(message, flush=True)
    elif n_finished < args.n_trials:
        # a trial that raises ValueError (e.g. NaN validation loss of the support flow) is recorded as failed, with its
        # parameters, and the search goes on (user, 2026-12-10)
        study.optimize(objective, n_trials=args.n_trials - n_finished, catch=(ValueError,),
                       callbacks=[optuna.study.MaxTrialsCallback(args.n_trials, states=finished),
                                  time_guard(args.stop_at)])
    trials = study.get_trials(deepcopy=False)
    failed = [t.number for t in trials if t.state == optuna.trial.TrialState.FAIL]
    n_finished = sum(t.state in finished for t in trials)
    print("  Number of finished trials: %i (failed: %i %s), other states: %i" % (n_finished, len(failed), failed,
                                                                               len(trials) - n_finished))


if __name__ == "__main__":
    main()
