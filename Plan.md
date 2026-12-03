# Plan (floody)

Workspace-level tasks: `../Plan.md`.

## Next steps (ordered, 2026-11-23)
Facts behind these steps: `CLAUDE.md` § Data ("Raw data and rebuild"). **Training source = NFIP v3**
(user, 2026-11-25; replaces the Aug-2020 snapshot, decided 2026-11-23): effort goes into making v3 usable (dated CRS
class from the lists via its community numbers, zipcode checks); snapshot checks only where useful for comparison.
Items 2–3 below were written for the snapshot and need re-scoping to v3.
**Order from here (2026-12-03):** status at a glance: workspace `docs/drafts/build_scheme.md` §0. The build with its walk-through (item 7: `rows` → check vs Hahn → `add_covariates` →
`write_compiled`, then `data.py`); 6 (ACS vintage) and 5 (PRISM) → 4 (covariate joins);
3 is now the location fix (`zip_case`, done; mismatches flagged and excluded, 2026-12-03); 8d is implemented in `build.claims`; 8e when useful; 2 for comparison only; 1 done except b (on hold).
1. [ ] **LOCA2: extraction, checks and city maps done (2026-11-30); only b is open.** 550 outputs (ssp370, ssp245, ssp585)
       in `raw-loca2/cities/`. Results and facts: `CLAUDE.md` § Data ("LOCA2 values and maps"); the forecast covariate
       (statistic, "worst", baseline) is still open → "Modelling question" below.
       b. [ ] **On hold (user, 2026-11-30).** User: talk to Hahn (download on TACC; then email Pierce questions 2–3
              only, workspace `docs/drafts/pierce_emails.md`: v20240915 vs v20220519, change ratio preserved, version
              to cite; fallback check only if unanswered, criterion first). Email 1 (range requests) only if we go
              back to byte ranges.
       Note for the forecast covariate: ensemble composition differs by SSP (e.g. CESM2-LENS 10 runs in ssp370,
       none in ssp245/585; MPI-ESM1-2-HR 10 vs 2; TaiESM1 not in ssp585) → comparing SSPs mixes scenario and
       ensemble differences unless restricted to common models/runs.
       `floody.loca2.RangeReader` stays (verified) but is not used for this run.
2. [ ] **Snapshot↔v3 match, second stage** (notebook 11 ambiguous: 89.10% unique 1:1, payout agreement
       99.84%): which key fields changed for the 6.8% without a v3 key; separate the 4.0% snapshot
       duplicates by zipcode/payout. Criterion agreed before any second-stage match.
3. [ ] **Zipcode fix at claim level** (scale, notebook 17: ~1 wrong zipcode per 1,000 claims in both files; v3 only
       slightly cleaner, ratio 0.79) (replaces the 3 r + 8 km row mask): FEMA's changed zipcodes (4,632
       matched claims) + block-group check (`censusGeoid` → ZCTA, `raw-census/` block file) for matched
       claims; notebook-08 county classes for unmatched ones; keep / drop / reassign per class. Criterion first.
       Part 3 reading (notebook 33, descriptive): `location.py` has no block group or community county; its "coordinates wrong" class (5,824 of 6,821 far) is the
       coastal artifact (zipcodes with median water share 0.81); "zipcode wrong" (862) rests on `countyCode` + coordinates, which may be one source. Test proposed
       2026-12-01 (independence of the hints; which hint is right):
       **Agreed test T1/T2 (verbatim from the proposal, user go-ahead 2026-12-01, recorded before the run):**
       > **T1. Are county and block group one hint or two?**
       > - *Hypothesis:* both come from the same geolocation.
       > - *Measure:* share of claims where the first 5 digits of the block group equal `countyCode` (1,502,149 claims have both).
       > - *Rule:* ≥ 99.9% → one hint. ≤ 98% → independent. In between → ambiguous.
       > - *Could trip it legitimately:* counties that were redrawn (e.g. Connecticut).
       > 
       > **T2. When zipcode and block group disagree, which one is right?** The NFIP community is the referee: an insurer needs it to set the premium, so it should not come from the geolocation (inference).
       > - *Hypothesis:* the block group is right and the zipcode wrong.
       > - *Data:* claims whose county from the block group is **not** among the counties of the zipcode's ZCTA, and whose community has its county in the Status Book. Claims whose community county matches both or neither don't count.
       > - *Measure:* share of these where the community's county equals the block group's.
       > - *Rule:* ≥ 80% → reassign the zipcode from the block group. ≤ 20% → the zipcode is right, keep it. In between, or fewer than 100 claims → ambiguous: drop or flag them.
       > - *Could trip it legitimately:* communities spanning several counties (all their listed counties count), or a community that was itself looked up from the wrong zipcode, which would favor the zipcode.
       > - *Limit:* T2 only sees errors that cross a county line. A wrong zipcode within the same county stays invisible to it.
       **Results (2026-12-01, notebook 33 §7):** T1 **ONE HINT** (county code = block group's county for 99.941% of 1,502,149): county,
       block group and `location.py`'s county vote are one source. T2 **AMBIGUOUS**: 1,814 informative claims (1,976 cross-county mismatches), the community's county agrees with the block
       group in 50.6%: neither source can be trusted over the other → by the rule drop or flag these claims, no reassignment from the block group for case B
       (case A, code without ZCTA, is a different question: the zipcode there says nothing).
       Descriptive (notebook 33 §8): only 78 of the 1,976 cross a state line (46 times the claim's state is the zipcode's, 31 times the block group's) → the state cannot settle the
       rest; event numbers are assigned per state and event (FICO before 2020-06, EDN after; filled 62.6% / 12.1%, neither 25.3%) → no finer than the state. The point is 38 km (median) from the zipcode in the same-state cases. Flag, do not reassign (user: pending).
4. [ ] **Rebuild the rows**: notebook-0 aggregation on the cleaned claims + covariate joins (FSF v1.2,
       PRISM, ACS 2016–20). Reproduction of nb1–4 (→ 74,288 rows) cannot be replayed in full (ACS 2008–12 /
       2012–16 exports missing) → fallback check: the 74,288 rows appear in our notebook-07 output with the
       same claim columns (criterion to agree).
5. [ ] **PRISM**: monthly 4 km 1981–2025, current release → `raw-prism/`; zipcode values recomputed on 2020
       ZCTAs for all years; check against Hahn's 1990–2020 `MEAN` first (criterion first). Training and forecast baseline
       both from the new zipcode means (today: two different files, notebook 31). **Same step (user, 2026-12-01):** LOCA2 ratio
       from the overlap-area-weighted mean of its cells over the ZCTA instead of the nearest cell (city files hold all cells).
6. [ ] **ACS vintage** (user's call): one fixed vintage (2016–20, all columns in hand, = what Hahn used) vs
       per period / newer (Census API by ZCTA). Note: the ACS 2016–20 file uses the **2010** ZCTAs (Census ACS training transcript 2023, ref. to add; our file: 33,120 codes, 197
       not among the 33,791 2020 ZCTAs, notebook 29), ACS 2017–21 is the first on 2020 ZCTAs; claims, PRISM (planned) and the block file use 2020 ones.
7. [ ] **Walk-through with the user** (user, 2026-11-24; widened 2026-11-25): go through the code and the work so far
       step by step — the claim selection (`floody.nfip`, notebooks 07/10/11), the CRS lists and history (notebook 16,
       `floody.crs`, notebooks 18–19), `floody.location` (notebooks 08/17) — so every cut and rule is understood before
       the census/covariate joins (item 4); the cleaning in floody may change after that.
       **Part 1, claim selection** (started 2026-11-30; workspace notebooks 23, 25, 26). Decided (user): ZIP+4 → first five digits (done,
       `nfip.zip_number`, 202 claims); keep `paid > 0` and state the limitation; ICC left out; Hahn's state fixes not
       copied and no zipcode cut in the selection — all zipcode handling (missing, 99999, non-ZCTA, state mismatch) goes to item 3.
       **B, decided 2026-12-01 (user):** keep `paid > 0` and the payment as outcome, as now. **Deferred second analysis (planned, not
       started):** outcome = recorded *building* damage (contents damage missing for 31% of paid claims with contents insured), with the
       code-01 claims (counted with building + contents: 6,362 new rows, +6%; 13.6% of rows move, median −0.06 in log10), without 2019 (notebook 27: check 1 FAIL 2019,
       check 2 PASS 96.06%, check 3 PASS −0.02). Before doing it: (a) replace check 1's "damage > 0" with a rule that drops placeholders (damage = 1
       dollar: 1,598 claims in 2022, 580 in 2024; with them dropped 2022 would fall to 94.5% recorded — below the agreed 95%, i.e. ambiguous by
       our own thresholds), criterion agreed again first; (b) decide what replacement-cost claims mean for a damage outcome (ACV only); (c) unpaid claims
       differ by arm (treated +3.22 points within state × year, code 01 only +0.30; descriptive, no error bars) and deductibles differ by arm (2024: 4,064 vs 3,088 dollars mean) → also
       relevant for the payment outcome. **Hahn (2026-12-02, via the user):** claims not paid because of the deductible are not considered for now;
       later they may be added to the pipeline, either by adding the deductible back or by using the total reported damage (= this deferred analysis).
       **D** (user): make **both** catalogs, (i) per unit and (iii) without the 17,348 multi-unit claims; the user will also discuss it with Hahn.
       **E** (workspace notebook 28, criterion verbatim, run 2026-12-01): verdict DROP (15/33 = 45.5%, rule ≤ 50%), close to the threshold and partly
       on placeholder damages; FEMA documents re-issued checks → user: be cautious. **Decided 2026-12-01 (user): keep them (absolute value), with the flag** `negative_payment` in `nfip.hahn_selection` (done, test).
       **$2,500 payments (notebooks 30, 32):** 9,672 Louisiana Katrina claims paid exactly 2,500, contents only = the contents advances of FEMA bulletin W-05042
       ("in the $3,000 range"). Not followed up: 96% last paid in 2005-09; 96.9% have contents reason 20 ("no demonstrable damage"); 99.2% show a
       recovery → net = 0 (net = paid − recovery in 100.000% of claims; OpenFEMA describes the contents recovery as *salvage*, but the TRRP Plan (2006, 2015; `docs/references.md` #17) defines it as recovered "for reasons other than salvage or subrogation", and the recovery transaction serves "if an overpayment was made to the insured and money was recovered"; the claims manual 2019 (#16) says an advance above the covered loss must be repaid; "returned advance" for these claims is still our inference (no source names $2,500 or Katrina); no loss is supported by reason 20 and by damage recorded in 0.4% only). Same for all years: **11,411 kept claims have paid > 0 but net = 0**
       (10,562 in 2005; 0.02–0.2% per year otherwise). User (2026-12-01): flag and keep; flag = `nfip.fully_recovered` (done, test; broader than 2,500). Open:
       whether to drop them, and whether the outcome should be net (total paid 76.28 vs net 76.15 billion) — user to decide; the user is discussing it with Hahn (2026-12-02).
       **Recovery checks** (agreed with the user 2026-12-02 before the run, verbatim; notebook 32 §5; Hahn asked for the source of the "returned" reading and pointed to the 2019 claims manual):
       **Check 1: is the $2,500 contents recovery recorded as salvage?**
       - **Hypothesis:** the $2,500 contents recovery is not salvage money; it is an overpayment recovered from the policyholder.
       - **Measurement:** among the 9,580 claims with a $2,500 contents recovery, how many also have `totalSalvageRecovery` > 0, and how many have it equal to the contents recovery.
       - **Baseline:** the same counts for all other kept claims with a contents recovery > 0, 2004–2025. This tells us whether the salvage column is filled in at all. The check takes a few seconds on the v3 parquet.
       - **Rule:**
         - If the salvage column is > 0 in fewer than 20% of the baseline claims, it is rarely filled in, and the check is **ambiguous**.
         - Otherwise, **supports** if salvage > 0 in ≤ 5% of the $2,500 claims.
         - **Refutes** if salvage equals the contents recovery in ≥ 50% of the $2,500 claims.
         - Anything in between is **ambiguous**.

       **Check 2: does the recovery come after the payment?**
       - **Hypothesis:** the money was recovered after it was paid out, as you'd expect if an advance was taken back after inspection.
       - **Measurement:** for the $2,500 claims, the share with `mostRecentRecoveryDate` filled in, the share with a recovery date on or after `mostRecentPaymentDate`, and the median gap in days.
       - **Rule:**
         - **Consistent** if ≥ 50% have a recovery date and ≥ 90% of those dates are on or after the last payment.
         - **Refutes** if ≥ 50% of the recovery dates come before the last payment.
         - Anything else is **ambiguous**.
       - **Limitation:** salvage money also comes in after payment, so a "consistent" result can't tell overpayment from salvage. It can only rule out timelines that make no sense. The median gap is reported as description only.
       **Results (notebook 32 §5, 2026-12-02):** check 1 AMBIGUOUS (salvage > 0 in 0% of the 9,580, but only in 0.33% of the 6,443 baseline claims);
       check 2 CONSISTENT (recovery date filled 99.25%, on or after last payment 99.46%, median gap 30 days). §6: the 877 net-zero claims outside
       Katrina carry a closed-without-payment code on the paid coverage in 90.8% (baseline net > 0: 0.32%), mostly 99/97/98 (claim or assignment
       in error), mostly building, round amounts (5,000, 10,000). §7: net = paid − that coverage's payment recovery in 100% of kept claims;
       salvage and subrogation are not subtracted. **Reply to Hahn drafted with the user (2026-12-02; the user sends it):** sources, "recovered advance" stated as
       an interpretation, proposal = add net building + contents > 0 to the selection (−11,491 claims, §8). **Then wait for Hahn.** If agreed:
       cut in `build.claims` step 2 (reuse `nfip.fully_recovered` logic, net > 0 so net < 0 goes too), test, update the build scheme
       (workspace `docs/drafts/build_scheme.md` row 2 and line 85). Open leads if he wants more: bulletins W-05040/W-05041 (not retrievable
       2026-12-02), WYO Edit Specifications (`jan_2015_consolidated_edit_spec.pdf`, same nfipservices path), 856 contents-only 15,800 payments.
       **If net total (building + contents) > 0 were a cut** (asked by the user 2026-12-01; notebook 32 §8, 2026-12-02, cut = net > $0.01): 1,207,948 kept → 1,196,457
       claims (−11,491: 11,411 with net = 0, 79 with net < 0, of which 77 of the 107 negative payments, 1 at the $0.01 edge; 10,563 of the lost in 2005), rows 107,594 → 107,507, treated share of the claims 58.18% → 57.87% (lost ones 89.9% treated).
       **Hahn's alternative (2026-12-03, via the user): drop the claims with a closed-without-payment (CWOP) code**; he also asked whether removing
       the net = 0 claims without a code is safe. Workspace notebook 34 §6–6c (descriptive, build's 1,206,309 claims; rows = ZCTA × year × month × arm
       after `EXCLUDE`, file (i) 108,587). Rule read as **B = a code on a paid coverage**: −15,097 claims (rows 108,305) vs net = 0: −11,411 (rows 108,509);
       both 11,297. Net = 0 without a code on a paid coverage: 114 (each coverage net 0 → safe to remove). B with total net ≠ 0: 3,800 (67% treated vs 58%,
       more frequent 2019–2024): 2,844 with a coded coverage that kept its payment, 956 with the coded coverage recovered and the other paid.
       A (any code) −298,345, not an option (codes on unpaid coverages = ordinary claims). In all net = 0 claims building and contents net are each 0;
       unpaid coverages always net 0; coded paid coverages net = 0 in 53% building / 85% contents. A rule keeping the 956 needs the per-coverage net.
       **User's reply to Hahn (2026-12-03, sent by the user):** lean to net > 0 (trust the money); stricter alternative = code rule keeping the 956;
       raised total net as the loss proxy. **Wait for Hahn.** If net > 0: cut in `build.claims` step 2 (net > 0, so net < 0 goes too: count them on
       the build, 79 on Hahn's selection), test, update the build scheme. Open with it: outcome = net instead of paid (76.15 vs 76.28 bn on Hahn's selection).
       Claims with total paid > 0 and net contents = 0: 670,317 kept, of which 658,800 had no contents payment at all and 11,517 had one (1,185 with a building payment as well); all claims with total paid = 0 and net contents = 0: 311,147.
       Also seen: 856 contents-only payments of exactly 15,800 with contents coverage 0 (probably Group Flood Insurance; not looked at).
       **Window:** 2004–2025, kept. Reason of the 2004 cut (Hahn, 2026-12-02, via the user): "ACS data collection before 2004 was only partially
       gathered and it was a testing phase. The ACS data as we know it now only started after 2004." (Today one ACS vintage, 2016–20, serves all
       years, so the reason binds only if item 6 goes per period.) CRS lists start 2003-10 (not checked whether earlier editions are in the archive).
       **Inflation (Hahn, 2026-12-02):** no adjustment, chosen to get more conservative loss estimates. **ICC (Hahn):** not a loss — the amount paid
       on building + contents is the loss; ICC is the cost of reducing future losses.
       Next: part 3 fix (location, `docs/drafts/location_fix_proposal.md`), then parts 2 (CRS), 4 (`data.py`).
       **Zipcodes** (explained 2026-12-01, notebooks 29–30, descriptive): every claim in one location case: 77.4% zipcode confirmed by its block group; 17,081 (1.4%) a ZCTA that is not one of the block group (568 ≥ 50 km, 8,202 at 10–50 km, 8,311 < 10 km); 20.9% no 2020 block group (a 2010-vintage ZCTA–block file would confirm them); 3,158 + 343 not a ZCTA / no code.
       **Part 3 fix (2026-12-02)**, proposal and decisions in workspace `docs/drafts/location_fix_proposal.md`: F1 done (Census 2010–2020 block-group and ZCTA
       files in `raw-census/`); maps of the cases in notebook 30 §3; **B rule (user): flag `zip_mismatch` when the reported ZCTA does not share a border with
       any ZCTA of the block group** (2,576 of 17,081 claims; 14,505 touch, of which 281 cross a county line: open); T3 skipped, the 748 A + C claims whose
       block group spans several ZCTAs are dropped; the 281 that touch but cross a county line: no flag (user); A + C with no usable block group: drop if the
       2010 reading does not help (user). **T4/T5 run 2026-12-02 (notebook 33 §9, criteria verbatim before the run):** T4 **YES** — 99.86% of the 242,939 claims
       with a block group not in the 2020 list carry a 2010 number (14,639 of 14,834 block groups) → use the 2010 reading for them. T5 **AMBIGUOUS** — 62.94% of
       the 17,081 B claims agree with the 2010 reading, chance 16.28% (3.9×, rule needed ≥ 5×) → user: **2020 reading only** for B. No other referee for the 871 B claims that neither touch nor share the
       county (T2's community referee ambiguous, `reportedCity` "Currently Unavailable" in all v3 rows; event-cluster test T6 proposed and skipped by the user): flagged.
       Border rule stays exact, 0 m (user 2026-12-02); near misses (0–1 km: 119 pairs, 225 claims): another ZCTA lies across the gap for 110 pairs (215 claims),
       so they are not neighbours (notebook 30 §3d, added once the user has closed 30).
       **Code done 2026-12-02:** `location.zip_case` + readers (tests pass; notebook 33 §10 reproduces notebook 30 on the 2020 block groups). Paid claims:
       OK 1,173,515; B 20,101 (3,172 `zip_mismatch`); A/C assigned 1,653; dropped 1,848; unknown 11,174. Still to do: call it in the data-prep function. T7 (is the block group taken from the 0.1°-rounded point?) proposed and skipped (user 2026-12-02;
       inference: no, 97% agreement would be impossible). **Part 2 (CRS) started 2026-12-02:** steps 1 (lists, notebooks 16/21) and 2 (history, `floody.crs`, notebook 18) explained. Noted on review:
       rule 7 (Status Book) adds only change points of 2026-10-01, after the claim window; the 2025-10 partial list agrees 100% with the history (C2),
       so the `gap` flag is probably over-cautious (left as is); treatment is binary while the class carries more (CausalFlow scenario C, later).
       Step 3 (notebook 19, drops of 8d) and part 4 (`data.py`) explained 2026-12-02. Leading zeros checked: v3 keeps them (68 raw codes with 3–4 digits, all
       in 0-prefix states, restored by the 5-digit padding). Hahn's hand fixes (noah `nb/0` cells 10, 18): of his 18 state corrections, 4 pairs (21 paid claims
       2004–2025) are in our window; `zip_case` decides them from the block group (10000/PA: A, 2 assigned, 14 dropped; 11720/PA: B flagged; 56219/SD: OK;
       19342/NJ: unknown); 99999: 3 claims, C, dropped; 0 and 77571/NJ: none.
       **Scheme drafted 2026-12-02:** workspace `docs/drafts/build_scheme.md` (Hahn's pipeline vs ours, differences marked Δ). User: first the
       scheme and the code that builds our compiled file (`floody/build.py`, workspace notebook 34), each piece with a walk-through and the
       comparison with Hahn; the reading part (`data.py`) after. `build.claims` written and run 2026-12-02 (notebook 34, test).
       **Decided 2026-12-02 (user):** multi-unit → two files, (i) each unit = 1 (Hahn) and (iii) without multi-unit claims (user to discuss
       with Hahn); row coordinates = ZCTA internal point. **Rows decided 2026-12-02 (user):** one row per ZCTA × year × month × **arm** (mixed rows
       split; Hahn: treated if ≥ 1 claim with class ≤ 9), each row with its community list and class min / max / mean; may be revised after the
       user's talk with Hahn. Facts behind it (notebooks 34 §5, 30 §4; T8 verbatim in notebook 30 §4g, verdict ERRORS): `CLAUDE.md` § Data,
       "Communities vs ZCTAs".
       **Next, in order:** (1) write `build.rows` (+ test; leaves out claims with any flag in `build.EXCLUDE`, a parameter), run in notebook 34; (2) check against Hahn (`mode='hahn'`, criterion first).
       Split by arm is safe for training (read 2026-12-03: `FEMA.prepare`, `FEMA.groups`, `split.py`, `train_causalflow.py`): no code assumes
       one row per ZCTA × month; `zipcode` and `event` splits keep both arm rows of a ZCTA × month on the same side; under `random` they can be
       split, but each arm trains its own flow on its own rows, so nothing leaks within an arm. For `write_compiled`: `ZIPCODE` must cast to int
       (`groups`, `run_floody`), `CRS_TREAT` bool, outcome > 0 (claim table: `policyCount` ≥ 1, paid > 0 in all 1,206,309).
       **Location, decided 2026-12-03 (user):** flag both mismatches and leave them out of the rows by default, so the rows can be rebuilt
       with another choice: `zip_mismatch` (3,171 claims of the build) and `community_mismatch` (7,591; the community's polygon shares no area
       with the ZCTA). Which field is wrong is not known. `community_unmapped` (5,636, number not in FEMA's layer) is flagged, not excluded.
       Code: `location.community_shapes`, `location.community_reach`, `build.claims` step 6, `build.EXCLUDE` (tests pass). T9b not pursued
       (only the ambiguous side of the referee would change an outcome, about 450 claims); event referee draft kept in
       `docs/drafts/event_referee_test.md`. T9a (criterion verbatim in notebook 30 §5 and the draft §0):
       **T9a result (2026-12-03, notebook 30 §5, `notebooks/out/30_t9a_trials.csv`):** fake ZCTA **USABLE** (correct 55.16%, wrong 0.02%, too close 1.71%, can't tell 43.11%); fake community **AMBIGUOUS** (correct 49.92% < 50%, wrong 0.03%; 29 claims without a fake). Not re-cut. Correct share grows with distance (50–100 km ≈ 11%, 200–500 km ≈ 67–69%, > 500 km 76–84%); "can't tell" is mostly both ≥ 5 (big storms). Use of the referee for the fake-community side: user to decide.
   [ ] **Single data-prep function** in floody (workspace Plan §4): Hahn's exact behaviour as a "reproduce"
       mode, fixes as options. Hahn's claim selection is now `floody.nfip` (2026-11-24; notebooks 08/10/11 call it).
8. [ ] **CRS history and dated class per v3 claim.** Done 2026-11-25 (criteria, verbatim, and verdicts in workspace
       notebooks 18 and 19; facts and decisions in `CLAUDE.md` § Data, "Dated CRS class"): lists 2003-10 … 2026-04
       (notebook 16) → history `notebooks/out/18_crs_history.csv` (rules 1–7 + rule-8 fixes; earliest entry date kept);
       class attached to every v3 claim 2004–2026 (`out/19_v3_dated_class.parquet`; number in Status Book PASS 99.98%,
       state prefix PASS 99.994%, 86 mismatches dropped); v3 `crsClassCode` test ambiguous (field missing where the
       class changed), snapshot class = 2020 class.
       Lists completed 2026-11-30 (notebook 21, C4 PASS): history and claims rebuilt (notebooks 16, 18, 19).
       **Open:**
       (d) [ ] **Treatment rules — decided 2026-11-30 (user), implement in the data-prep function:** drop the 86 (state prefix) and the
              147 whose number is neither in the Status Book nor in the CRS lists (45 no number, 7 placeholders, 95 retired or
              unidentified; 51 of them among the 86); the other 125 of the 272 not in the Status Book keep their class
              (500122, 210122, 120282). `unknown`: none left. `gap`: use the class, keep the flag (4,387 claims, 2025-04 … 2025-12).
              Claim window: loss 2004-01-01 … **2025-12-31** (user's proposal 2026-11-30: 2026 is incomplete).
       (e) [ ] optional: county check (claim's `countyCode` vs the community's county in the Status Book; communities
              can span counties), criterion first.
CRS dating past 2020 is now possible: the lists run to 2026-04 and the Status Book adds later changes; claims are cut at
2025-12-31 (2026 incomplete; PRISM also ends in 2025; ACS vintage: item 6).

## Open questions for Hahn
Check his repo first; ask only what it does not answer. (Former question 1, the CMIP6 file,
is moot: we switch to LOCA2 — decided 2026-11-23.)
1. FSF `Flood Risk Data.csv`: source URL and release; are "current / in 30 years" 2020/2050
   or 2022/2052; why `avg_risk.2022` ≠ Cano's `avg_risk_score_all` (89.6% of zipcodes);
   do zeros in the 1–10 score mean missing.
2. (ICC, inflation, 2004 start, unpaid claims: answered 2026-12-02, see item 7. Net payment = 0: the user is discussing it.)
   From reading `noah`: why `abs()` of negative payments (FEMA: uncashed, re-issued checks); was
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
- [ ] **Treatment definition** (decision for the user). The snapshot class is not dated (notebook 15 §2); the dated
      class per v3 claim now exists (notebooks 18–19, 2026-11-25; rules for `gap`/`unknown`: Next steps 8d).
      Earlier facts: CRS class missing for 36.7% of raw claims (20–57% per
      year in 2004–2019, notebook 10) and set to 11 (= control) by Hahn; FEMA does not say what missing means;
      v3 cannot fill it. Check whether missing means "not in CRS" (e.g. against the historical CRS lists). Cano "score ≠ 11" vs floody
      `CRS_TREAT` (differ on 2,083 rows, score in [10, 11)). Rule now known (notebook 04
      §4): `crs_treat` = fraction of the row's claims with a discount (class ≤ 9);
      `CRS_TREAT` = fraction > 0. Options: any discount (floody), any CRS membership (Cano),
      majority, drop the 5.5% mixed rows, or the fraction as a continuous treatment
      (Scenario C).
- [ ] **Misplaced rows**: the row mask (3 r + 8 km, decided 2026-11-19) is superseded by the claim-level fix
      (Next steps 3). Notebook 08 (pre-registered, *mixed*): of 14,716 far claims, "coordinates wrong" 65.9%
      look like a coastal-ZCTA threshold artifact (zipcode fine → covariates fine), "zipcode wrong" 29.9% look
      real, undecided 4.1%; 28,261 claims have non-ZCTA zipcodes.
- [ ] **Flood-risk covariate**: Cano `avg_risk_score_all` vs floody `flood_risk100`
      (static FSF 2022 per zipcode) — choose and document. `risk100` labels checked
      (notebook 05: nesting and future > current hold); the avg score differs from Cano's
      (see Data).
- [ ] Reconcile `outcome_range` (`[-1, 6]` vs `[0, 6]` in log10 claims).
- [ ] Modelling question (not a bug): training uses the rainfall of the month of loss,
      while forecasts use the max monthly precipitation of the year. Discuss.
- [ ] Modelling question: **how the forecast precipitation covariate is built**
      (`get_X`, `data.py:219-247`; notebook 03 §2c–2d, 2026-11-19). Points to decide:
      - "average": delta change (additive), baseline = single year 2022 on both sides
        (PRISM observed vs CMIP6 2022, which is not synchronised with real weather), target =
        single year 2052 per model → weather noise in both ends. Options: multi-year
        windows (PRISM has yearly columns from 1990; CMIP6 file has 2022–2052),
        multiplicative (ratio) change instead of additive.
      - "max": raw CMIP6 level (no PRISM anchoring) → different spatial scale from the
        PRISM training covariate; max taken after interpolation dilutes extremes when nodes
        peak in different model-months (NYC: all zipcodes below the lowest node max).
        Option: anchor like "average" (PRISM 2022 max + CMIP6 worst − CMIP6 2022 max), or
        quantile-based correction.
      - Position effect: cities near an interpolation-cell centre (Chicago) get ≈ the
        4-node mean; 1.5° grid cannot resolve intra-city structure (any method).
      - **Direction agreed 2026-11-19:** multiplicative (ratio) change for both scenarios,
        worst case scaled too: per model, PRISM statistic × (model future / model
        baseline), then ensemble median + spread. Same window length and statistic on
        observed and model sides (a max grows with sample size; no pooling over models).
        To decide at rebuild: window lengths, "average" statistic, "worst" definition
        (window max vs percentile/return level). Additive vs multiplicative differ by
        (O − M₀)(M₁/M₀ − 1). Measured (notebook 03 §2e): negligible for "average";
        large for "max" in LA/NYC, where 5-yr pooled maxima are noisy (NYC future max <
        baseline max) → use longer windows and/or per-model percentiles for "worst".
        **Reframed 2026-11-23 (postponed until the data can be looked at):** two independent
        axes per SSP — (i) statistic S whose per-model ratio scales PRISM: typical month
        (window mean of monthly totals; stable, but one factor for the whole distribution —
        Pierce 2023 Fig. 11 finds daily extremes rising even where the mean falls) vs heavy
        month (mean of annual maxima / high percentile / window max; closer to floods,
        noisier, needs the same runs in baseline and future); (ii) ensemble position:
        median across models ("average") vs high quantile, e.g. q90 ("worst", user's
        "per scenario" idea), runs averaged within each model first. Up to 4 cells per SSP.
        Compute S from monthly *totals* (LOCA2 monthly files are mean rates: × 86400 × days).
      - **Data can now be looked at (notebook 24, 2026-11-30):** city maps with S = mean of annual maxima, 1993–2022 →
        2038–2067, PRISM × ratio, median and q90 of 21 models. For the decision: the choice of baseline dominates the
        level (PRISM 2022 alone is far from the 30-yr mean, e.g. LA 70 vs 159 mm); central changes are a few % and models
        disagree on the sign everywhere except (nearly) New York; this "worst" is much milder than Hahn's (a wetter model,
        not a wetter month; PRISM exceeds it in 23–40% of years). Reassessed 2026-12-01 (§2.1). The map settings are not
        the covariate decision. Next: the training covariate is the rain of the month of loss, the forecast uses a wettest
        month → check (notebook 31, 2026-12-01) AMBIGUOUS (it compares with the same year, not with the forecast input); §4 tested the inputs directly (below). Baseline
        and training rain come from two different PRISM files (item 5 to remove the mismatch).
      - **Question, agreed 2026-12-01 (user):** "if a flood with claims happens in this zipcode around 2052, how large is the loss per
        claimed policy, and how much does CRS save?" (the model gives the payout per claimed policy given a paid claim; no claim frequency, so
        no number of floods and no total savings per year). The rain input must represent a month in which a flood happens; "average" =
        typical, "worst" = severe flood month.
      - **"average" = W (decided by the agreed rule, workspace notebook 31 §4, 2026-12-03):** user's L/W idea checked on Hahn's training
        rows: L (mean of the other 11 months) LOW, 9.3% (8.1–10.6%) of rows below it; W (1991–2020 mean of the wettest month) TYPICAL,
        57.0% (53.7–60.6%). So W is the "average" (a typical flood month), L is dropped. Still open from the user's idea: climate models as
        uncertainty (median, p10–p90) instead of as "worst"; each statistic with its own LOCA2 ratio.
      - **"average" = p50 (decided by the agreed rule, notebook 31 §6, 2026-12-03): 52.8% (49.5–56.4%) of rows below p50 → TYPICAL**;
        replaces W. So "average" = p50, "worst" = p90 of the 30 yearly wettest months (1991–2020).
      - **"average" check, p50 vs W: AGREED 2026-12-03 (user: "agreed"), run as notebook 31 §6**, before any p50 number existed. Proposal
        verbatim from the session message (by script, containment asserted):
        > **Hypothesis:** p50 of a zipcode's 30 yearly wettest months (1991–2020, raw `MEAN`) is a typical flood month.
        >
        > **Measurement:** a new §6 of notebook 31, identical to §5 except for the percentile.
        > - I compute the share of the 74,288 rows whose loss-month rain is below p50.
        > - The interval is the same year bootstrap (10,000 resamples, seed 0).
        > - Cities are described as in §5 (option A: rows inside the LOCA2 boxes, labels only, no verdict per city). It takes seconds.
        >
        > **Decision rule:** §4's bands, with the whole interval inside one.
        >
        > | p50 label | "average" |
        > |---|---|
        > | TYPICAL (35–65%) | **p50**, for consistency with p90 |
        > | anything else | **W** stays |
        >
        > **What could move the result:**
        > - Yearly maxima are usually skewed to the right, so p50 is usually below W. I expect the share below p50 to be lower than W's 57%, but I haven't checked. If it drops below 35%, the result is LOW and W stays.
        > - Storm-surge rows push the share up, as before.
      - **Define "worst"**: higher than W, a severe flood month (target: the SEVERE band of §4, lower end ≥ 80% of rows below it);
        candidate: a high percentile of the 30 yearly wettest months. Needs its own check, proposed first. Then repeat §4 (same rule,
        confirmation only) on the new build once it has rain.
      - **"worst" check, result (notebook 31 §5, 2026-12-03): p80 AMBIGUOUS 0.727 (0.692–0.763), p90 AMBIGUOUS 0.829 (0.795–0.860) →
        no choice by the rule.** Cities (boxes, descriptive): p90 SEVERE in New Orleans, Miami, LA; AMBIGUOUS elsewhere; no flag.
        **Decided 2026-12-03 by the user's choice, not by the rule: "worst" = p90** of the 30 yearly wettest months (user: "go with p90 as
        worst, record it as my choice"); the rule gave AMBIGUOUS (lower end 0.795 < 0.80). Options set aside: p95 check, p80–p90 range.
        **NEXT: the 2052 change for p50 and p90** (one LOCA2 ratio for both, or each statistic with its own ratio; p90 ratio from
        30 years per model is noisy), with the user's idea of climate models as uncertainty (median, p10–p90). Criterion as agreed:
      - **"worst" check: AGREED 2026-12-03 (user: "agreed, go with A"), run as notebook 31 §5**, before any p80/p90 number existed.
        Per-city option **A** chosen: the national rule decides; cities described with the same labels on the rows inside each LOCA2 city box
        (zipcode = PRISM zipcode point inside the box), flag a city whose p90 interval lies entirely below 80%. Proposal verbatim from the
        session message (by script, containment asserted):
        > ## Proposed check: "worst" = p80 or p90 of the wettest months (not run)
        >
        > **Hypothesis:** a high percentile of a zipcode's 30 yearly wettest months (p80 or p90, 1991–2020) is a severe flood month. That means at least 80% of flood rows had less rain in the month of loss.
        >
        > **Measurement:** a new §5 of notebook 31, with the same data and bootstrap as §4.
        > - For each zipcode, p80 and p90 are computed from its 30 yearly wettest months (raw `MEAN`). I use numpy's default percentile, which interpolates linearly: p90 falls between the 3rd- and 4th-wettest year, p80 between the 6th and 7th.
        > - For the 74,288 rows, I compute the share whose loss-month rain is below p80, and the same for p90.
        > - The 95% interval comes from 10,000 resamples of the 17 years (seed 0), with the percentiles held fixed. It takes seconds.
        >
        > **Decision rule:** the bands are the same as in §4, and the whole interval must lie inside one. This test is about SEVERE, which needs the lower end at 80% or more.
        >
        > | p80 | p90 | "worst" |
        > |---|---|---|
        > | SEVERE | (any) | **p80**: the lowest percentile that does the job, and the less noisy one |
        > | not SEVERE | SEVERE | **p90** |
        > | not SEVERE | not SEVERE | no choice; we look at it together (refuted outright if both upper ends are below 80%) |
        >
        > **Legitimate effects:**
        > - Storm-surge floods come with little rain. They raise every share, which makes SEVERE easier to reach (a bias in favour of passing).
        > - A percentile from 30 values is noisy for each zipcode, especially p90.
        > - p90 ≥ p80 by construction, so the two results are not independent.
        >
        > - **A (my recommendation): the national rule decides, and cities are described with the same labels on the box rows.** A city whose p90 interval lies entirely below 80% gets flagged for discussion. Reasons:
        >   - The percentile is already local, because it is taken over each zipcode's own rain.
        >   - 7 cities × 2 candidates on a few hundred rows would turn noise into city differences.
      - **Decided 2026-11-23: use LOCA2** (supersedes NEX-GDDP-CMIP6, 2026-11-20): PresRat keeps each model's
        change ratio, up to 10 runs per model (refs [5]–[7]). Ratio applied to PRISM, not absolute values.
      - Rebuild note: if any input comes as a flux (kg m⁻² s⁻¹), convert with the real
        days per month of the model's calendar (the old `× 30·86400`: Feb +7.1%, 31-day
        months −3.2%).
