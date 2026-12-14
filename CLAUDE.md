# floody

Flood application of `causalflow`: estimate CRS (FEMA Community Rating System) savings
on flood claims and forecast losses/savings for cities under climate scenarios.
General project rules: `../CLAUDE.md`. Tasks: `Plan.md` (here) and `../Plan.md`.

## Code
- `src/floody/data.py`: loaders for FEMA (compiled), PRISM precipitation, CMIP6
  precipitation forecasts, First Street Foundation flood risk, ACS census, ZCTA
  shapefiles (Hahn's processed files; the loader classes are still used by workspace notebooks 06, 22, 24, 31, 34 to compare with
  them); `get_X()` = Hahn's forecast covariates (superseded, kept for the comparisons of notebooks 03 §2 and 24 §2);
  `CityZipcodes()` hard-codes zipcode lists per city. **`forecast_X(zctas, release=2024, rain, fsf, census, cpi, train_rain)`
  (2026-12-10)**: our forecast covariates, index (climate, scenario, zcta): climate `baseline` (rain PRISM 1991–2020 p50 / p90, FSF
  2022) or an SSP (2052: rain × LOCA2 R, FSF 2052), scenario `average` / `worst`; census from ACS release `release` (2020–24, held
  fixed; user 2026-12-10) in 2024 dollars, through `build.add_fsf` / `build.add_acs` (training file's definitions); columns
  `FEMA.COVARIATES` (not in log10) + flags `FORECAST_FLAGS` (ZCTA kept, value NaN); with `train_rain`, `rain_share` (g = share of
  training rows with rain ≥ the value, `rain_share()`) and `rain_extrapolated` (g < `RAIN_SHARE_MIN` = 1%, user 2026-12-07);
  `attrs['periods']` = source and period per covariate. Rain from `read_forecast_rain()` (`raw-loca2/forecast_inputs_zcta.parquet`).
  Checked against training file (i) in workspace notebook 24 §6 (exact, PASS). Tests in `tests/test_data.py`. `FEMA.prepare(split_by='event', val_fraction,
  test_fraction, seed=2)` (2026-11-20; seed 2 since 2026-12-14, 1 before; skeleton of the single data-prep function): Y/X with
  log10 applied, split once on the full table (`causalflow.split.train_val_test`, groups
  from `FEMA.groups`: `random` | `zipcode` | `event` = year·100 + month) then by arm →
  `{'train'|'val'|'test': {'treated'|'control': (Y, X, row_index)}}`; no one-row-per-ZIPCODE-month assumption (checked
  2026-12-03 for the split by arm: `zipcode`/`event` groups keep both arm rows together; needs `ZIPCODE` castable to int,
  `CRS_TREAT` bool, outcome > 0; raises if any Y or X is not finite, 2026-12-08). `FEMA(file)` (2026-12-08): default Hahn's `floody.fema.compiled.hdf5`; ours
  `FEMA('build/floody.fema.v3.i.hdf5')` (path relative to `FLOODY_DATA` or absolute; resolved in `FEMA.path`); `train_causalflow.py --data` passes it. Rows are per arm (default, 2026-12-04): at most one row per ZIPCODE-month and arm. Old
  `prepare_train_test` kept until its notebook callers move. Test `tests/test_data.py` (2026-12-09, toy table: partition, groups and
  both-arm zipcode-months never across parts, `index` → rows, log10 columns).
- `src/floody/loca2.py` (2026-11-23): general reader for LOCA2 monthly files over HTTP byte ranges
  (classic netCDF): `parse_header`, `RangeReader` (multi-range requests, refuses non-206 / oversized
  responses, pause between requests, certificate verification always on), `box_indices`, `merge_bands`,
  `extract_boxes` (full-width latitude bands → boxes, values as stored). Verified bit-for-bit against an
  independent reader (workspace notebook 09). Server facts: files per run × period (historical 1950–2014;
  SSPs 2015–2044 / 2045–2074 / 2075–2100), monthly variable `pr_tavg` (kg m-2 s-1, missing 1e30), grid
  474 × 944 at 1/16°, lon 0–360, `.md5` only for daily files, certificate chain incomplete (CA bundle with
  the SSL.com intermediate in `raw-loca2/`), 200 ranges per request accepted.
  Also (2026-11-24): `LocalReader` (same interface on a downloaded file), `download_file` (one connection,
  resumable, size check, md5), `save_boxes` (output layout of the pilot). Reading back (2026-11-30):
  `read_boxes` (months, raw values, missing mask, monthly totals in mm with real days), `nearest_valid` (cell per
  point). Job script `bin/loca2/extract_cities.py` (+ `extract_cities.slurm`) for the full extraction on TACC; unit tests `tests/test_loca2.py`.
  Job script behaviour: walks a file list (`url`, `bytes`), skips files whose output exists, downloads one full file
  at a time to `--work-dir`, cuts the boxes, deletes the full file, appends to `extract_log.csv`; stops starting new
  files 15 min before `--time-limit`. Outputs are flat in `--out-dir`, named `<source file>.cities.nc` → historical
  outputs are shared by all SSP lists. Local dry run bit-identical to the pilot (workspace notebook 14 §5).
  The slurm template (LS6 `vm-small`, 2 h) has `-A` as placeholder, conda path to adapt, banner-safe chain commands.
  LS6 facts (2026-11-24): download from the LOCA2 server 14.1 MB/s on a login node, 7.9 MB/s on a compute node;
  writing to `$WORK` much faster than to `$SCRATCH` (user); `vm-small` ≤ 4 running / ≤ 16 submitted jobs per
  user; TACC's `sbatch` prints the login banner to stdout (filter the job id); `vm-small` nodes (`v3xx-xxx`, VMs)
  hide the `lahf_lm` CPU flag, so NumPy built for x86-64-v2 (2.5.5 from conda-forge) fails at import there
  ("built with baseline optimizations (X86_V2)") → env `loca2` pins `numpy<2.4` (2.3.5 tested on `v320-025`,
  2026-11-25); regular compute nodes (`c3xx-xxx`) have the flag. `save_boxes` (h5netcdf) needs `h5py` installed
  explicitly (h5netcdf 1.8 does not pull it in; failed on LS6 2026-11-25). Full runs on `vm-small`
  (downloads + cuts): ssp370 276 files, 247.0 GB in 10.2 h (6.7 MB/s); ssp245 + ssp585 274 files, 188.6 GB in 4.8 h
  (10.8 MB/s) → the rate varies; plan on the slower one.
  Server: ssp245, ssp370, ssp585 only; ensemble composition differs by SSP (notebook 14 §7).
- `src/floody/nfip.py` (2026-11-24, moved from workspace notebooks 10/11/08, counts reproduced): Hahn's selection on raw
  NFIP claims of either version (`V3_TO_V1` renames) — `hahn_selection` (one flag per step: state, paid > 0, coverage
  > 0, notebook-0 zipcode filter; `kept`), `selection_table` (claims left after each step), `zip_filter`. `zip_number`
  (2026-11-30: v3's ZIP+4 → first five digits; snapshot counts unchanged; test `tests/test_nfip.py`). `negative_payment` (2026-12-01) = a payment stored with a minus sign, 107 claims, kept as absolute value (user). `fully_recovered` (2026-12-01, v3 only): paid > 0 but net = 0 (11,411 kept claims, mostly 2005 Katrina payments of $2,500 with recovery = payment; building and contents net are each 0 in all of them, workspace notebook 34 §6c). `net_paid` (2026-12-07): net building + contents, rounded to cents; **`build.claims` keeps net > 0** (user with Hahn, 2026-12-07), so `fully_recovered` is all False in the build. Closed-without-payment codes (`nonPaymentReason*`) do not mark recovered money: on paid coverages net = 0 in 53% building / 85% contents (§6c); a code on an unpaid coverage is the ordinary case (283k claims). Subject to
  change after the step-by-step review with the user (Plan, Next steps 7).
- `src/floody/location.py` (2026-11-24, moved from workspace notebook 08, results reproduced exactly): consistency
  of a claim's zipcode with its coordinates and county — `zcta_points` (2020 ZCTA points, threshold 3 r + 8 km),
  `zcta_county` (ZCTA–county pairs), `far_claims`, `classify_far` (coordinates wrong / zipcode wrong / undecided); `STATE_FIPS` (state abbreviation →
  2-digit FIPS = first two digits of NFIP community numbers and county codes; 2026-11-25). **Location fix (2026-12-02, decided with the user, workspace notebooks 30/33):**
  `bg_zctas`, `bg10_zctas` (2010 reading), `zcta_shapes`, `zcta_gap_m`, `zip_case` → per claim `case` (OK / A not a ZCTA / B ZCTA not the
  block group's / C no code / unknown), `zcta` to use (missing = drop), `zip_assigned`, `zip_mismatch` (B whose ZCTAs do not touch, 0 m),
  `bg_vintage`. `community_shapes` (FEMA community layer, dissolved by number, metres) and `community_reach` (per claim: community polygon
  shares area with the ZCTA; touching = no; missing when not in the layer), 2026-12-03. Paid 2004–2025 claims: OK 1,173,515, B 20,101 (3,172 flagged), A/C assigned 1,653, dropped 1,848, unknown 11,174
  (`notebooks/out/33_zip_case.parquet`). Test `tests/test_location.py`. `far_claims`/`classify_far` not used for the fix.
- `src/floody/crs.py` (2026-11-25): CRS class history per community from the Flood Insurance Manual lists
  (`raw-crs/crs_lists_all.csv`) + Status Book, rules of Plan item 8 — `read_lists`, `read_status_book`,
  `full_list_dates`, `crs_history` (change points + entry date per community), `class_at` (class and flag
  `''`/`unknown`/`gap` per community and date). Test `tests/test_crs.py`. Checks: workspace notebook 18. Rule-8 fixes as constants
  `RULE8_SET_CLASS`, `RULE8_FOLLOW` (2026-12-02, moved from notebook 18).
- `src/floody/build.py` (2026-12-02): build of the training file from raw v3 (scheme: workspace `docs/drafts/build_scheme.md`).
  `read_v3`, `read_inputs` (all from `FLOODY_DATA`), `claims` → (claim table, step counts, drop reasons: the first step that removes each claim, every step since 2026-12-09): window 2004-01-01 …
  2025-12-31, Hahn's selection without zipcode cut, then **net building + contents > 0** (2026-12-07, user with Hahn: −11,491 claims, net = 0 and
  net < 0; `net_positive=False` skips it; the outcome stays paid, not net), dated CRS class (history built inside, rule-8 fixes) + 8d drops, `zip_case`
  + drop without ZCTA; flags `negative_payment`, `fully_recovered`, `multi_unit`, `zip_mismatch`, `crs_flag`, and (step 6, 2026-12-03)
  `community_mismatch` / `community_unmapped` (`location.community_reach` on FEMA's community layer). **Location mismatches are
  flagged, not cut** (user 2026-12-03): `rows` leaves out the claims with a flag in `build.EXCLUDE` (`zip_mismatch`, `community_mismatch`),
  so the rows can be rebuilt with another choice. Run: workspace
  notebook 34 (rerun 2026-12-07 with the net cut: 1,194,819 claims; vs Hahn on the same window: both 1,194,707, Hahn only 13,241 = 11,490 net ≤ 0
  + 1,751 as before, ours only 112). `rows` (2026-12-04) → (rows, step
  counts): one row per ZCTA × year × month × **arm** (default `by='treated'`, user 2026-12-02, kept after the talk with Hahn
  2026-12-04 to reduce noise in the data; `by='cls'` = × CRS class, class rows add up to arm rows), claims with a flag in `exclude` (default `EXCLUDE`) left out, `units='each'`
  (file i, Hahn: paid / summed `policyCount`), `'claim'` (file ii, 2026-12-09: paid / claims, a multi-unit claim counts as one; rows of (i)) or `'drop'` (file iii, no multi-unit claims); columns: claims, policies, paid,
  outcome, communities (';'-joined), cls_min/max/mean, shares of the `SHARES` flags (incl. `multi_unit`; not `fully_recovered`, all False after the net cut, user 2026-12-09), lat/lon = ZCTA internal point (`read_points`);
  raises on a claim without class, a claim without `policyCount` ≥ 1 (2026-12-04) or a ZCTA without point. Checked against Hahn (workspace notebook 34 §8, 2026-12-04): on his inputs it
  reproduces his zipcode × month grouping exactly (v3; on the snapshot, §8c: FAIL from 3 claims of 1985–2003 without `policyCount`,
  which both sums skip; guard added since: `rows` raises on them). Run in workspace notebook 34 §7 (2026-12-07, net cut): per arm (i) 108,500 rows,
  (iii) 108,161, saved as `notebooks/out/34_rows_{i,ii,iii}.parquet` ((ii) 2026-12-09) (per class 111,201 / 110,834; the class split would divide 2,553
  treated arm rows holding 260,788 of 688,063 treated claims; control rows never hold > 1 class). **FSF (2026-12-04):** `read_fsf` (`raw-fsf/Flood Risk Data.csv`, the only FSF
  file of the build, user; cut names → v1.2 names via `FSF_NAMES`, confirmed by values in workspace notebook 34 §9c; index zip5),
  file's years 2022 / 2052 in the names, confirmed by Hahn 2026-12-04; `add_fsf(rows, fsf)` → + `flood_risk100`
  (= `pct_fs_risk_2022_100` = Hahn's `risk100.2022`), flags `fsf_missing`,
  `fsf_no_properties`; rows with a flag in `exclude` left out (default `FSF_EXCLUDE` = both, user 2026-12-04; `exclude=()` keeps all):
  notebook 34 §9e, (i) 106,926 of 108,500 rows kept, (iii) 106,588 of 108,161. **PRISM (2026-12-07):** `read_prism`
  (`raw-prism/prism_zcta_months.parquet`, index zcta × year × month), `add_prism(rows, prism)` → + `mean_monthly_rainfall` (rain of the
  month of loss, mm, area-weighted ZCTA mean; Hahn's name and quantity), `prism_frac`, flag `prism_missing` (left out by default,
  `PRISM_EXCLUDE`, as Hahn drops rows without rain; default agreed by the user 2026-12-07): notebook 34 §11, (i) 1,246 rows without rain, all
  outside the grid (PR, HI, AK, VI, GU, AS); FSF + PRISM defaults keep (i) 105,797 of 108,500, (iii) 105,474 of 108,161. **CPI
  (2026-12-07):** `read_cpi` (`raw-bls/r-cpi-u-rs-allitems.xlsx`, BLS R-CPI-U-RS, the `AVG` column → Series by year, 1978–2025; layout
  found by its labels), the index of the inflation adjustment (base 2024 = `CPI_BASE`; notebook 34 §10g). **ACS (2026-12-07):** `read_acs`
  (`raw-acs/acs5_<release>.csv` for `ACS_RELEASES` 2011–2024 → index release × 2020 ZCTA, `acs.COVARIATES` with NaN kept; releases ≤ 2020
  moved by rule A, `acs_match_share` = `share20`, `acs_same_code`; 2011 education from B15002, user 2026-12-07), `add_acs(rows, census, cpi)`
  → `acs_release` = loss year + 2 clipped to the releases given (centre year nearest), `median_household_income` in 2024 dollars
  (× I(2024)/I(release)), `acs_income_nominal`, the four other covariates under `floody.data.FEMA` names, `acs_match_share`,
  `acs_same_code`, flags `acs_missing` (any covariate missing; left out by default, `ACS_EXCLUDE`, Hahn's dropna, user 2026-12-07) and
  `acs_income_missing` (counted apart). Run: notebook 34 §12 (2026-12-07): (i) 884 rows miss a covariate, all of them the income;
  FSF + PRISM + ACS defaults keep (i) 105,253 of 108,500, (iii) 104,930 of 108,161. **Losses in 2024 dollars (2026-12-07):**
  `in_base_dollars(rows, cpi)` → `paid`, `outcome` × I(2024)/I(year of loss), `paid_nominal`, `outcome_nominal` kept (raises on a second
  call); notebook 34 §13: 9 rows in (i) / (iii), 11 in (ii) then exceed log10 outcome 6 (the old upper bound; `outcome_range` = [0, 6.5] since 2026-12-09, notebook 34 §15c).
  **`add_covariates(rows, fsf, prism, census, cpi)` (2026-12-07)** → (rows, steps): `add_fsf`, `add_prism`, `add_acs` with their default
  exclusions, then `in_base_dollars`; step table = rows / claims left after each join; raises if a row left misses a `FEMA.COVARIATES`
  value. Notebook 34 §14: (i) 108,500 → 105,253 rows (FSF −1,574, PRISM −1,129, ACS −544), (iii) 108,161 → 104,930.
  **Compiled files (2026-12-07):** `compiled(rows)` → table (`ZIPCODE` int + `COMPILED_NAMES` renames = Hahn's names first, then our
  columns; exclusion flags dropped; no `CRS_SCORE` / `flood_risk_avg_score`; raises unless outcome > 0, covariates finite, log10 ones > 0,
  one row per ZCTA × year × month × arm); `write_compiled(rows, path, meta)` → astropy Table HDF5 as Hahn's (`serialize_meta`, text read
  back as text), refuses an existing file unless `overwrite`, returns (table, sha256); same table → same bytes. Run: notebook 34 §15 →
  `FLOODY_DATA/build/floody.fema.v3.{i,iii}.hdf5` (105,253 / 104,930 rows; `.ii.hdf5` 2026-12-09, rows of (i); `build/README.md`, `SHA256SUMS`). Test `tests/test_build.py`.
  **2026-12-09:** `COMPILED_FILES` (units → file name, label), `compiled_meta(units)` (the file metadata, one definition, so every
  notebook writing the files gives the same bytes; `code` names `BUILD_NOTEBOOK`), `INPUTS` + `check_inputs()` (sha256 of every input
  against its folder's `SHA256SUMS`). **Build notebook: `bin/data/build_fema_v3.ipynb`** (the build cells of workspace notebook 34
  only, inputs checked first; writes `<name>.new.hdf5` and keeps the recorded file unless `REPLACE = True`, which is only for a file no study was trained on: a new build gets a build number, `floody.fema.v3.b<k>.*`, user 2026-12-14, Plan 7a.3): reproduces the three
  files byte for byte (2026-12-09). Workspace notebook 34 keeps the checks and analysis of every step. Rebuilt 2026-12-09 without the
  all-zero `fully_recovered` share (33 columns, new sha256): written by notebook 34 §15, reproduced by the build notebook.
- `src/floody/prism.py` (2026-12-04): PRISM monthly 4 km precipitation zips (`an` dataset, server
  `data.prism.oregonstate.edu`, no checksums there): `month_url`, `download_months` (one file at a time through
  `loca2.download_file` into `.part`, zip checked, then renamed; skips months already there; returns per month bytes, sha256 and the
  `.info.txt` fields via `read_info`). Run: workspace notebook 35 §1 (1990–2025 → `raw-prism/`). `read_grid` (2026-12-04: a zip's
  `.tif` via Pillow → values with NaN for nodata, cell edges from the GeoTIFF tags; raises unless EPSG:4269, pixel-is-area),
  `zone_months` (zone means of many months, same grid enforced). Run: notebook 35 §2 → `raw-prism/prism_zcta_months.parquet`.
  Test `tests/test_prism.py`.
- `src/floody/grid.py` (2026-12-04): general, polygons over a regular lon/lat grid (PRISM 1/24°, LOCA2 1/16°). `cell_weights` (zone
  × cell overlap area in km², GRS80 cell areas, invalid polygons made valid, rows either direction), `zone_mean` (area-weighted
  mean, weights renormalised over cells with a value per time step; also `frac` = valid share; `col` = weight column),
  `centre_cells` (Hahn's rule, cells whose centre is inside, weight 1; used only for the check, notebook 35 §3), `edges_from_centres`, `band_km2`.
  Not interpolation. **Order (user, 2026-12-04): average cells into one monthly series per ZCTA first, then the yearly wettest
  month and its statistics.** Runs: PRISM notebook 35 §2; LOCA2 city boxes notebook 24 §4 (→ `raw-loca2/forecast_inputs_zcta.parquet`,
  2026-12-07). Test `tests/test_grid.py`.
- `src/floody/acs.py` (2026-12-04): ACS 5-year by ZCTA from the Census Data API (key from env `CENSUS_API_KEY`, never written).
  `release_url`, `fetch`, `release` (saves `raw-acs/acs5_<year>.csv` as returned; existing file read back, not re-requested),
  `numeric` (negative codes → NaN, index = 5-digit ZCTA), `covariates` (Hahn's five census covariates from `VARIABLES`; fractions NaN
  where the denominator is 0; `dropna`), `agreement` (share per covariate vs a reference). Mapping checked: reproduces Hahn's
  `floody.acs_census.hdf5` exactly on release 2020 (workspace notebook 34 §10). B15003 (education) starts with release 2012;
  release 2011 uses B15002 (`B15002_VARIABLES`, `education_counts`, `covariates(education='B15002')`; = B15003 count for count on
  release 2012, notebook 34 §10d, 2026-12-07); `release_variables(year)` / `education_table(year)` pick them per release. Releases
  2011–2024 in `raw-acs/` (notebook 34 §10e). 2010 → 2020 ZCTAs (2026-12-07): `zcta_match` (rule A: per 2020 ZCTA the 2010 ZCTA
  with the largest share of its land, `share20`, `share10`, `same_code`, `group` G1–G4) and `to_2020`; checked on release 2020 vs 2021
  (notebook 34 §10f, PASS). Test `tests/test_acs.py`.
- `src/floody/floody.py` (rewritten 2026-12-10): `load_models(study_dir, flows={arm: study}, supports={arm: study}, n_ensemble=5)`
  loads the trained flow ensembles and support flows **once** (one `CausalFlowA`; each arm's support from its own study) after
  `study_setups` checks the studies (recorded model / arm; shared data file, sha256, split; flow studies' `outcome_range`; also used by
  `validate_flow.ipynb`). `flood_loss(models, 7 covariates)` = loss samples from the **control** flows (loss without CRS), control
  support checked; `flood_saving(models, ...)` = `CATE` (treated − control, dollars), both supports checked. Out of support only warns.
  **`predict(models, X, Nsample=10000, n_repeat=11, Nsupport=10000)` (2026-12-10)**: many points at once (X = `data.forecast_X` rows;
  `covariate_matrix` takes the log10 as `FEMA.prepare`): `support_pct_<arm>` (percentile of `check_support(return_support=True)`,
  **no threshold applied**: s ≥ 0.95 is a warning label, not a cut, decided 2026-12-14 by the user from `validate_support.ipynb` §11:
  flagged results are reported, never dropped), `loss_mean`, `loss_median` (control: loss without CRS), `cate` (mean treated −
  mean control), each with `_mc_se` (Hahn's `ncf` repeats: SD over the repeats / √n_repeat) and `_member_sd` (SD over the ensemble
  members; CATE over all treated × control member pairs); estimates from all draws pooled (user, 2026-12-10). Non-finite X →
  `predicted` False, NaN. Test `tests/test_floody.py` (fake flows).
  **Monitor (2026-12-11)**: `monitor_read(trials, n_first=None)` reads one flow study (trials = `causalflow.study.trials`, in order of
  completion; the first `n_first` only, so a read can be repeated from the final journal) against the criterion of workspace
  `docs/drafts/monitor_set_design.md` §4: top `MONITOR_TOP` = 5 by objective (= `best_trials`), `q` over `MONITOR_SETS` random 5-trial sets
  (seed 0), Spearman `rho`, reported `q_gap`, `overlap`, `rho_drift`, `rho_seen` (ρ(`seen_loss`, `monitor_loss`), no shared rows; user 2026-12-11); raises on a missing / non-finite loss (optuna records an infinite
  objective as COMPLETE). `monitor_rule({'treated', 'control'})` → Exploit / None / Ambiguous (`MONITOR_Q_EXPLOIT`, `MONITOR_Q_NONE`,
  `MONITOR_RHO_NONE`). Tests in `tests/test_floody.py` (toy tables, exact rule boundaries, top = `best_trials` on a real study).
  **Early stop vs all (2026-12-14, from workspace notebook 36)**: `study_rows(study_dir, study, model, arm, part)` (a study's rows
  rebuilt from its setup: sha256, training-row and monitor-row counts checked; `Y`, `X`, `index`, `month`, `monitor`),
  `grid_mean_dollars(flow, X, outcome_range, step)` (E[10^y | x] from the flow's density on a grid, normalised on the range; test
  against a Gaussian), `compare_top(study_dir, study, rows, n_first=100)` (ensemble of the 5 best of the first n_first trials vs of
  all: per-row means, member SD, r, mixture losses; the 2026-12-11 criterion of notebook 36).
- `bin/data/*.ipynb`: raw → processed data notebooks (provenance of every `floody.*.hdf5`); ours: `build_fema_v3.ipynb` (2026-12-09) →
  `build/floody.fema.v3.{i,ii,iii}.hdf5`.
- `bin/causalflow/`: `train_causalflow.py` (Optuna training: `flow|support`, arm, study,
  `-d`, `--data` (compiled file, default Hahn's; name and sha256 in the setup since 2026-12-08), `--split-by` (default `event` = `FEMA.prepare`'s, user 2026-12-09, workspace Plan 3b; was `random`), `--split-seed` (default 2 = `FEMA.prepare`'s, chosen 2026-12-14 by S1–S3 of workspace notebook 06 §1e, §1h (S3 = rain balance, §1g); 1 from 2026-12-09, was 42), `--n-trials` (trials in the study, all workers together: complete + failed, `MaxTrialsCallback`, 2026-12-10; each worker may overshoot by one), `--inverse-cdf` (refused until causalflow implements it), `--max-epochs` (tests only: sbi does
  not restore the best weights when the cap stops training)); objective = loss on the
  external validation set, sbi's internal loss logged as trial attr `internal_loss`, and per epoch `training_loss_epochs` /
  `internal_loss_epochs` (learning curves, both models, 2026-12-11); search ranges widened 2026-12-11 (user): flow `n_comp` 1–10,
  support `n_blocks` 2–10, `n_hidden` 32–256, `lr` 5e-6–1e-2 (studies before: 1–5; 2–5, 32–128, up to 1e-3); flow studies also log `monitor_loss` /
  `seen_loss` (+ `_se`): loss on the validation rows whose zipcode the arm's training rows lack / the others, read after the
  search, never the objective (option B of workspace `docs/drafts/monitor_set_design.md`, user 2026-12-10; `n_monitor` in the setup);
  setup stored as study attrs and a resumed study with a different setup is refused; since 2026-12-14 (user) the setup also records
  `search_space` (`SEARCH_SPACE`: optuna itself accepts changed low / high silently) and `patience` (flow 50, passed to sbi as
  `stop_after_epochs`, 20 before; support `None` = fixed 20 in `causalflow.support`), and a study holding trials whose setup lacks a
  key is refused (older studies, e.g. `t.*`, cannot be resumed; checked on scratch studies: resume OK, changed range and old setup refused);
  also `code` (2026-12-14, user): per repo (floody, causalflow) the commit and the sha256 of `git diff HEAD` (`code_version`; untracked
  files not covered), so a resume under other code is refused, a doc-only commit or local edit of a tracked file included;
  `--stop-at` (epoch s, 2026-12-14, user; job property, not in the setup): a worker starts no trial when less time is left than
  the p90 of the study's complete trial lengths (`GUARD_QUANTILE`; from `GUARD_MIN_COMPLETE` = 10 complete trials, below that it
  always starts), so jobs end with no trial left RUNNING; saves no SU (node charged until its last worker ends); a worker idles at
  most one p90 length; checked locally on scratch studies (stop below p90, no RUNNING left, past stop-at starts none);
  `hpc.py` (Hahn's, Della SLURM); **`ls6.py` (2026-12-10, workspace Plan 3c)**: submits `train_causalflow.py` to Lonestar6, command line
  `model sample study -d --partition --time [--workers --array --after --account --dry-run]`, other arguments passed through;
  job script piped to `sbatch` (no file); `STOP_AT` = job start + `--time` (`[D-]HH:MM:SS`) passed as `--stop-at` to every
  worker (2026-12-14); one node per job, N workers on one study (one per GPU, else 16; `OMP_NUM_THREADS` =
  cores / N; cores counted without a preset `OMP_NUM_THREADS`, which GNU `nproc` obeys, 2026-12-11; a preset `OMP_THREAD_LIMIT` printed and
  unset before the workers, 2026-12-11), log `<dir>/<study>/<study>.%j.out` with `[wN]` prefixes; **train on CPU `normal`** (user 2026-12-11: outcome flows fail on GPU, workspace Plan 3c; the support runs on GPU, but an A100 worker
  is only 1.27× an 8-thread CPU worker where 16× would break even in SU: timed 2026-12-11, workspace notebook 36); writes the arviz stamp before the workers. Checked locally (2 CPU
  workers, 3-trial cap → 4 trials; resume of a full study runs none; other setup refused). The setup check tolerates a half-written setup
  (workers starting together). Validation notebooks: `validate_flow.ipynb` (2026-12-10: TARP of the best trials of one flow study per arm
  on the test rows, or the validation rows with `ROWS = 'val'` (2026-12-11, a look that keeps the test rows untouched); data file, split
  and `outcome_range` read from the studies' setup, sha256 and training-row count checked; settings
  cell at the top; **§2 monitor read** (2026-12-11, journals only, `MONITOR_N_FIRST`; criterion copied there from the draft's §4; also
  the read on the first 100 trials when the main read covers more); TARP on a 101-level α grid; saved outputs = the look at
  `studies-test/t.normal.flow.control` (user 2026-12-11: control only, validation rows, TARP criterion of workspace Plan 3c verbatim
  in the settings text, verdict cell at the end; §4 rerun 2026-12-11 with causalflow's patched `made` sampler; **§5 marginal-domination check** (2026-12-11, needs §1 and §3 only: information gain G
  of the ensemble over a KDE of the arm's training Y and slope b of y on the predicted mean, month bootstrap, rule of workspace
  `docs/drafts/marginal_domination_check.md` copied in; all validation rows of `DOM_ARM`, ~2 min locally with the patched sampler;
  read: Ambiguous, also after the sampler patch); **§6 tail check** (2026-12-11, needs §1, §3 and §5's settings and rows cells: each
  row's percentile u in its own predicted density, `causalflow` `ensemble_pit`, no samples; shares beyond the 1% / 99% points, month
  bootstrap, rule of workspace `docs/drafts/tail_check.md`; ~4 min; read: Tails as predicted)),
  outputs in workspace `notebooks/out/validate_flow/`), `validate_support.ipynb` (rewritten 2026-12-11 like `validate_flow.ipynb`: best support trial per arm, `ROWS`
  test or val; coverage of `check_support`'s percentile s (share of rows with s ≤ u vs u, 101 levels; uniform if the flow matches the
  data), share flagged at 0.95, marginals of the rows, the arm's training rows and the flow samples (+ medians); saved outputs = look at `studies-test/t.normal.support.control` on the
  validation rows, criterion of workspace Plan 3c verbatim; **§5 unseen-ZIP monitor of the support studies** (2026-12-14: per trial, from the saved
  trial files, `Support.validation_loss` on the validation rows whose ZIP code the arm's training rows lack and on the others; read
  with `monitor_read` and its rule, as the flow studies; objective recomputed as a check; `support_monitor_<study>.csv`); **§6 unseen-ZIP effect on the flags** (2026-12-14: all treated
  rows and the control validation rows under control supports, share flagged at 0.95 by unseen / seen ZIP code, Δ of two supports with a
  ZIP-block bootstrap; criterion of workspace Plan 3c; `support_unseen_effect_{rows,summary,curve}.csv`; premise wrong: floody never asks the control
  support about treated rows); **§7 flags at the city ZCTAs** (2026-12-14: `run_floody.city_zctas` → `forecast_X` →
  `covariate_matrix` → `check_support`, as `predict`; control supports, 8 cases, by city / training rows at the ZCTA;
  `support_city_{zctas,cases,groups}.csv`); **§8** (2026-12-14) covariate histograms of the treated / control training rows and
  the city ZCTAs, with overlaps (`covariates_arms_city*.csv`); **§9 single-covariate repairs** (2026-12-14: per flagged city
  ZCTA and covariate, smallest s over the control training percentiles of that covariate; repair shares, per city, shifts in SDs,
  s slices in covariate planes; `support_repair_*.csv`); **§10 treated support at the city ZCTAs** (2026-12-14: one treated
  support trained with trial 96's hyperparameters, saved as `support_treated_t96params_seed1.pt` and reloaded; flags of both arms'
  supports per ZCTA, group, city; `support_treated_*.csv`); **§11 step (d)** (2026-12-14: outcome-flow calibration against s on the
  control validation rows, `ensemble_pit` per row, miss share outside the 90% interval per bin of s; `stepd_*.csv`); outputs in
  workspace `notebooks/out/validate_support/`). Training interactively without Optuna: `causalflow.ipynb` (still
  `prepare_train_test`). `bin/run_floody.py` (rewritten 2026-12-10): one city × climate × scenario per call (`city --climate --scenario -d -o`,
  study names, `--n-ensemble`, `--nsample`, `--n-repeat`, `--nsupport`, `--acs-release`, `--seed`, `--tag`); `run(models, X, zctas, ...)`
  = one case → `floody.<city>.<climate>.<scenario>.<tag>.hdf5` (one row per ZCTA: `forecast_X` columns + `predict` columns; meta:
  studies' setup, settings, periods; written via `.part` + rename); `training_rain` reads the studies' data file (sha256 checked) for
  `rain_extrapolated`; city ZCTAs from the forecast rain file (`city_zctas`). `bin/run_cities.py`: imports `run` and loops over
  cities × climates × scenarios (default all, 56 cases) with models and X loaded once; existing files skipped (resumable). `train_causalflow.py` records a trial raising `ValueError` as failed and
  goes on (`catch=`, user 2026-12-10).
- `doc/nb/`: per-city result notebooks (upstream author's; outputs depend on Della files).
- Planned: a CRS-specific subdirectory (location decided in restructuring step), with its
  own CLAUDE.md / Plan.md. floody itself should stay policy-agnostic where reasonable.

## Data
Facts, checks and decisions about every input (local copy, Hahn's files and pipeline `noah/`, raw sources, NFIP v3 vs
snapshot, dated CRS class, LOCA2 values and maps, communities vs ZCTAs): **`docs/data.md`** (moved there 2026-12-04; read the
part that touches the task). Headlines: training source = NFIP v3 (`raw-fema/NfipClaimsV3.parquet`); First Street = `raw-fsf/Flood Risk Data.csv`
(= Hahn's `floody.fsf.floodrisk_forecast.hdf5`, years 2022 / 2052; FSF v1.2, a different vintage, not used; user 2026-12-04); CRS class dated from the
CRS lists + Status Book (`floody.crs`); zipcodes checked against the census block group (`floody.location`); raw sources in
`$FLOODY_DATA/raw-<source>/` with `README.md` + `SHA256SUMS`; completed plan items (walk-through record, criteria, decisions): `docs/plan_archive.md`.
- Our training files (2026-12-07): `build/floody.fema.v3.i.hdf5` (file i), `.ii.hdf5` (file ii, 2026-12-09) and `.iii.hdf5` (file iii), built from v3 by `floody.build`
  (README in `build/`); read with `FEMA('build/floody.fema.v3.i.hdf5')` (`FEMA()` = Hahn's file).
- Processed files (`floody.fema.compiled.hdf5`, `floody.prism.precip.hdf5`,
  `floody.cmip6.precip_forecast.hdf5`, `floody.fsf.floodrisk_forecast.hdf5`,
  `floody.acs_census.hdf5`, `tl_2022_us_zcta520/`) and trained flows are **not in the
  repo**. Data directory = environment variable **`FLOODY_DATA`** (`data.data_dir()`,
  2026-11-20; error if unset); locally the workspace `data/floody/`. Flow/support paths
  are arguments since 2026-12-10 (`load_models`, `run_floody.py -d`).
- Outcome Y: `paid_claim_per_policy`, trained in **log10**; paid (building + contents), not net (user, 2026-12-07). `policyCount` = units
  *insured* (a condominium master policy counts all units of the building, = `numberOfUnits`), so for multi-unit claims Y is a loss
  per insured unit, not per damaged unit (`docs/data.md`; files (i) / (ii) / (iii)). File (ii) (2026-12-09): outcome per claim (multi-unit claim = one).
- Covariates X (order matters, 7 dims): `mean_monthly_rainfall`, `flood_risk100` (FSF % of properties in the 100-yr flood, 2022;
  **decided over `avg_risk_score_all`, user 2026-12-10**: the only one with a 2052 value for the forecast),
  `median_household_income` (**log10**), `population` (**log10**), `renter_fraction`,
  `educated_fraction`, `white_fraction`. log10 applied inside `FEMA.prepare`; the old
  `prepare_train_test` leaves it to the caller (copy-pasted in several places).
- Treatment: `CRS_TREAT` boolean = CRS class ≤ 9 on the date of loss (dated history, `floody.crs`); **decided (user, 2026-12-10)**
  over "in CRS" (class 10 included; B moves 3.1% of claims, workspace notebook 19 §6) and class as continuous treatment (scenario C).
- `outcome_range` for log10 claims: **`[[0.], [6.5]]`** (user, 2026-12-09) in `train_causalflow.py` (`OUTCOME_RANGE`, recorded in the
  study) and `bin/causalflow/causalflow.ipynb`. Upper above the NFIP limit of 1,000,000 per insured unit × the largest factor to 2024
  dollars (log10 6.2226, workspace notebook 34 §15c, confirmed); sbi trains on every row whatever the box but rejects samples outside it.
- Monetary results use `transf=lambda x: 10**x` (mean of 10**Y, not 10**mean).
