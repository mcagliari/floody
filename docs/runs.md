# Runs of the real searches

One row per run `r<k>` (user, 2026-12-14). Study names: `r<k>.<file>.s<split seed>.{flow,support}.{treated,control}` in
`$FLOODY_DATA/studies/`. `r<k>` is raised on any change of setup, code or input; a study is never resumed across such a change.
Each study also records its own setup (data path and sha256, split, search ranges, patience, library versions: `train_causalflow.py`).
The setup also records the code (commit and sha256 of `git diff HEAD` of floody and causalflow, since 2026-12-14), so a resume
under other code is refused; the commits are copied here too (`git log -1` on LS6 at launch, compared with the local hash). A
`git pull` on LS6 while a chained (`--after`) job of the run is queued makes that job fail at start, even for a doc-only commit.
Training files: `$FLOODY_DATA/build/` (builds and their sha256: `build/README.md`; a file a study used is never replaced, Plan 7a.3).
Test studies (`studies-test/t.*`: file (i), seed 1, flow patience 20) are not runs.

| Run | Launched | Build / file (sha256) | Split | Trials | Patience flow / support | Commits floody / CausalFlow | Changed since the previous run |
|---|---|---|---|---|---|---|---|
| r1 | 2026-12-14 | build 1, (ii) `build/floody.fema.v3.ii.hdf5` (`e2fa395a…c6fb03`) | `event`, seed 2 | 300 per study | 50 / 20 | `cce0290` / `c7a80b3` | first real run |

Notes per run:
- **r1**: settings and the checks behind them in workspace `Plan.md` § 3c, "Before the real searches"; flow ranges `n_hidden`
  32–128, `n_comp` 1–10, `lr` 5e-6–1e-3; support `n_blocks` 2–10, `n_hidden` 32–256, `lr` 5e-6–1e-2 (`SEARCH_SPACE`, recorded in each study).
  Jobs (`ls6.py`, `normal`, 16 workers, `--stop-at` time guard): flow one 4 h job per arm; support three chained 4 h jobs per arm
  (job ids added here at launch).
  Launched 2026-12-14; commits on LS6 = local: floody `cce02901c7770dec4409a598073bc1477ea62c3f`, CausalFlow
  `c7a80b32c9918126348f3cc1dde25f3e57417b12`; file (ii) `sha256sum -c` OK. Job ids (names checked with `squeue`):
  flow treated 3678710, flow control 3678711; support treated 3678714 → 3678715 → 3678716; support control 3678718 → 3678719 →
  3678720 (`--after`, afterany).
  Ended (job logs and journals, read 2026-12-15; times CST):
  - flow treated: 3678710 ended 2026-12-14 17:29 (1.3 h), 315 complete; flow control: 3678711 ended 18:32 (2.3 h), 315 complete.
  - support treated: 314 complete + 1 failed (trial 284, `n_blocks` 9, `n_hidden` 98, `lr` 4.6e-3: sbi's "NaN in validation
    loss", recorded as failed as designed); 300 reached in 3678714 (ended 20:04), 3678715 ran 37 min, 3678716 2.5 min.
  - support control: **227 complete + 3 left RUNNING** (killed at the time limit) after the three jobs, short of 300: complete
    trials per job 96 / 69 / 62 (3678718 and 3678720 cancelled at the time limit, 3678719 ended by the time guard), trial length
    median 34 → 48 → 51 min over the three jobs.
  - **Resume of the support control decided 2026-12-15 (user)**: a fourth job on the same study, same arguments without `--after`;
    LS6 still at the launch commits (no `git pull` since, user; checked 2026-12-15: `git log -1` = `cce0290…` / `c7a80b3…`, both
    working trees clean), so the setup guard accepts it. Job id 3683658, started 2026-12-15 (user), after `sbatch`
    had hung on LS6 earlier that day (TACC ticket; workspace Plan 3c); `sacct` after the start: no other job
    submitted that day (the hung `sbatch` calls submitted nothing). Job 3683658 ended a few trials short of 300 (user,
    2026-12-15; count to be read from the study); fifth job on the same study, job id 3684143, launched 2026-12-15 (user;
    no `git pull` on LS6 between the runs, so still at the launch commits).
    Ends (job logs, CST): 3683658 started 15:42, ended 19:35 by the time guard (exit 0; 289 finished at its end); 3684143 started
    20:35, ended 22:31 (exit 0) at 315 finished. Study copied back by the user (2026-12-16); journal: **315 complete**, 0 failed,
    3 RUNNING (96, 97, 229: killed at the time limits of the first jobs); every complete trial has its `.pt`.
