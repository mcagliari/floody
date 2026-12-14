#!/usr/bin/env python
''' Submit `train_causalflow.py` Optuna searches to TACC Lonestar6 (SLURM).

One job = one node running N workers on the same journal study: one per GPU on GPU nodes (`nvidia-smi -L` in the job),
CPU_WORKERS on CPU nodes, unless --workers is given; each worker gets cores / N threads (OMP_NUM_THREADS). LS6 charges whole
nodes, so a job never runs a single worker. More nodes on the same study: --array K (K identical jobs). Longer than one job's
time limit: submit again with --after JOBID (starts when that job ends, whatever its exit) or later by hand; a study can be
continued on any partition. --n-trials (passed to train_causalflow.py) counts the trials of the whole study.
Each worker gets --stop-at = job start + --time (2026-12-14): it starts no trial that would likely not finish before the job ends
(p90 of the study's complete trial lengths, train_causalflow.py), so a job ends with (almost) no trial killed.
Train on CPU (`normal`, user 2026-12-11): outcome flows (sbi 0.25.0 `made`) fail on GPU (workspace Plan 3c).

The job script is piped to sbatch (no file kept). One log per job, next to the study files:
    <dir>/<study>/<study>.<jobid>.out          (<arrayid>_<task> with --array)
It starts with this launcher's command line, the node and its GPUs; each worker's lines are prefixed [wN].

Any argument not listed below goes to train_causalflow.py unchanged (--data, --n-trials, --split-by, --max-epochs, -v, ...).

examples (LS6 login node, env cflow active):
    python ls6.py flow treated v3i.flow.treated -d $WORK/CausalFlow-flood-policies/data/floody/studies \
        --partition normal --time 24:00:00 --account AST25023 --data build/floody.fema.v3.i.hdf5 -v
    python ls6.py support control v3i.support.control -d ... --partition normal --time 12:00:00 --array 2 --data ...
    python ls6.py ... --dry-run          # print the job script, submit nothing
'''
import argparse
import os
import re
import shlex
import subprocess
import sys

CONDA_SH = '$HOME/miniconda3/etc/profile.d/conda.sh'   # the user's conda on LS6
ENV = 'cflow'
TRAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'train_causalflow.py')
CPU_WORKERS = 16        # on a 128-core node: 8 threads each
STAGGER = 10            # seconds between worker starts


def seconds(time):
    ''' SLURM wall time [D-]HH:MM:SS → seconds (the only formats accepted here) '''
    m = re.fullmatch(r'(?:(\d+)-)?(\d+):(\d\d):(\d\d)', time)
    if m is None: raise ValueError('--time %r: use HH:MM:SS or D-HH:MM:SS' % time)
    d, h, mi, s = (int(x) if x else 0 for x in m.groups())
    return ((d * 24 + h) * 60 + mi) * 60 + s


def job_script(train_args, log, partition, time, workers=None, array=None, after=None, account=None, launch=''):
    ''' text of the SLURM job script: `train_args` = arguments of train_causalflow.py (list), `log` = output path pattern '''
    head = ['#!/bin/bash',
            '#SBATCH -J %s' % train_args[2],
            '#SBATCH -p %s' % partition,
            '#SBATCH -N 1',
            '#SBATCH -n 1',
            '#SBATCH -t %s' % time,
            '#SBATCH -o %s' % log]
    if account: head.append('#SBATCH -A %s' % account)
    if array: head.append('#SBATCH --array=1-%i' % array)
    if after: head.append('#SBATCH --dependency=afterany:%s' % after)
    body = r'''
# SLURM counts the time limit from the job start: taken first, before the env is loaded
STOP_AT=$(( $(date +%s) + {limit} ))
set -o pipefail
unset PYTHONPATH                     # a module-set PYTHONPATH must not shadow the env
source {conda_sh}
conda activate {env}

cat <<'LAUNCH'
launcher: {launch}
LAUNCH
echo "job $SLURM_JOB_ID${{SLURM_ARRAY_TASK_ID:+ (array task $SLURM_ARRAY_TASK_ID)}} on $(hostname), start $(date -Is)"
echo "FLOODY_DATA=${{FLOODY_DATA:-unset}}"
echo "stop-at $STOP_AT ($(date -Is -d @$STOP_AT)): no trial started that would likely end later"
nvidia-smi -L 2>/dev/null

# arviz 0.23.4 writes its once-a-day warning stamp through a fixed tmp file, so workers importing sbi at the same time race on
# it (FileNotFoundError); written here, before any worker starts, it is already today's date for all of them
ARVIZ_CACHE=${{XDG_CACHE_HOME:-$HOME/.cache}}/arviz
mkdir -p $ARVIZ_CACHE
date +%F > $ARVIZ_CACHE/daily_warning

NGPU=$(nvidia-smi -L 2>/dev/null | grep -c '^GPU')
NW={workers}
if [ -z "$NW" ]; then
    if [ $NGPU -gt 0 ]; then NW=$NGPU; else NW={cpu_workers}; fi
fi
# cores this job may use: GNU nproc obeys a preset OMP_NUM_THREADS / OMP_THREAD_LIMIT, so count without them
NCORE=$(env -u OMP_NUM_THREADS -u OMP_THREAD_LIMIT nproc)
echo "cores $NCORE (nproc --all $(nproc --all), SLURM_CPUS_ON_NODE ${{SLURM_CPUS_ON_NODE:-unset}}, preset OMP_NUM_THREADS ${{OMP_NUM_THREADS:-unset}}, preset OMP_THREAD_LIMIT ${{OMP_THREAD_LIMIT:-unset}})"
# a preset thread limit would cap each worker's OpenMP threads below OMP_NUM_THREADS (user, 2026-12-11)
unset OMP_THREAD_LIMIT
export OMP_NUM_THREADS=$(( NCORE / NW ))
if [ $OMP_NUM_THREADS -lt 1 ]; then export OMP_NUM_THREADS=1; fi
echo "workers $NW, GPUs $NGPU, threads per worker $OMP_NUM_THREADS"

pids=()
for i in $(seq 0 $((NW - 1))); do
    GPU=""
    if [ $NGPU -gt 0 ]; then GPU=$((i % NGPU)); fi
    ( sleep $((i * {stagger}))
      env ${{GPU:+CUDA_VISIBLE_DEVICES=$GPU}} python -u {train} {args} --stop-at $STOP_AT 2>&1 | sed -u "s/^/[w$i] /" ) &
    pids+=($!)
done
status=0
for p in "${{pids[@]}}"; do wait $p || status=1; done
echo "end $(date -Is), exit status $status"
exit $status
'''.format(conda_sh=CONDA_SH, env=ENV, launch=launch, workers='' if workers is None else int(workers),
           cpu_workers=CPU_WORKERS, stagger=STAGGER, limit=seconds(time), train=shlex.quote(TRAIN), args=shlex.join(train_args))
    return '\n'.join(head) + '\n' + body


def submit(script):
    ''' pipe the script to sbatch; returns the job id (TACC prints its login banner on stdout too: keep the id line only) '''
    out = subprocess.run(['sbatch', '--parsable'], input=script, text=True, capture_output=True)
    if out.returncode != 0:
        sys.exit('sbatch failed:\n%s%s' % (out.stdout, out.stderr))
    ids = [line for line in out.stdout.splitlines() if re.match(r'^[0-9]+', line)]
    if not ids:
        sys.exit('no job id in the sbatch output:\n%s' % out.stdout)
    return ids[-1].split(';')[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("model", choices=['flow', 'support'])
    parser.add_argument("sample", choices=['treated', 'control'])
    parser.add_argument("study", help="optuna study name")
    parser.add_argument("-d", "--dir", required=True, help="directory of the studies")
    parser.add_argument("--partition", required=True, help="e.g. gpu-a100, gpu-a100-small, gpu-h100, normal, development")
    parser.add_argument("--time", required=True, help="wall time per job, HH:MM:SS (LS6: at most 48:00:00, 02:00:00 on dev queues)")
    parser.add_argument("--workers", type=int, default=None,
                        help="workers per node (default: one per GPU, or %i without GPU)" % CPU_WORKERS)
    parser.add_argument("--array", type=int, default=None, help="K identical jobs on the same study")
    parser.add_argument("--after", default=None, help="start after this job id ends (afterany)")
    parser.add_argument("--account", default=None, help="allocation (sbatch -A); default: sbatch's own")
    parser.add_argument("--dry-run", action="store_true", help="print the job script, submit nothing")
    args, train_extra = parser.parse_known_args()

    study_dir = os.path.abspath(os.path.expandvars(args.dir))
    train_args = [args.model, args.sample, args.study, '-d', study_dir] + train_extra
    log_dir = os.path.join(study_dir, args.study)
    log = os.path.join(log_dir, args.study + ('.%A_%a.out' if args.array else '.%j.out'))
    launch = shlex.join(['python'] + sys.argv)

    script = job_script(train_args, log, args.partition, args.time, workers=args.workers, array=args.array,
                        after=args.after, account=args.account, launch=launch)
    if args.dry_run:
        print(script)
        return
    os.makedirs(log_dir, exist_ok=True)     # SLURM does not create the log directory
    jobid = submit(script)
    print('submitted job %s; log %s' % (jobid, log.replace('%j', jobid).replace('%A', jobid)))


if __name__ == "__main__":
    main()
