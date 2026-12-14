# floody: data facts, checks and decisions

Moved from `floody/CLAUDE.md` § Data on 2026-12-04 (verbatim; to keep the auto-loaded CLAUDE.md small). Read the part that
touches the task. New facts about inputs go here; code facts stay in `CLAUDE.md` § Code.

- **Local copy (2026-11-18): workspace `data/floody/`** (git-ignored, outside the repos):
  all processed `floody.*.hdf5` files, `ACS2016_20new.csv`, per-city result files
  `floody.<city>.v0[_worst].hdf5`. Missing: the trained flows/supports.
  **`tl_2022_us_zcta520/`** (downloaded by the user 2026-11-19, unzipped to
  `data/floody/tl_2022_us_zcta520/`): Census TIGER/Line 2022 shapefile of 2020-census ZIP
  Code Tabulation Areas, `https://www2.census.gov/geo/tiger/TIGER2022/ZCTA520/tl_2022_us_zcta520.zip`
  (URL as proposed in session; file metadata dated 2022-09-29). 33,791 ZCTAs (= the PRISM
  zipcode-point count), EPSG:4269 (NAD83 lon/lat), polygons + `ZCTA5CE20` (string, leading
  zeros), `ALAND20`/`AWATER20` (m²), `INTPTLAT20`/`INTPTLON20` (internal point, strings).
  Used by `read_zipshape` → `run_floody` interpolates the CMIP6 forecast at the internal
  points. ZCTA ≠ USPS ZIP (block-based approximation; PO-box/single-entity ZIPs have none). `floody.fema.compiled.hdf5` has 74,288 rows (same count as the
  Cano file) with `ZIPCODE`, `YEAROFLOSS`, `MONTHOFLOSS`, lat/lon, `CRS_TREAT`,
  `CRS_SCORE`; no community column.
- Checked 2026-11-18 (workspace `notebooks/02_cano_data.ipynb` §5–6): `fema.compiled` is the
  Cano & Hahn file **row for row, same order** (outcome + 7 covariates agree 100%), plus
  identifiers. Built by `bin/data/fema_compiled.ipynb` from Hahn's
  `zipcode.fema.fsf.acs.rainfall.csv` (received 2026-11-19 with a `.v2` variant, both in
  `data/floody/`; v2 has 4 extra white-fraction columns; compared in workspace notebook 04): `CRS_SCORE` = Cano's
  `communityRatingSystemDiscount` (looks like the CRS class, 11 = not in CRS, non-integer
  values = averaged); `CRS_TREAT` = that CSV's `crs_treat` cast to bool. It differs from
  Cano's "treated = score ≠ 11" on 2,083 rows (all with score in [10, 11)). "Cano's" rule = the one in Hahn's upstream CausalFlow
  scripts on the Cano file (`bin/flow_optuna.py`), not read from the paper (checked 2026-12-10).
  **`crs_treat` rule (notebook 04 §4, pre-registered, supported):** mean over the row's
  claims of "CRS class ≤ 9" (a real discount; class 10 = in CRS, no discount); 4,052 rows
  (5.5%) are fractional = mixed rows, holding 462,972 of the 844,194 claims behind the file's rows (54.84%; workspace notebook 34 §5c,
  snapshot claims, 2026-12-04). So floody `CRS_TREAT` = "≥ 1 claim with a discount",
  Cano = "≥ 1 claim in a CRS community" (class 10 included).
  Upstream CSVs (notebook 04 §1–2): v2 = v1 + 4 white-fraction columns, otherwise
  identical; **v2 is the source of `fema.compiled`** (all 15 columns 100%, same order). `latitude`/`longitude` have NaNs; if coordinates are needed later and no other
  file has them, derive them from `ZIPCODE` (e.g. ZCTA centroids).
  Structure (2026-11-19, notebook 02 §7): one row = one (zipcode, year, month), no
  duplicates; 14,729 zipcodes, 2004–2020; rows per zipcode median 3, max 69 (only months
  with claims appear — inference). Flood-risk + census covariates are **static per
  zipcode** (the §4 value-proxy coincides exactly with `ZIPCODE`): within a zipcode only
  rainfall, outcome and treatment vary. Years are fairly even (largest 2011, 9.2% of rows).
  ~1,500 zipcodes switch arm over time (both treatment definitions).
  **What a row is** (from the upstream CSV header + 3 sample rows printed in
  `bin/data/fema_compiled.ipynb`): an aggregate of NFIP claim records (OpenFEMA field
  names) per (zipcode, year, month); `amountPaidOnTotalClaim_per_policy` =
  `amountPaidOnTotalClaim` / `policyCount` (checked on the 3 rows) = payout per claimed
  policy, i.e. loss severity *given* a claim, not per policy in force. **`policyCount` = insured units of the policy** (OpenFEMA field
  list, read 2026-12-07, workspace ref. [8]): "Insured units in an active status"; an RCBAP (condominium master policy) is one contract
  insuring many units. So for a multi-unit claim, paid / `policyCount` = loss per *insured* unit of the building, not per unit that
  claimed or was damaged; no v3 field gives the damaged units. In the data (workspace notebook 26 D, 2026-12-07, Hahn's selection 2004–2025):
  `policyCount` = `numberOfUnits` in **all 17,348 multi-unit claims** (all condominium codes A / H / L) → their `policyCount` is the whole
  building's unit count. Single-unit claims: `numberOfUnits` = 0 in 76,812 (almost all code N), > 1 in 36,181 (25,138 N, 3,309 A, 3,357 L,
  4,376 U; not looked into). Multi-unit claims are concentrated in 2022 (2,918) and 2024 (5,077).
  Where (notebook 26 D map, 2026-12-08; `out/26_multi_unit_by_{zipcode,state}.csv`): 898 of 19,136 zipcodes; FL 61% of them (5.0% of
  FL claims, 60% of FL units, 18% of FL money; mostly the Gulf coast Tampa–Naples and the southeast coast), NJ 9%, then TX, AL, SC, NC,
  LA, NY, MA; median 4 per zipcode, up to 605. Share of units also high in AL (57%), SC (47%), MA (37%), HI (79%, 95 claims).
  **Three files (2026-12-09, user after the talk with Hahn and Cano: leaving the multi-unit claims out may bias the city predictions):**
  (i) per insured unit (Hahn), (ii) per claim (a multi-unit claim counts as one), (iii) without the multi-unit claims; preferred source
  = the number of damaged units, if OpenFEMA answers (question sent 2026-12-08). Effect on the outcome (workspace notebook 34 §15b, 2026-12-09):
  all rows nearly equal (median log10 4.16 / 4.17 / 4.17); the 2,240 rows holding a multi-unit claim: median 4.09 (i), 4.65 (ii), 4.62 (iii);
  (ii) / (i) = policies / claims, median 3.2, up to 1,090 (§7); rows above log10 6: 8 / 10 / 8. `primaryResidence`
  (0.667) and the CRS column look averaged over the claims → non-integer CRS values
  (7.5% of rows) = claims from communities of different class mixed in one row
  (inference). The aggregation code is `noah/nb/0` (cell 5 flag class ≤ 9; cells 15–22 group and `aggregate(np.mean)`), replayed
  in workspace notebook 07; mixed rows of the final file counted in workspace notebook 34 §5c (2026-12-04).
  Far rows (notebook 02 §9, 2026-11-19): 248 rows (0.33%) lie > 100 km from their zipcode
  (PRISM zipcode points; median row distance 4.9 km). Types seen: leading-zero zipcode
  loss (NE properties under TX/OK/NE zipcodes, e.g. 77581 ↔ 07758; post-hoc 13/18),
  NJ zipcodes with Jersey-Shore locations in Sandy (mailing address? guess), and bad
  coordinates with a plausible zipcode (75638 → South China Sea). Handling: user decision.
  Notebook 04 §3: for informative one-location far rows, `state` follows the location in
  13/32 (all NE storm-month cases incl. the leading-zero ones → zipcode wrong) and the
  zipcode in 18/32 (coordinates wrong, or `state` derived from the zipcode — undecidable);
  verdict "mixed". Size-aware rule (§9 step 3): distance > 3 r + 8 km (r from ACS land
  area, sq mi → km²) flags 672 rows (0.90%), incl. all 248 > 100 km; new ones cluster in
  storm months (Sandy, Ivan, Katrina, Irene/Lee). Decision: flag + exclude by default.
  lat/lon in `fema.compiled` are per row (rounded to 0.1°, differ between rows of one
  zipcode), from the claims; 25 rows NaN.
  Other inputs (structure looked at 2026-11-19):
  `floody.acs_census.hdf5` = 32,713 zipcodes × (income, population, renter, educated,
  white) from `ACS2016_20new.csv` (ACS 5-year 2016–2020 export, built by
  `bin/data/census.ipynb`). Checked (notebook 03 §1): the training census covariates are
  **identical** to it on all 14,729 training zipcodes (none missing), despite the upstream
  CSV labelling them `2018.*`. `get_X` uses the same values for every forecast year
  (census held fixed to 2052 — modelling choice, not a bug).
  **ACS from the Census API (2026-12-04, workspace notebook 34 §10):** release 2020 (= Hahn's export, 33,120 ZCTAs) with the
  variables of `floody.acs.VARIABLES` reproduces `floody.acs_census.hdf5` exactly on all 30,563 ZCTAs in both. Hahn's file has
  2,150 more: no median income in the ACS (API −666666666), stored as income **0** (his `census.ipynb` income mask did not drop
  them); his nb4 drops income-0 rows, so none is in the training rows. The other 407 ZCTAs of the export (no population 25+) are
  dropped by both. Missing incomes per release: 2,556 (2016–20), 923 (2007–11).
  **Education in release 2011 (2026-12-07, notebook 34 §10d):** no B15003 before release 2012; B15002 (by sex, _015–018 + _032–035
  over _001) gives the same population 25+ and bachelor's-or-more counts as B15003 in every ZCTA of release 2012 (PASS). The
  education question changed in 2008 (ACS Subject Definitions, workspace ref. [21]), so release 2011 has one old-question year
  (2007); the four degree boxes exist in both versions.
  **Releases 2011–2024 downloaded (2026-12-07, notebook 34 §10e, `raw-acs/`):** 33,120 ZCTAs per release up to 2019 (2010 ZCTAs),
  33,774 / 33,772 from 2021 (2020 ZCTAs); ZCTAs without median income grow from 923 (2011) to 3,225 (2024). Same variable labels in
  every release; income in dollars of the release's last year. Release 2025 not yet in the API. Release per loss year confirmed with
  Hahn (user, 2026-12-07); he had used only the latest release to avoid an inflation adjustment.
  **2010 → 2020 ZCTAs (2026-12-07, notebook 34 §10f):** the relationship file has land areas only. Rule A (largest land overlap):
  of the 79,952 rows 2004–2018 (file (i)) 12.2% sit on unchanged ZCTAs (G1, same code ≥ 99% both ways), 62.8% G2 (90–99%), 24.5% G3
  (one 2010 ZCTA > 50%), 0.6% G4. Check release 2020 converted vs 2021, scaled by the 2019→2020 change: PASS (Q ≤ 1.41 in G2/G3).
  Population changes more from release 2020 to 2021 than from 2019 to 2020 even on unchanged ZCTAs (median 2.6% vs 1.1%; cause not
  checked).
  **Inflation (user with Hahn, 2026-12-07):** ACS income and losses both adjusted; replaces "income nominal" below. Agreed (user,
  2026-12-07): index **R-CPI-U-RS** (BLS, all items, annual average = the file's `AVG` column as published; Census's index for ACS
  income, workspace ref. [22]; file `raw-bls/r-cpi-u-rs-allitems.xlsx`, ref. [23]; read by `build.read_cpi`), **base year 2024**
  (release 2020–24 needs no adjustment, nor do forecast inputs taken from it); income × I(2024) / I(release's last year), losses ×
  I(2024) / I(year of `dateOfLoss`) (v3 has only `mostRecentPaymentDate`, the last payment, not used). A consumer price index: the
  adjusted outcome means "what the money would buy in 2024", not "the damage repaired at 2024 prices" (a construction cost index
  would be another decision). Not used: the Census "Annual Index Value…" file (ref. [24]) = CPS ASEC series, C-CPI-U from 2000.
  File layout (notebook 34 §10g): Dec 1977 = 100; monthly + `AVG` 1978–2025; one decimal up to 2018 (`AVG` within 0.05 of the
  month mean), three from 2019 (`AVG` = month mean); Oct 2025 missing (`-`, lapse in appropriations), the 2025 `AVG` (474.994)
  matches October filled with the geometric mean of Sep and Nov (474.991), not the 11-month mean (474.682). Factor to 2024: 1.670
  (2004) … 1.215 (2020), 1.072 (2022), 0.974 (2025). **Nominal coverage caps** (user, 2026-12-07: limitation, data unchanged):
  NFIP limits are nominal (residential $250k building / $100k contents, from memory, source not yet checked), so in 2024 dollars
  the cap falls over the window and early losses can exceed it after adjustment; no `at_cap` flag for now.
  **Decisions (user, 2026-12-04, Plan item 6):** census per loss year from the 5-year release whose centre year is nearest
  (2004–2008 → 2007–11, 2023–2025 → 2020–24); income nominal (**superseded 2026-12-07**: income and losses inflation-adjusted, above).
  Releases in `raw-acs/` (README + SHA256SUMS). Hahn's answer on his single release: see "Release per loss year confirmed" above.
  **Join on the rows (2026-12-07, `build.add_acs`, workspace notebook 34 §12):** release = loss year + 2 clipped to 2011–2024; rows with
  any census covariate missing left out (user 2026-12-07, Hahn's dropna): (i) 884 rows / 6,201 claims, every one of them without median
  income (94 without any value for their ZCTA in their release). Rows on releases ≤ 2020: same code 99.0%, `acs_match_share` median 0.972.
  **Losses in 2024 dollars (2026-12-07, `build.in_base_dollars`, notebook 34 §13):** (i) paid 75.65 → 101.69 bn, median outcome per row
  10,810 → 14,538. Largest outcome as published exactly 1,000,000 (5 rows); in 2024 dollars 9 rows exceed 10⁶ (max 1,614,913, a 2005
  loss), above the training prior's log10 upper bound 6.
- **Our training files (2026-12-07):** `build/floody.fema.v3.i.hdf5` (105,253 rows) and `build/floody.fema.v3.iii.hdf5` (104,930), from
  `floody.build` in workspace notebook 34 (full run, §15), reproduced byte for byte by floody `bin/data/build_fema_v3.ipynb` (2026-12-09,
  the build notebook since); `.ii.hdf5` (file ii, 2026-12-09) has the rows of (i); columns, inputs and checksums: `build/README.md`. Control rows have class 10
  (`cls_*`), not Hahn's 11; ACS 5-year 2021–25 not in the API on 2026-12-07 (rebuild once out).
  Scale of the rain covariate: `mean_monthly_rainfall` 0–1,456 mm, mean 214, SD 113 (file (i), control arm, training part of the
  event split with seed 1, 54,229 rows; workspace notebook 06 §5, cell output).
  `floody.prism.precip.hdf5`: `ZIPCODE` + one point per zipcode (33,791, all FEMA zipcodes;
  ≈ ZCTA points, median 0.004° from the internal points, 6,654 > 0.01°) — **labels swapped
  in the file (from the raw PRISM CSV): `lat` holds longitudes, `long` latitudes**. Fixed on
  load (2026-11-20): `Precip` renames them to `latitude`/`longitude` by value (|value| > 90 =
  longitude; raises if undecidable), so a corrected file also works. Plus yearly
  precipitation columns.
  **Decided 2026-11-23: forecast precipitation will come from LOCA2** (CMIP6 downscaled
  with LOCA, Pierce et al. 2023; supersedes NEX-GDDP-CMIP6, chosen 2026-11-20; reasons:
  PresRat preserves each model's change ratio, up to 10 members per model — workspace refs
  [5]–[7]); the current
  CMIP6 file below is kept only as the record of Hahn's results. Hahn's preprocessing repo
  (`noah`) and the raw NFIP snapshot are now in hand: see "Raw data and rebuild" below.
  **LOCA2 values and maps (2026-11-30; criteria agreed first, verbatim in workspace notebooks 22 and 24).**
  - Values check of the 550 files (notebook 22): verdict **FAIL** by the agreed rule, not re-cut; all 12 flagged files
    **kept** (user). Time axis, missing cells, zipcode coverage (nearest valid cell ≤ 4.3 km), dead/frozen data,
    duplicates, historical/PRISM and future/past ratios: all PASS. Flagged: month order in 9 files of 2045–2074
    (KACE-1-0-G 4, ACCESS-ESM1-5 5; 1 FAIL, 8 ambiguous) — follow-up: mislabelled months refuted for all 9 (LA cycle
    unshifted vs the same run's 2015–2044); probably a later Florida wet season (inference). And 3 single Houston
    months of 2513–3311 mm, with high neighbouring cells. LOCA2 1990–2014 / PRISM, median per city: 0.89 (Houston) –
    0.97, always < 1 (ratios cancel a constant offset).
  - Not checked: whether projected changes and extremes are right.
  - Spatial coherence, zipcode pairs 5–10 km (notebook 24 §1): same wettest month as often as in PRISM: PASS in 6 cities,
    **ambiguous** in New Orleans; q90 ratio smooth between neighbours: PASS in 7, although the model at q90 differs in
    57–93% of pairs.
  - City maps (notebook 24 §2; settings agreed, descriptive): S = mean over 30 years of the year's wettest month; PRISM
    1993–2022 × model ratio (2038–2067 / 1993–2022); 21 models / 54 runs common to the three SSPs, runs averaged within
    each model; median = central, q90 = worst, per zipcode; nearest valid cell to the Census internal point (no
    interpolation); old inputs with fixed interpolation. Wettest month of 2022 / its 1993–2022 mean, median zipcode: 0.44
    (LA) – 1.37 (Cape Coral) (0.45–1.40 if the rain is averaged over the city first). Central change, city medians: −8 to
    +20 mm (−2.6% to +9.0%), baseline switch 2022 → 30-yr mean 46–127 mm. Every city × SSP has at least one drier model and
    the models' p10–p90 includes no change in 20 of 21 cases (not New York ssp585); models getting wetter: 18–20 of 21 in
    New York, 7–18 elsewhere; SSPs not ordered. Do not compare Hahn's % change with LOCA2's: his change is additive in mm,
    his % depends on the 2022 baseline. Worst: 1.1–3 × smaller than Hahn's "max"; the PRISM wettest month exceeds it in
    23–40% of the years (average year in a wetter model, not an extreme month). Hahn's "average" exceeds his "max" in 13 of 28
    Cape Coral and 7 of 81 Miami zipcodes. mm colour scales of a figure are shared (Hahn's "max" saturates). Reassessed
    2026-12-01: notebook 24 §2.1, `notebooks/out/24_reassessment.csv`. Training covariate = PRISM rain of the month of loss
    (`noah/nb/3`), forecast = wettest month of a year: different quantities. Check (notebook 31, pre-registered, source and
    gate changed once after a failed gate, before any result): **AMBIGUOUS** — loss-month rain / wettest month of that year: median
    0.908 (0.878–0.941), loss month is the wettest in 43.9% (41.5–46.2%) of 74,288 rows. Limit: it compares with
    the wettest month of the *same* year, not with the forecast input (30-yr mean), so it does not say whether that input is too wet or too dry. Forecast inputs tested directly (notebook 31 §4, 2026-12-03,
    pre-registered, Hahn's rows, raw `MEAN` 1991–2020): share of training rows with loss-month rain below the zipcode's L (mean of the
    other 11 months) 9.3% (8.1–10.6%) → LOW; below W (mean of the wettest month) 57.0% (53.7–60.6%) → TYPICAL. **W = a typical flood
    month → "average"**; L is too dry; "worst" must be higher than W (open). Typical loss month = 2.3 × L, 0.92 × W (medians). "Worst" candidates (§5, pre-registered, same rule):
    below p80 of the 30 yearly wettest months 72.7% (69.2–76.3%), below p90 82.9% (79.5–86.0%): both AMBIGUOUS (SEVERE needs lower end ≥ 80%);
    **"worst" = p90, the user's choice (2026-12-03), not a pass of the rule.** "Average" then checked as p50 (§6, pre-registered): 52.8% (49.5–56.4%) below → TYPICAL → **"average" = p50, "worst" = p90** of
    the 30 yearly wettest months (1991–2020), replacing W. 2052 change (notebook 24 §3, pre-registered, 2026-12-04): **one ratio per model, of the mean of the
    yearly wettest months, for both p50 and p90** — a percentile's own ratio is noise-dominated (q = within-model run SD / between-model SD
    ≥ 1.00 for p90 in all 21 city × SSP cases). The mean's q is 0.94–1.80 too: the 21-model spread is mostly 30-year chance (inference). The mean's ratio is also the less noisy one (§3.1): within-model run SD of p90 / of the mean ≥ 1.3 in 20 of 21
    cases (1.18–1.97); one run's chance difference ≈ ±6–20% (mean), ±10–30% (p90), larger than the central changes (−3% … +9%). **Combination over models (user, 2026-12-04): one ratio per zipcode and SSP = ratio of the multi-model means** (each model weighs equally, runs averaged first), so one "average" and one "worst" per SSP, no band over models; the denominator is LOCA2's own 1991–2020, not PRISM (LOCA2 / PRISM 0.89–0.97 would read as a drying). **Forecast inputs per ZCTA (2026-12-07, workspace notebook 24 §4):**
    `raw-loca2/forecast_inputs_zcta.parquet` (611 city ZCTAs × 3 SSPs; LOCA2 area-weighted over each ZCTA's 1/16° cells, 2–6 cells per ZCTA
    by city median; 11 coastal ZCTAs partly over sea cells). R median per city and SSP 0.96–1.10; ZCTAs of a city within ±0.04. LOCA2 / PRISM
    of the 1991–2020 mean wettest month (area-weighted both): 0.82–0.84 New Orleans, Houston; 0.92–0.96 Miami, Cape Coral, Chicago;
    1.00–1.01 Los Angeles, New York. Sampling uncertainty of the PRISM baseline (notebook 24 §4f, bootstrap over the 30 years, same years
    for a city's ZCTAs, descriptive): 95% interval half-width, median ZCTA, p50 9–28%, p90 12–26% of the estimate (Los Angeles largest),
    vs |R − 1| 3–10%.
    Own ratios for p50 / p90 (notebook 24 §5, 2026-12-07, pre-registered): R50, R90 (multi-model, built like R) do not separate from R
    beyond 30-year chance (D90 0 / 21, D50 3 / 21 cases) → **one ratio R for both**; descriptively the tail leans wider (R90 > R in
    17 / 21). Rain-only support (notebook 31 §7): forecast "average" inside the training rain; "worst" (p90 × R) in New Orleans reaches
    the national p99 of loss-month rain (586 mm) → NOT SUPPORTED by the agreed rule there only; the window max (× R_max, or × the
    largest model ratio) is outside in Houston, New Orleans, Miami. **Decided (user, 2026-12-07): A stays** (R for p50 and p90; uniform
    scaling stated as a limitation); New Orleans "worst" kept, flagged `rain_extrapolated` (g < 1%).
    Hahn's `fema.compiled` rain = raw `MEAN` (zipcode mean of 1/24° cells) exactly; `floody.prism.precip.hdf5` (used by `get_X` and the maps) is a different file, 90.5% of rows within 10%.
  - Holes in the city maps: zipcodes not in `CityZipcodes` (hard-coded by Hahn). All 611 listed zipcodes have PRISM, FSF, ACS,
    income > 0. 23 zipcodes lie in enclosed holes: 16 lack FSF and/or ACS or have income 0, none lacks PRISM, 7 have everything and
    are just not listed (77081, 77091, 77507, 77547, 33966, 33967, 11412), 3 of those 7 also have training rows.
  `floody.cmip6.precip_forecast.hdf5` = 28,800 lat/lon grid points × `precip.<year>.<month>`
  (every year 2022–2052) × 36 CMIP6 models, mm/month (×30·86400); 1.5° common grid, so
  regridded by whoever built `cmip6_data.npy` (CMIP6 output is on each model's own grid,
  `grid_label` gn/gr). What a CMIP6 run is (refs [1–3] in workspace `docs/references.md`):
  model (`source_id`) × experiment (`experiment_id`: `historical` 1850–2014, then one
  ScenarioMIP scenario 2015–2100, e.g. `ssp245`) × member (`variant_label` r·i·p·f; future
  runs normally keep the realization of their historical parent). `pr` = monthly-mean
  precipitation flux, kg m⁻² s⁻¹. Unknown for our file: the scenario(s), the member per
  model, the model list, the regridding — ask Hahn. Index from 1850 in
  `forecast_precip.ipynb` fits historical + one scenario spliced (inference). The committed
  `forecast_precip.ipynb` writes only 2022/2030/2035/2040/2052 → local file made by a
  different version. City result files `floody.<city>.v0[_worst].hdf5`: per-zipcode
  forecast inputs (2022, 2052) + `flood_loss`/`crs_saving` (± sig), no zipcode column;
  rows = `read_zipshape(CityZipcodes(city))` order (static covariates match 100%).
  **Interpolation-bug impact (notebook 03 §2c, 2026-11-19, pre-registered, "supported"):**
  the old method at ZCTA internal points reproduces every stored `precip.2052` (< 1e-4);
  fixed − old, median |Δ|/σ_models (spread of the 36 CMIP6 models): "average" (`v0`)
  0.02–0.10 in all 7 cities → negligible; "max" (`v0_worst`) 0.77–0.99 → material in
  Houston, Cape Coral, LA (+127 mm/month median), NYC; Chicago 0.04 (§2d, descriptive, no
  stored file: Miami 0.52, New Orleans 0.43; raw CMIP6 node maps in §2d). So `v0_worst`
  losses/savings rest on wrong inputs; `v0` inputs are fine. PRISM zipcode points ≈ ZCTA
  internal points (median offset ~0.001°, 24/611 city zipcodes > 0.01°; all of those
  still reproduce, so the offset is PRISM's, not Hahn's points).
  Additive vs multiplicative change (notebook 03 §2e, descriptive): "average" (get_X
  structure) differs by ≤ 0.21 σ_models median (≤ 6% relative) in all cities; "max" with
  equal 5-yr windows (PRISM 2018–22; models 2022–26 → 2048–52) mostly small but LA −17%
  and NYC +66% (additive 105 vs multiplicative 176 mm/month, because the models' baseline
  max 484 > future max 341): 5-yr pooled maxima are noisy (future max below baseline max).
  `flood_risk100` = First Street 2022 `risk100` per zipcode (one static value per zipcode),
  whereas Cano uses `avg_risk_score_all` (= `flood_risk_avg_score`). **Decided (user, 2026-12-10): `flood_risk100`** for the build
  (only it has a 2052 value in `Flood Risk Data.csv`; record: `docs/plan_archive.md` § Flood-risk covariate).
  **FSF file (workspace notebook 05, 2026-11-20, pre-registered):** 31,977 zipcodes, no
  NaN/duplicates, all 14,729 training zipcodes present (25 with `risk100.2022` = 0).
  `risk{5,100,500}` = percent (0–100) of properties flooded in the 5/100/500-yr flood.
  Labels are consistent: nesting 5 ≤ 100 ≤ 500 holds in every zipcode (H1 supported), and
  the `.2052` columns are the larger ones in ~95% of changed zipcodes (H1b consistent;
  median change +0.2–0.3 points). FSF years of this file: **2022 / 2052** (Hahn, 2026-12-04; v1.2 is 2020 / 2050).
  `avg_risk.2022` (scale 1–10, but min 0 in the file) ≠ Cano's `avg_risk_score_all`: equal
  within 1e-6 in only 10.4% of training zipcodes (H2 verdict "different release"); median
  difference +0.02 (IQR −0.01…+0.08) but extremes −10…+8.4. Cause not established.
  **Raw input found (2026-12-04, workspace notebook 34 §9):** `raw-fsf/Flood Risk Data.csv` (from Hahn's cloud folder) is the
  hdf5's source: same 31,977 zipcodes, same order, 7 columns identical under Hahn's mapping (F0). It is **not** FSF v1.2 (nb1's
  `raw-fsf/Zip_level_risk_FEMA_FSF_v1.2.csv`, moved from `raw-fema/` 2026-12-04; columns labelled 2020 / 2050): per-column agreement 15.7–20.3%, differences up to
  100 points, 30,477 common zipcodes (1,500 / 1,685 on one side only) (F1, verdict "different releases"; a misread cut column
  name would also give this, not separated). Hahn's nb1 join and his training column therefore use two FSF files.
  **Self-consistency (34 §9c):** in both files % = 100 × count / `count_property`, the ten Flood Factor counts sum to
  `count_property`, `avg_risk_score_all` = their weighted mean, `pct_fs_fema_difference_2020` = FS 100-yr % − FEMA zone % (100%
  of zipcodes): column meanings and Hahn's reading of the cut names confirmed by values. The files count different properties
  (equal `count_property` in 19.4% of common zipcodes) → different vintage. CSV: 1,068 zipcodes with `count_property` = 0, no NaN;
  v1.2: no zero, 5,507 NaN cells. **Coverage (34 §9d):** Hahn's v1.2 filter dropped 1,604 of his 87,816 nb0 rows 2004–2020 that had
  a CSV value; our rows (i): 108,443 in both files, 1,850 only CSV, 822 only v1.2, 176 neither.
- **Raw data and rebuild (2026-11-23).** One folder per source in `$FLOODY_DATA`, each with `README.md`
  (source, URL, date) and `SHA256SUMS`: `raw-fema/` (claims, Hahn's PRISM zipcode CSV, ZCTA–county
  file, OpenFEMA field list, FEMA NFIP Community Layer 2024v1 = community boundaries, 2026-12-02), `raw-census/` (2020 ZCTA–block file), `raw-fsf/` (First Street: Hahn's `Flood Risk Data.csv` and FSF v1.2, 2026-12-04), `raw-loca2/` (CA bundle; `pilot/` city
  boxes; `city_boxes.json`; file lists `filelist_ssp{370,245,585}.csv`, notebook 14; `cities/`: city boxes of
  all 550 files of the three lists in one flat folder + job log, checked PASS, notebook 14 §6 (ssp370, 2026-11-26) and
  §8 (ssp245, ssp585, 2026-11-30)), `raw-prism/` (monthly 4 km precipitation zips 1990–2025 as downloaded, 432 files, 1.20 GB, 2026-12-04, workspace notebook 35 §1: dataset AN, `an81` M3 to 2020, `an91` M3 from 2021 — the interpolation's climatology changes in 2021, inside the training window; temporally consistent LT not published at 4 km; 2025 final). **ZCTA means** (2026-12-04, notebook 35 §2): `raw-prism/prism_zcta_months.parquet`, area-weighted (`floody.grid`,
  GRS80 cell areas; summed weights = ZCTA area in EPSG:5070 within 0.036%), 33,300 ZCTAs × 432 months; 491 ZCTAs outside the grid
  (AK, HI, PR/VI, Pacific); 81 coastal ZCTAs partly over nodata cells (`frac` ≥ 0.61, never 0). **Hahn's 1990–2020 file**
  (`raw-fema/rainfall_PRISM.zipcode_year_month.csv`, 27,428 zipcodes × 372 months): raster zonal statistics, plain mean of the cells
  whose centre is inside (`AREA` = whole cells, `SUM / MEAN` = count), boundaries unknown (27,265 of his codes are 2020 ZCTAs, 9,544 with
  our cell count). His rule on our files (§3, criteria verbatim there): Part 1 FAIL, 74.37% of rows within 0.001 mm; per zipcode 811
  agree ≥ 99%, 5,975 in all months but Apr–Sep 2002, 394 also not Dec 2012, 2,294 ≤ 10%, 70 in 10–50% (§3e, §3f AMBIGUOUS). Creation
  dates (§3g, REFUTED 2026-12-07): Apr–Sep 2002 re-released by PRISM 2026-10-29 (`an81/r2608`; the only 1990–2020 months created
  after 2024-09-11); Dec 2012 not re-released (2015-09-08, as 135 agreeing months): its cause is open. Part 2
  (descriptive): our area-weighted vs his `MEAN`, median |rel. diff.| 0–2% by cells per ZCTA, p90 2.5–5.8% (16% above 50 cells).
  - **Hahn's pipeline** = workspace `noah/` (`changhoonhahn/noah`, read-only): `bin/make_catalog.py::fema_catalog`
    (raw claims → `fema.trimed.csv`: CRS missing → 11; `abs()` of building/contents payments — negative =
    uncashed re-issued checks per FEMA; total paid = building + contents, ICC excluded (Hahn: ICC is the cost of reducing
    future losses, not a loss); no inflation adjustment (Hahn: conservative; our build adjusts, user with Hahn 2026-12-07); window from 2004 (Hahn: ACS unreliable before); keep state present,
    paid > 0, coverage > 0 → outcome = loss per *paid* claim; removes 22.7% of claims as unpaid) → `nb/0`
    (drop missing/odd zipcodes; zipcode × year × month rows; `crs_treat` = mean over claims of class ≤ 9;
    lat/lon = mean of claim coordinates; payouts and `policyCount` summed) → `nb/1` (FSF "Climate Risk
    Statistics" v1.2 zip file → `avg_risk_score_all`, `pct_fs_risk_*`; rows without FSF dropped) → `nb/2`
    (three ACS Social Explorer exports; rows need all three) → `nb/3` (PRISM zipcode × month `MEAN`, 1990–2020;
    10.7% of rows dropped) → `nb/4` (years > 2003; **every period takes the ACS 2016–20 ("2018.") columns**, in every commit since
    d0b15cf; **intended** (Hahn, answered 2026-12-07: the latest release for all years avoids an inflation adjustment)). Output = our `zipcode.fema.fsf.acs.rainfall.csv` (v1; v2 adds `white_fraction`, not in the repo).
  - **Snapshot** `raw-fema/fema.csv`: 2,478,927 claims, `asOfDate` ≈ 2020-08-23 (no claims after Aug 2020).
    Reproduced exactly (workspace notebook 07): `fema_catalog` → 1,916,033 rows = `fema.trimed.csv` (all 42
    columns), nb0 → 213,680 rows. CRS class missing for 36.7% of claims. Lat/lon rounded to 0.1°;
    `censusTract` empty. Was the training source (user, 2026-11-23) until 2026-11-25; now kept for comparison only.
  - **NFIP v3** `raw-fema/NfipClaimsV3.parquet` (OpenFEMA, refresh 2026-11-16, 2,731,064 claims; identical to
    the live API on spot checks). Renamed fields (`reportedZipCode`, `crsClassCode`, `censusGeoid` = block
    group, `primaryResidenceIndicator`), integer ids (no join to the snapshot ids). **CRS class lost**: missing
    for 81–98% of 2004–2019 claims (notebook 10); for matched claims, v3 has the class for only 14% of those
    that had one in the snapshot (notebook 11). Role: fix the snapshot's zipcodes (FEMA's corrections; block
    groups) and community numbers (`nfipRatedCommunityNumber`; zero-pad to 6 digits). **Training source from
    2026-11-25 (user)**, with the CRS class taken from the dated history (`floody.crs`, workspace notebook 18), not
    from `crsClassCode`. `nfipCommunityNumberCurrent` is mostly empty before 2017 (11% of 2004 claims, ≥ 98% from
    2017); `nfipRatedCommunityNumber` is present for all but 48 claims (6 digits in v3), and its state prefix matches
    the claim's `state` for 99.994% of 2004–2026 claims (notebook 19 §4, pre-registered PASS; `countyCode` matches
    `state` 100%, probably not independent). Recovery fields (2026-12-02): OpenFEMA describes `totalContentsClaimPmtRecovery` as
    the salvage value of contents; the TRRP Plan that defines the reported field (workspace `docs/references.md` [17]) says "for
    reasons other than salvage or subrogation" (both have their own fields). Quote both when the meaning matters.
  - **v3 `crsClassCode` is not dated** (workspace notebook 13, 2026-11-24, pre-registered): in NFIP policies v3
    (`raw-fema/NfipPoliciesV3.parquet`, 74.8 M records, effective 2009–2026) and v3 claims it is the community's
    *current* class (= OpenFEMA Community Status Book, 99.9%) written onto every record, also before the date that
    class took effect (100% of 136,957 policy months). Neither file is a CRS history. Snapshot class = v3 class for
    only 53% of matched 2009–2019 claims; snapshot claims without a class sit in communities without a class today
    in 94% of cases (descriptive).
    On v3 **claims** (workspace notebook 19 §3, 2026-11-25): `crsClassCode` is filled for 33% of claims whose
    community kept its class from the loss to today and for 0.01% of those whose class changed — so it is missing
    wherever the class changed, and cannot show whether it is dated (test ambiguous). Use the dated history instead.
  - **Dated CRS class** (workspace notebooks 16, 18, 19; 2026-11-25, rules and checks pre-registered): Flood
    Insurance Manual CRS lists 2003-10 … 2026-04 (`raw-crs/crs_lists_all.csv`; complete six-monthly since 2026-11-30, notebook 21,
    C4 PASS; only gap 2025-04 → 2026-04, flagged `gap`; 2025-10 partial) +
    Status Book → change points per community (`floody.crs`; final table `notebooks/out/18_crs_history.csv`,
    `18_crs_entry.csv`). Decisions (user): earliest entry date over the lists (C3 sensitivity ambiguous, 0.39%);
    rule-8 fixes Huntley 179480 → 10 from 2022-10, D'Iberville 280366 → 10 from 2009-10, Louisville City 210122
    follows 210120 from 2008-05; key = `nfipRatedCommunityNumber`; drop the 86 claims whose number's state prefix
    ≠ `state` (incl. no number). Class per v3 claim 2004–2026: `notebooks/out/19_v3_dated_class.parquet`.
    Class 10 = not in CRS or no discount; "in CRS" = loss on/after the entry date. Completing the lists changed the class of 31 of
    353,705 formerly `gap` claims and the treatment of none, and resolved all 1,548 `unknown` (notebook 19 §5). Other drops
    and the claim window (to 2025-12-31): Plan 8d. Versions before the completion: `*_2026-11-25.*`.
  - **Snapshot class is not the class at the date of loss** (workspace notebook 15 §2, 2026-11-24, pre-registered:
    of 94,859 matched claims with loss before their community's CRS entry date (Status Book), only 13.4% lack a
    class; caveat: re-entry dates). Descriptive: it equals the current Status Book class for 99.3% of claims after the
    current class took effect. Inference: a class from around 2020 written onto all claims. → Hahn's/Cano's
    treatment (`crs_treat`, `communityRatingSystemDiscount`) is not dated; a dated treatment needs the CRS lists.
  - Field meanings (OpenFEMA v3 field list, assumed unchanged since 2020): `countyCode` = primary county of
    the project (not geocoded, may differ from the property's county); lat/lon rounded for privacy;
    `reportedZipCode` as reported by the insurer; `crsClassCode` 1–10, missing not defined.
  - **v3 vs snapshot, zipcode quality, whole files** (workspace notebook 17, 2026-11-24, pre-registered): *partly
    cleaner* — wrong zipcodes 0.83 vs 1.05 per 1,000 claims (2004–2019, ratio 0.79); rare in both. v3 zipcode overlaps the
    claim's block group for 97.7% of claims with a 2020-vintage block group (23% of 2004–2019 block groups are not 2020).
  - **Communities vs ZCTAs** (workspace notebooks 30 §4, 34 §5, 2026-12-02, descriptive except T8): mixed rows (both arms in one ZCTA ×
    month) 4.17% of rows (4,428) but 38.65% of claims (466,203), all with ≥ 2 communities (distinct rated numbers among the claims);
    with `build.EXCLUDE` 3,872 rows, 272,455 claims (22.77%), 96.9% with ≥ 2 communities sharing area with the ZCTA (notebook 34 §5d); counting only claims whose community polygon reaches their ZCTA,
    22.52% (smaller arm median 1 claim). Communities are mostly larger than ZCTAs (71% of claims; median 6 ZCTAs); ACS spread inside a
    community ≈ 0.4 of the national SD (median). Treated arm rows with > 1 class: 7.76% of rows, 57.42% of treated claims (matters for
    scenario C). **T8: ERRORS** — the 7,591 claims whose community does not reach their ZCTA are not outdated numbers (M1 24% within
    1 km); mismatches are mostly a few claims among correct ones of the same community / ZCTA (§4i). The 5,636 claims whose community is not
    in the layer are a gap of the layer (98.2% in the Status Book). Event as referee (workspace `docs/drafts/event_referee_test.md`, notebook 30 §5): T9a fake ZCTA USABLE, fake community AMBIGUOUS (correct 49.92% vs 50% bar); wrong calls 0.02–0.03%; T9b not pursued: both mismatches
    flagged and excluded from the rows (user 2026-12-03).
    Case OK does not prove the location (geolocation may be geocoded from the zipcode; Ship Bottom claim, Sandy, ZCTA in TX).
  - Notebook results: 08 (claim-level zipcode/location classes, *mixed*), 10 (v3 vs snapshot rows,
    *ambiguous*; missing rows = 0.12% of claims), 11 (snapshot↔v3 claim match, *ambiguous*: 89.10% unique 1:1,
    payout agreement 99.84%; 4,632 matched claims with a changed zipcode).
  - Historical CRS community lists (class, effective dates) exist as Flood Insurance Manual sections
    (Internet Archive 2002–2005, 2017–2018, fema.gov 2020/2024/2026); OpenFEMA's Community Status Book is
    current-only (class + date it took effect; `raw-fema/NfipCommunityStatusBook.csv`). First Street is not open
    access → keep v1.2.
