# Plan (floody)

Workspace-level tasks: `../Plan.md`.

## Next steps (ordered, 2026-11-23)
Facts behind these steps: `docs/data.md` ("Raw data and rebuild"). **Training source = NFIP v3**
(user, 2026-11-25; replaces the Aug-2020 snapshot, decided 2026-11-23): effort goes into making v3 usable (dated CRS
class from the lists via its community numbers, zipcode checks); snapshot checks only where useful for comparison.
Items 2–3 below were written for the snapshot and need re-scoping to v3.
**Order from here (2026-12-04):** item 7 (build: check vs Hahn → `add_covariates` → `write_compiled`, then
`data.py`); 6 (ACS vintage) and 5 (PRISM) feed its covariates (4); 8e when useful; 2 for comparison only; 1 done except b (on hold).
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
5. [ ] **PRISM** (workspace notebook 35): monthly 4 km **1990–2025** (user, 2026-12-04: covers Hahn's 1990–2020, the baseline
       1991–2020 and training 2004–2025), dataset AN (`an81` to 2020, `an91` from 2021: the interpolation's climatology changes inside
       the training window; the temporally consistent LT is not published at 4 km) → `raw-prism/` (§1, `floody.prism`; **downloaded
       2026-12-04**: 432 zips, 1.20 GB, README + SHA256SUMS + `prism_months.csv`; 2025 all final); zipcode values recomputed on 2020
       ZCTAs for all years; check against Hahn's 1990–2020 `MEAN` first (criterion first). Training and forecast baseline
       both from the new zipcode means (today: two different files, notebook 31). **Same step (user, 2026-12-01):** LOCA2 ratio
       from the overlap-area-weighted mean of its cells over the ZCTA instead of the nearest cell (city files hold all cells).
       **Done 2026-12-04:** `floody.grid` (cell-area weights, zone means) + `prism.read_grid`; **order decided (user): cells averaged
       into one monthly series per ZCTA first, then yearly wettest month, then p50 / p90 (PRISM) or 30-yr mean (LOCA2)**; ZCTA means
       1990–2025 in `raw-prism/prism_zcta_months.parquet` (notebook 35 §2: 33,300 ZCTAs; 491 outside the grid = AK, HI, PR/VI, Pacific).
       Next, in order:
       c. Check against Hahn's 1990–2020 `MEAN` (notebook 35 §3, criterion agreed 2026-12-04, verbatim there): **Part 1 FAIL**
          (Hahn's centre-cell method on our files, 9,544 zipcodes with his cell count: 74.37% of rows within 0.001 mm; 75% every
          year except 2002, 42%). Next: user's code review, then locate the cause (zipcode-level vs month-level; criterion first).
          Part 2 (descriptive): area-weighted vs his `MEAN`, median |rel. diff.| 0–2% by cells per ZCTA, p90 2.5–16%.
       d. LOCA2 R(SSP) per ZCTA with `grid.cell_weights` on the city cells (`grid.edges_from_centres` of the 1/16° centres; city
          boxes = ZCTA polygons + 0.25°, so they cover), runs averaged only after the wettest-month step (notebook 24), then the
          forecast inputs (rule (a) under Restructuring).
6. [ ] **ACS vintage** (user's call): one fixed vintage (2016–20, all columns in hand, = what Hahn used) vs
       per period / newer (Census API by ZCTA). Note: the ACS 2016–20 file uses the **2010** ZCTAs (Census ACS training transcript 2023, ref. to add; our file: 33,120 codes, 197
       not among the 33,791 2020 ZCTAs, notebook 29), ACS 2017–21 is the first on 2020 ZCTAs; claims, PRISM (downloaded; ZCTA means planned) and the block file use 2020 ones.
7. [ ] **Build of the training file, with the walk-through** (user, 2026-11-24). Status at a glance: workspace
       `docs/drafts/build_scheme.md` §0; record of the walk-through, agreed criteria and results so far: `docs/plan_archive.md`.
       a. **Next:** FSF done in code (`build.read_fsf`, `add_fsf`; workspace notebook 34 §9e; **decided 2026-12-04 (user): the CSV
          `raw-fsf/Flood Risk Data.csv` for everything**, row filter, covariate and forecast). Hahn (2026-12-04): the CSV's years are 2022 / 2052 →
          forecast year stays 2052 (LOCA2 window 2038–2067 as decided). Flags `fsf_missing` (997 rows of (i)) and `fsf_no_properties`
          (579) left out by default (user 2026-12-04). **Next: ACS (item 6), in a new conversation.** Then ACS (item 6), PRISM (item 5), `add_covariates`, (check against Hahn passed 2026-12-04, workspace notebook 34 §8;
          snapshot §8c: FAIL from 3 claims of 1985–2003 without `policyCount`; `rows` now raises on such claims),
          `write_compiled` (`ZIPCODE` castable to int, `CRS_TREAT` bool, outcome > 0), then part 4 (`data.py`).
       b. **Waiting for Hahn (user):** net = 0 claims (user leans to a net > 0 cut in `build.claims` step 2, with net < 0 going too;
          Hahn's alternative: closed-without-payment code rule; open with it: outcome = net instead of paid); multi-unit files (i)/(iii).
          (Rows: per arm, user 2026-12-04 after the talk with Hahn.) Details: `docs/plan_archive.md` § Item 7.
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

## Open questions for Hahn
Check his repo first; ask only what it does not answer.
1. FSF `Flood Risk Data.csv` (now in `raw-fsf/`, from his cloud folder; = his hdf5, workspace notebook 34 §9; **years 2022 / 2052,
   answered 2026-12-04**): where it comes from (provider page, release, terms of use);
   it differs from FSF v1.2, which nb1 joined (different property data, workspace notebook 34 §9c): which one he meant to use, and why two;
   do the 1,068 zipcodes with `count_property` = 0 (all values 0) mean missing (38 of his final rows, 12 zipcodes, sit on them).
2. From reading `noah`: why `abs()` of negative payments (FEMA: uncashed, re-issued checks); was
   CRS missing → 11 (= control) intended; was the census vintage in nb4 meant to be per period (code
   uses 2016–20 for all years); the raw NFIP file's download date; how the PRISM zipcode CSV and the
   v2 `white_fraction` were made.
3. `prism_zipcode_20240911.csv`: source/tool, swapped `lat`/`long`, centroids or ZCTA
   internal points.
4. `outcome_range`: `[-1, 6]` (scripts) or `[0, 6]` (`causalflow.ipynb`)?
5. Treatment: why `CRS_TREAT` (class ≤ 9) rather than Cano's score ≠ 11?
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
- [ ] **Unpaid claims**: the outcome is the loss given that something was paid (20.5% of 2004–2025 v3 claims unpaid, 3.5% of all
      because below the deductible); CRS can change which claims are paid, so part of its effect is not seen. Possible later
      extension (Hahn): add the deductible back or use the total reported damage. Also: payments not adjusted for inflation (Hahn: conservative).

- [ ] **Hurricanes / tropical cyclones** drive the worst floods in Miami, Cape Coral, Houston and
      New Orleans, and are what matters most for a flood study. CMIP6 models fall short of the most
      extreme daily values at Miami (Pierce et al. 2023 attribute it, tentatively, to poorly simulated
      strong hurricanes; workspace ref. [6]); statistical downscaling (LOCA2 or NEX) cannot add what
      the GCM lacks. State it as a limitation of the forecast covariate (projected change in
      hurricane-driven extremes = least reliable part).

- [ ] **Data availability**: claims = OpenFEMA NFIP snapshot (Aug 2020, from Hahn; the current v3
      dataset is public, ref. [8]); FSF v1.2 not open access (ref. [10]); PRISM free with citation
      (ref. [9]); LOCA2 per-model CMIP6 licences (CC BY-SA / BY-NC-SA). State what can be shared
      (zipcode × month aggregates?) after checking the OpenFEMA terms.

## Data
- [ ] FSF `avg_risk.2022` ≠ Cano `avg_risk_score_all` (notebook 05 §4, 89.6% of training
      zipcodes differ, mostly by < 0.1, extremes up to ±10). Find out why (rounding /
      different FSF release / zero = missing) — matters only if the avg score is chosen as
      the flood-risk covariate; Questions for Hahn (2).

## Known bugs (found by reading the code; not yet reproduced)
- [ ] `flood_saving` loads `support.control` for **both** `support_control` and
      `support_treated` (`src/floody/floody.py`) → treated support is never checked.
- [ ] Recompute city predictions — gated on retrained flows and the LOCA2 inputs.
      Hahn's `v0`/`v0_worst` results are superseded (old CMIP6 file; `v0_worst` inputs
      also hit by the interpolation bug, notebook 03 §2c).
- [ ] `CityZipcodes()` lists contain duplicates (Cape Coral: 35 entries, 28 unique =
      rows of `floody.capecoral.v0.hdf5`): find where they are dropped; check other lists.

## Restructuring (gated on workspace step 3)
- [ ] Move the remaining callers of `FEMA.prepare_train_test` to `FEMA.prepare`, then
      remove it: `bin/causalflow/{causalflow,validate_flow,validate_support}.ipynb`,
      `doc/nb/support.ipynb` (Hahn's, Della paths). Studies are now journal files
      (`causalflow.study`); Hahn's SQLite studies hold old-sbi pickles anyway.
- [ ] `bin/causalflow/validate_flow.ipynb`: `_validate` now needs `outcome_range` and
      returns `(alpha, ecp)` correctly (workspace Plan §3a); update the calls. Its old
      plots were reflected about the diagonal (swapped TARP outputs).
- [ ] CRS-specific subdirectory: choose its location (package submodule vs. project
      folder with notebooks), give it its own CLAUDE.md / Plan.md.
- [ ] `flood_loss` / `flood_saving`: stop reloading flows on every call; take model
      paths as arguments.
- [ ] **Treatment definition** (decision for the user): built today = binary `treated` (class ≤ 9 on the date of loss, dated
      history), rows per arm (2026-12-04); alternatives: class as continuous treatment (scenario C), Cano's "in CRS" (class 10 included; entry
      dates known). History of the question: `docs/plan_archive.md`.
- [ ] **Flood-risk covariate**: Cano `avg_risk_score_all` vs floody `flood_risk100`
      (static FSF 2022 per zipcode) — choose and document. `risk100` labels checked
      (notebook 05: nesting and future > current hold); the avg score differs from Cano's
      (see Data).
- [ ] Reconcile `outcome_range` (`[-1, 6]` vs `[0, 6]` in log10 claims).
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
      - **NEXT: compute the forecast inputs** for the 611 city zipcodes: PRISM p50, p90 (1991–2020, PRISM file per item 5) × R(SSP),
        LOCA2 cells area-weighted over the ZCTA (item 5). New section of notebook 24.
      - Later: repeat notebook 31 §4–§6 (same rules, confirmation only) on the new build once it has rain (item 5).
      - Open (offered 2026-12-01, not done): move into notebook 24 the map-holes analysis and the LOCA2 cell-centre counts per zipcode
        (facts in `docs/data.md`; so far only from throwaway scripts, not reproducible from a notebook).
      - Rebuild note: if any input comes as a flux (kg m⁻² s⁻¹), convert with the real
        days per month of the model's calendar (the old `× 30·86400`: Feb +7.1%, 31-day
        months −3.2%).
