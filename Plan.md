# Plan (floody)

Workspace-level tasks: `../Plan.md`.

**Next session (written 2026-12-10, wrap-up; replace at each wrap-up). Two sessions run in parallel (user, 2026-12-10)**, one per
track; each edits only its own track below and its own files. Shared files (this `Plan.md`, workspace `Plan.md`, `docs/lessons*`): read
again right before editing (the other session may have changed them), small targeted edits, never rewrite a whole section.
**Priorities (user, 2026-12-14; workspace `Plan.md`):** the real searches (workspace Plan 3c, "Before the real searches"
checklist: file (ii), seed 2, flow patience 50, names `r1.ii.s2.<model>.<arm>`), then prediction track (d), then `inverse_cdf`.

*Training track (this note's session; updated 2026-12-14, wrap-up):* settled: split `event`, seed 2 (2026-12-14, workspace notebook 06 §1h; why, scope and caveats:
workspace `docs/plan_archive.md` § 3b grouping); `made` only; treatment class ≤ 9, `flood_risk100` (the user writes to Hahn to
confirm); X z-scored inside `Support` (support studies trained before lack it, retrain any that are reused); failed trials recorded;
monitor set option B with its reading criterion (workspace `docs/drafts/monitor_set_design.md` §4). **Done 2026-12-10: LS6 env
`cflow`** (cu124, GPU node check and pytest passed; record: workspace `docs/plan_archive.md` § 2. Lonestar6 install; facts: workspace
`CLAUDE.md` § Environment) and **launcher `bin/causalflow/ls6.py`** (+ `--n-trials` = whole study; checked locally on CPU).
**2026-12-11: all training on CPU `normal`** (user; outcome flows fail on GPU unpatched; the support is no faster per SU on an A100,
timed 2026-12-11), `nproc` fixed in `ls6.py` (workspace Plan 3c).
2-trial LS6 test passed and an LS6-trained trial loads here (PASS, workspace notebook 00, last section). **Done 2026-12-11:**
short real jobs `t.normal.{flow,support}.control` (2 h, `normal`; workspace notebook 36): 4.0 / 13.6 min per trial (median), 212 / 55
complete trials per node-hour, none failed. Open before the real searches (workspace Plan 3c): `t.wide2.*` **read 2026-12-14** (workspace notebook 36:
flow `n_comp` 1–10 kept; learning curves plotted); **support: wide ranges, best by objective; s ≥ 0.95 a warning label, not a
cut** (user, 2026-12-14, after `validate_support.ipynb` §6–§11: city ZCTAs flagged 37–51% from where the data are, both arms; outcome
calibration +3 points of misses in the s tail; workspace Plan 3c and `docs/plan_archive.md`); treated studies read early at ~100 trials
(workspace Plan 3c); split seed
**2** since 2026-12-14 (S3 rain balance, workspace notebook 06 §1g–§1h; push floody and pull on LS6 before the real searches); patience
deferred, `--n-trials` (100 trials enough on the short flow study, workspace notebook 36; repeat on the wide one). Look at the short flow
study (`validate_flow.ipynb`, saved outputs; 2026-12-11): TARP on validation rows calibrated (0.013 with causalflow's patched
`made` sampler; 0.022 with sbi 0.25's own, whose samples do not follow the trained density: workspace Plan 3a); monitor control q 0.883, ρ 0.21
(no Exploit sign; None out of reach). Support (`validate_support.ipynb`, reworked): calibrated on validation rows (gap 0.016; 6.5%
flagged at 0.95); validation months drier than training (rain), the flow follows the training rows. **Moved to separate sessions (user, 2026-12-11):** the GPU problem (understood 2026-12-11; workspace Plan 3c) and (4) the monitor
reading code (**done 2026-12-11**, record: `docs/plan_archive.md`). **The monitor reads (at ~100 trials and at the end) go to the
post-training checks session** (user, 2026-12-11; steps: workspace Plan 3b). 7a.3 (ACS 2021–25) and OpenFEMA's reply (item 9) may change the training
file. Read first: workspace Plan 3c.

*Prediction track (parallel session; updated 2026-12-10, wrap-up):* (a)–(c) done 2026-12-10 (record: `docs/plan_archive.md`, two
sections "Replace get_X…" and "Prediction script…"): ACS 2020–24 for baseline and 2052, held fixed (`--acs-release`); present =
"baseline"; `data.forecast_X` (PASS against file (i), workspace notebook 24 §6); `floody.predict` (support percentiles stored, no
cut; loss mean / median and CATE, MC error over 11 repeats + member spread); `bin/run_floody.py` one case, `bin/run_cities.py` the
loop; end to end on throwaway flows OK. **Next: (d)**, text only, before any number (§3 and §4 below): 1. joint support check (threshold
on `support_pct_*`: **decided 2026-12-14 (user), 0.95 as a warning label, no cut, nothing dropped**: workspace Plan 3c, step (d),
`validate_support.ipynb` §11; left: how a city's share of flagged ZCTAs is reported, how it combines with `rain_extrapolated`);
2. files (i)/(ii)/(iii) (gated on OpenFEMA, item 9); 3. treatment B (optional). Open each with the plain question (lessons, criteria).
Any code (d) needs waits until the LS6 install is done (user, 2026-12-10). Read first: §3–§4 below, `floody/CLAUDE.md` (`predict`).

## Next steps (ordered, 2026-11-23)
Facts behind these steps: `docs/data.md` ("Raw data and rebuild"). **Training source = NFIP v3**
(user, 2026-11-25; replaces the Aug-2020 snapshot, decided 2026-11-23): effort goes into making v3 usable (dated CRS
class from the lists via its community numbers, zipcode checks); snapshot checks only where useful for comparison.
Items 2–3 below were written for the snapshot and need re-scoping to v3.
**Order from here (2026-12-09):** item 7 (done but 7a.3), then "After the training file" (decide, read, train, predict); 6 (ACS vintage) and 5 (PRISM) feed its covariates (4); 8e when useful; 2 for comparison only; 1 done except b (on hold).
1. [ ] **LOCA2 b, on hold (user, 2026-11-30):** talk to Hahn (download on TACC); then email Pierce questions 2–3 only
       (workspace `docs/drafts/pierce_emails.md`: v20240915 vs v20220519, change ratio preserved, version to cite; fallback check
       only if unanswered, criterion first); email 1 (range requests) only if we go back to byte ranges. Extraction, checks and
       maps done (record: `docs/plan_archive.md`; facts: `docs/data.md`, "LOCA2 values and maps").
2. [ ] **Snapshot↔v3 match, second stage** (notebook 11 ambiguous: 89.10% unique 1:1, payout agreement
       99.84%): which key fields changed for the 6.8% without a v3 key; separate the 4.0% snapshot
       duplicates by zipcode/payout. Criterion agreed before any second-stage match.
4. [ ] **Rebuild the rows**: notebook-0 aggregation on the cleaned claims + covariate joins (FSF v1.2,
       PRISM, ACS 2016–20). Reproduction of nb1–4 (→ 74,288 rows) cannot be replayed in full (ACS 2008–12 /
       2012–16 exports missing) → fallback check: the 74,288 rows appear in our notebook-07 output with the
       same claim columns (criterion to agree).
5. [ ] **PRISM** (workspace notebook 35; record of 2026-12-04: `docs/plan_archive.md` § Item 5). Monthly 4 km 1990–2025, dataset
       AN (`an81` to 2020, `an91` from 2021) in `raw-prism/`; **ZCTA means 1990–2025 built**: `raw-prism/prism_zcta_months.parquet`
       (`floody.grid` area weights on 2020 ZCTAs, §2; 33,300 ZCTAs). Order decided (user, 2026-12-04): cells averaged into one monthly
       series per ZCTA first, then yearly wettest month, then p50 / p90 (PRISM) or 30-yr mean (LOCA2). Training covariate and forecast
       baseline both from this file (today: two different files of Hahn's, notebook 31).
       Check against Hahn's 1990–2020 file (§3, criteria verbatim there; facts: `docs/data.md`, PRISM): Part 1 FAIL (74.37%); §3e
       AMBIGUOUS; §3f AMBIGUOUS (93.81%). Reading (inference): our reading code is right; data equal except Apr–Sep 2002 and
       Dec 2012 (394 zipcodes); 2,294 zipcodes never agree (boundaries?). Creation dates (§3g, 2026-12-07): REFUTED by Dec 2012
       (created 2015-09-08 like 135 agreeing months); Apr–Sep 2002 re-released 2026-10-29 (`an81/r2608`), the only months after
       2024-09-11. Open, not pursued: cause of Dec 2012; the 2,294 never-agreeing zipcodes (criterion first if taken up).
       Join done 2026-12-07: `build.add_prism` (notebook 34 §11), chained by `add_covariates` (§14). Forecast inputs done 2026-12-07:
       `raw-loca2/forecast_inputs_zcta.parquet` (notebook 24 §4; "After the training file" §4, forecast covariate). Left:
       a. Offered, not asked: Part 2 (old vs new covariate) restricted to the training rows (what the model receives).
6. [ ] **ACS vintage. Decided (user, 2026-12-04): per loss year, the ACS 5-year release whose centre year is nearest to the loss
       year** ("C-centred + nearest": loss 2009–2022 → the release centred on it; 2004–2008 → 2007–11, i.e. census 0–7 years after
       the loss; 2023–2025 → 2020–24, or 2021–25 once published). Each row records its release, so a sensitivity check (drop
       2004–2008, or Census 2000 SF3 for them) stays possible, criterion first. Facts (workspace ref. [20]): Census API offers ZCTAs for
       the 5-year releases 2011 (2007–11) … 2024 (2020–24), requested per state for 2011–2019, nationally from 2020; data requests need
       an API key. Releases up to 2020 use the **2010** ZCTAs (ref. [13]; 2011–2019: 33,120 ZCTAs each, the 2010 count, notebook 34 §10e) → moved onto 2020 ZCTAs with
       `raw-census/tab20_zcta510_zcta520_natl.txt`. **Inflation (user with Hahn, 2026-12-07; replaces "income nominal" of 2026-12-04):
       ACS income and the losses are both adjusted for inflation** (Hahn used only the latest release to avoid it). Agreed (user,
       2026-12-07; `docs/data.md`, ACS): R-CPI-U-RS annual average (`raw-bls/`, `build.read_cpi`, notebook 34 §10g), base year 2024,
       losses by year of `dateOfLoss`, nominal coverage caps stated as a limitation (data unchanged). **Confirmed with Hahn (user,
       2026-12-07): release per loss year, as decided**; he used only the latest release to avoid the inflation adjustment.
       Left: release 2025, see item 7a.3 (not in the API on 2026-12-07).
       Done 2026-12-04/07 (record: `docs/plan_archive.md` § Item 6): API key, variable mapping **PASS** (workspace notebook 34 §10),
       `floody.acs`, release 2011 education from B15002 (**PASS**, §10d); all 14 releases 2011–2024 in `raw-acs/` (§10e); ZCTA
       conversion rule A (largest land overlap) **PASS** (§10f). Release 2025 (2021–25) not in the API on 2026-12-07: check again
       before the build.
       Done 2026-12-07: a. `build.read_acs` / `add_acs` (notebook 34 §12; record: `docs/plan_archive.md` § Item 6 a (`add_acs`)).
       Done 2026-12-07: b. losses in 2024 dollars, `build.in_base_dollars` (notebook 34 §13; record: `docs/plan_archive.md` § Item 6 b).
7. [ ] **Build of the training file, with the walk-through** (user, 2026-11-24). Status at a glance: workspace
       `docs/drafts/build_scheme.md` §0; record of the walk-through, agreed criteria and results so far: `docs/plan_archive.md`.
       a. Done 2026-12-07: `add_covariates`, `write_compiled` → `FLOODY_DATA/build/floody.fema.v3.{i,iii}.hdf5` (notebook 34 §14–§15;
          record: `docs/plan_archive.md` § Item 7 a). 7a.1 done 2026-12-08 (`FEMA(file)`, `train_causalflow.py --data`; § Item 7 a.1).
          7a.2 done 2026-12-09 (review of notebook 34, build notebook `bin/data/build_fema_v3.ipynb`; § Item 7 a.2). Left:
          3. ACS 5-year 2021–25: check the API regularly (usually out in December; 404 on 2026-12-07 and 2026-12-14; the real searches
             do not wait for it, user 2026-12-14); once out, download (confirm first), add to `ACS_RELEASES` (`INPUTS` follows; its line
             into `raw-acs/SHA256SUMS`), rebuild with `bin/data/build_fema_v3.ipynb` as **build 2** (losses 2023–2025 move to it), rerun
             notebook 34 for the checks, then a new run (`docs/runs.md`). **Build numbers (user, 2026-12-14):** a file a study was trained on
             is never replaced (studies record its path and sha256, and their readers check it); the current files are build 1 and keep
             their names; a new build writes all three as `floody.fema.v3.b<k>.{i,ii,iii}.hdf5` (build number in `build.COMPILED_FILES` /
             `compiled_meta`: code change at the first rebuild), one row per build in `build/README.md` (what changed, inputs, date,
             sha256). The same for changes after OpenFEMA's answer (item 9).
       b. Multi-unit files (i)/(ii)/(iii): three files since 2026-12-09 ((ii) = a multi-unit claim counts as one claim; user after the talk
          with Hahn and Cano: leaving the multi-unit claims out may bias the city predictions; `build.rows(units='claim')`, notebook 34
          §7, §15, plot §15b; facts `docs/data.md`). Choice: OpenFEMA's answer on damaged units (item 9) if it comes; otherwise train on the
          three and compare ("After the training file" §3). `policyCount` = units *insured* by the policy, not units that claimed (OpenFEMA
          field list, read 2026-12-07; = `numberOfUnits` in all multi-unit claims, notebook 26 D; `docs/data.md`), so file (i) gives a loss
          per insured unit of the building; open for OpenFEMA (item 9): damaged units? Size (workspace notebook 26 D, Hahn's selection, zipcode × month rows): 17,348 claims (1.44%),
          27.9% of units, 5.6% of money; 2,305 of 107,594 rows (2.14%) hold one, 336 only such claims. Details: `docs/plan_archive.md` § Item 7.
       c. **Deferred second analysis** (planned, not started): outcome = recorded building damage, with the code-01 claims, without
          2019. Before it: (a) a placeholder rule (damage = 1 dollar) instead of "damage > 0", criterion agreed again; (b) what
          replacement-cost claims mean for a damage outcome; (c) unpaid claims and deductibles differ by arm.
       d. Not followed up: 856 contents-only payments of exactly 15,800 with contents coverage 0 (probably Group Flood Insurance);
          leads on the 2005 contents advances if Hahn wants more (bulletins W-05040/W-05041, WYO Edit Specifications).
   [ ] **Single data-prep function** in floody (workspace Plan §4): Hahn's exact behaviour as a "reproduce"
       mode, fixes as options. Hahn's claim selection is now `floody.nfip` (2026-11-24; notebooks 08/10/11 call it).
8. [ ] **CRS class per claim**: done and used by `build.claims` (record: `docs/plan_archive.md` § Item 8). Open only:
       (e) optional county check (claim's `countyCode` vs the community's county in the Status Book; communities can span
       counties), criterion first.
9. [ ] **Email OpenFEMA** (agreed with Hahn, 2026-12-07) to confirm our readings of the v3 claim fields (recoveries / net, net = 0,
       negative payments, CWOP codes, multi-unit, `crsClassCode`, location fields): full list workspace `docs/drafts/openfema_questions.md`;
       email (10 questions) **sent by the user 2026-12-08** to openfema@fema.dhs.gov, no CC; text: workspace `docs/drafts/openfema_email.md`.
       Open: record the reply. Answers may revisit the net > 0 cut, `negative_payment` and the CWOP claims kept (~3,800 with net > 0).

## Open questions for Hahn
Check his repo first; ask only what it does not answer.
1. FSF `Flood Risk Data.csv` (now in `raw-fsf/`, from his cloud folder; = his hdf5, workspace notebook 34 §9; **years 2022 / 2052,
   answered 2026-12-04**): where it comes from (provider page, release, terms of use);
   it differs from FSF v1.2, which nb1 joined (different property data, workspace notebook 34 §9c): which one he meant to use, and why two;
   do the 1,068 zipcodes with `count_property` = 0 (all values 0) mean missing (38 of his final rows, 12 zipcodes, sit on them).
2. From reading `noah`: why `abs()` of negative payments (FEMA: uncashed, re-issued checks); was
   CRS missing → 11 (= control) intended; (census vintage in nb4: **answered 2026-12-07**, the latest release for all years
   was chosen to avoid an inflation adjustment; now release per loss year + inflation, item 6); the raw NFIP file's download date; how the PRISM zipcode CSV and the
   v2 `white_fraction` were made.
3. `prism_zipcode_20240911.csv`: source/tool, swapped `lat`/`long`, centroids or ZCTA
   internal points.
4. (Settled by us 2026-12-09, no need to ask: `outcome_range` = [0, 6.5], `docs/plan_archive.md`.)
5. Treatment: why `CRS_TREAT` (class ≤ 9) rather than score ≠ 11 (the rule of his upstream CausalFlow scripts on the Cano file,
   `bin/flow_optuna.py`; the paper's own definition not read yet)? Not blocking: class ≤ 9 kept (user, 2026-12-10).
   Flood risk: was the switch to `risk100` (`data.py:134`, "proxy for flood risk average score") made because only `risk100`
   has a 2052 value for the forecast? Not blocking: `flood_risk100` kept (user, 2026-12-10).
6. sbi version of the Della flows (old `made` and `num_blocks`)?
7. Bugs found, for upstream: `flood_saving` loads `support.control` twice; swapped
   bilinear weights in `forecast_latlon`; `_validate` swapped tarp outputs;
   `load_flow_control` (fixed). Interest in PRs?
8. **CRS activity points** (2026-12-04): `noah/nb/points/` (cate_points, info_only, activities) reads
   `fema_cid.fsf_cenus_rainfall.csv` (claims joined by community id `cid`, columns `s_c300_avg` … `s_c600_avg` = series scores), built by
   code not in the repo; Cano & Hahn arXiv:2610.38896 (workspace ref. [18]) used the "CRS Communities Credit" data FEMA gave them, 2010 on.
   Ask for: that FEMA file (per community × activity × year?), its terms of use, and the builder of the CSV. FEMA's CRS page links no
   credit file today (ref. [19]). Needed only if treatment goes beyond the class (activity mix within a class).

## Paper: limitations to state
- [ ] **Nominal NFIP coverage caps** (user, 2026-12-07): losses are in 2024 dollars but the caps are nominal (unchanged since
      1994, source to cite), so the real cap falls over 2004–2025; early large losses are less censored than late ones.

- [ ] **Unpaid claims**: the outcome is the loss given that something was paid (20.5% of 2004–2025 v3 claims unpaid, 3.5% of all
      because below the deductible); CRS can change which claims are paid, so part of its effect is not seen. Possible later
      extension (Hahn): add the deductible back or use the total reported damage.

- [ ] **Hurricanes / tropical cyclones** drive the worst floods in Miami, Cape Coral, Houston and
      New Orleans, and are what matters most for a flood study. CMIP6 models fall short of the most
      extreme daily values at Miami (Pierce et al. 2023 attribute it, tentatively, to poorly simulated
      strong hurricanes; workspace ref. [6]); statistical downscaling (LOCA2 or NEX) cannot add what
      the GCM lacks. State it as a limitation of the forecast covariate (projected change in
      hurricane-driven extremes = least reliable part).

- [ ] **Uniform scaling of the wet months** (decided 2026-12-07, workspace notebook 24 §5): "average" (p50) and "worst" (p90) take the
      same climate factor R (change of the 30-year mean of the yearly wettest month), i.e. the forecast assumes the distribution of wet
      months scales uniformly by 2052. The models' own p90 / p50 changes differ from R's by a few % (p90 +1–3% in most cities, up to
      ≈ +6% Los Angeles; p50 −1–3%), not separable from 30-year chance (±3–5% per city × SSP), and noisier than R (one run: p90 10–30%,
      mean 6–20%). State: a mild stretching of the wet tail (a few %) is possible and not resolved; small next to R itself (3–10%) and
      to the PRISM baseline's uncertainty (p90 ±12–26%).

- [ ] **Data availability**: claims = OpenFEMA NFIP snapshot (Aug 2020, from Hahn; the current v3
      dataset is public, ref. [8]); FSF v1.2 not open access (ref. [10]); PRISM free with citation
      (ref. [9]); LOCA2 per-model CMIP6 licences (CC BY-SA / BY-NC-SA). State what can be shared
      (zipcode × month aggregates?) after checking the OpenFEMA terms.

## Known bugs (found by reading the code; not yet reproduced)
- [ ] `CityZipcodes()` lists contain duplicates (Cape Coral: 35 entries, 28 unique =
      rows of `floody.capecoral.v0.hdf5`): find where they are dropped; check other lists.
- [ ] `build.rows` sums `policyCount` in its stored type, int16 (found 2026-12-07): a ZCTA × month × arm above 32,767 units would
      wrap silently. Not hit today (largest `policies` 10,661; no row with policies < claims, `notebooks/out/34_rows_{i,iii}.parquet`).
      Fix: cast `policyCount` to int64 before the sum (one line; changes only the column type of the saved rows), with a test.

## After the training file: decide, read, train, predict (files written 2026-12-07; `FEMA(file)` reads them, 2026-12-08)

### 1. Decide first (they fix Y, T and X of the training file)
- [ ] Gated on training file (ii): it has no physical upper limit (per claim); check its rows stay inside `outcome_range` [0, 6.5]
      (max 6.21 today; decision record: `docs/plan_archive.md` § Reconcile `outcome_range`).

### 2. Read: the compiled file into `FEMA.prepare` (item 7a, part 4 `data.py`)
- [ ] Move the remaining callers of `FEMA.prepare_train_test` to `FEMA.prepare`, then
      remove it: `bin/causalflow/{causalflow,validate_support}.ipynb` (`validate_flow` done 2026-12-10: setup read from the studies),
      `doc/nb/support.ipynb` (Hahn's, Della paths). Studies are now journal files
      (`causalflow.study`); Hahn's SQLite studies hold old-sbi pickles anyway.

### 3. Train and validate (split grouping: workspace Plan 3b; launcher on LS6: workspace Plan 3c)
- [ ] **Split seed = 2** (user, 2026-12-14: S3 rain balance added to S1–S2, workspace notebook 06 §1g–§1h, Plan 3c; seed 1 chosen
      2026-12-09 by S1–S2, criterion and result: `docs/plan_archive.md` § Split seed). Default since 2026-12-14
      (`train_causalflow.py --split-seed`, `FEMA.prepare(seed=...)`; 1 before, the `t.*` test studies; was 42). All studies combined into one
      CATE must share file, `split_by` and seed.
- [ ] **Multi-unit files (i) / (ii) / (iii)** (user, 2026-12-09): **the first real run is on (ii)** (user, 2026-12-14: OpenFEMA's answer,
      item 9 / 7b, not awaited); then train the same configuration (split, seed, search) on (i) and (iii) and compare the city losses
      and savings (a support may be shared by (i) and (ii): workspace Plan 3c). What to compare and the
      decision rule: agree with the user before any run. Cities with many multi-unit claims (FL coasts) are where they should differ.
- [ ] Optional, not decided (offered 2026-12-10): sensitivity check with treatment B, "in CRS" (class 10 included; dated by entry
      date), same configuration as the main run. Size (workspace notebook 19 §6): B moves 3.14% of claims (7.45% of control claims,
      16% in 2005), changes 2.84% of file (i) rows. Comparison and decision rule: agree with the user before any run.

### 4. Predict: forecast inputs, losses and savings per city (also Known bugs: `CityZipcodes`)
Can be prepared now (user, 2026-12-10): code, decisions and decision rules in parallel with the training preparation; only the runs
(last bullet), the joint support check and the §3 comparisons wait for the trained flows. Forecast X must keep the training X's
definitions (names, order, log10 inside `FEMA.prepare`, income in 2024 dollars, 2020 ZCTAs).
- [ ] Modelling question: **how the forecast precipitation covariate is built**
      (`get_X`, `data.py:219-247`; notebook 03 §2c–2d, 2026-11-19). Points to decide:
      - **Decided** (record: `docs/plan_archive.md`): question = loss per claimed policy if a flood with claims happens around
        2052, and the CRS saving; LOCA2 ratio applied to PRISM; "average" = p50, "worst" = p90 of each zipcode's 30 yearly wettest
        months 1991–2020 (PRISM) × each model's ratio of the mean of the yearly wettest months (2038–2067 / 1991–2020), workspace
        notebooks 31 §4–§6 and 24 §3, §3.1 (the mean's ratio is also the less noisy one).
      - **Decided (user, 2026-12-04): one "average" and one "worst" per zipcode and SSP, no band over models.** Ratio R(SSP) = mean over the
        21 models of the 2038–2067 mean of the yearly wettest months ÷ mean over the 21 models of the 1991–2020 mean (each model weighs equally,
        its runs averaged first); average = PRISM p50 × R, worst = PRISM p90 × R. Why: the 21-model spread is mostly 30-year chance (q of the
        mean 0.94–1.80, inference), and the ratio of the multi-model means averages it out (median of the 21 ratios rejected).
        Denominator = LOCA2's own history, not PRISM: LOCA2 1990–2014 / PRISM = 0.89–0.97 (notebook 22), a dry bias that a LOCA2 / PRISM
        ratio would turn into a fake drying.
      - **Forecast inputs computed (2026-12-07)**: `raw-loca2/forecast_inputs_zcta.parquet` (611 city ZCTAs × 3 SSPs: PRISM p50 / p90, R,
        average, worst; workspace notebook 24 §4). Next: the `get_X` replacement below.
      - Open (2026-12-07, user's question): the PRISM p50 / p90 come from 30 points; bootstrap (notebook 24 §4f): 95% half-width p90 12–26%,
        2–7 × |R − 1|. Options not chosen: longer PRISM window (before 1991; R's baseline stays 1991–2020), GEV fit of the yearly maxima,
        or keep p90 and report its interval with the "worst" forecasts. Any change of the rule: criterion first.
      - **Checks B / M / support done 2026-12-07** (criteria and result: `docs/plan_archive.md`, "Restructuring, forecast: checks B / M /
        support"; workspace notebooks 24 §5, 31 §7): **B → A for both** (R90: 0 of 21, R50: 3 of 21 → one ratio R stays). Rain-only support
        (g < 1% of training rows nationally = outside): "average" IN; A "worst" **NOT SUPPORTED, from New Orleans only** (29–35% of its 17
        ZCTAs at or above the national p99, 586 mm); M and M_top NOT SUPPORTED (Houston, New Orleans, Miami).
        **Decided (user, 2026-12-07): A stays** (one ratio R); **New Orleans "worst" kept, flagged as rain-extrapolated**. To do with the
        prediction code (next bullet): a flag per ZCTA × SSP × scenario, `rain_extrapolated` = g < 1% (share of training rows with
        loss-month rain ≥ the forecast value, as notebook 31 §7), carried into the city result files.
      - **Joint support check, after the build** (promised with the rain-only check): the `Support` flow trained on the final 7-dim X; for every
        city ZCTA × SSP × scenario, in / out of support. Criterion first. Gated on `write_compiled` + support training.
      - Later: repeat notebook 31 §4–§6 (same rules, confirmation only) on the new build once it has rain (item 5).
      - Open (offered 2026-12-01, not done): move into notebook 24 the map-holes analysis and the LOCA2 cell-centre counts per zipcode
        (facts in `docs/data.md`; so far only from throwaway scripts, not reproducible from a notebook).
      - Rebuild note: if any input comes as a flux (kg m⁻² s⁻¹), convert with the real
        days per month of the model's calendar (the old `× 30·86400`: Feb +7.1%, 31-day
        months −3.2%).
- [ ] **Run: the city predictions** (last step of §4; gated on the retrained flows): `bin/run_cities.py` (loops `run_floody.run`)
      with our flows and forecast inputs. Hahn's `v0`/`v0_worst` results are superseded, nothing reused (old CMIP6 file; `v0_worst` inputs also hit by the
      interpolation bug, notebook 03 §2c).

### Any time
- [ ] CRS-specific subdirectory: choose its location (package submodule vs. project
      folder with notebooks), give it its own CLAUDE.md / Plan.md.
