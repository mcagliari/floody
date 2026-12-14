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
