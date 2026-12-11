# floody: plan archive (completed and historical plan content)

Moved verbatim from `floody/Plan.md` (2026-12-04), so the plan keeps only open steps. Agreed criteria are quoted verbatim
here and in the notebooks named. Data facts: `docs/data.md`. New completed items: move them here, one section each.

## Item 3: zipcode fix at claim level (done: `location.zip_case`, mismatches flagged and excluded)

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

## Item 7: walk-through with the user (claim selection, CRS, location, build)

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
       with Hahn); row coordinates = ZCTA internal point. **Rows (user):** one row per ZCTA × year × month × **CRS class** (2026-12-04; replaces × arm of
       2026-12-02, kept as `by='treated'`; Hahn: treated if ≥ 1 claim with class ≤ 9), each row with its community list and class min / max / mean;
       may be revised after the user's talk with Hahn. **`build.rows` done 2026-12-04** (test; notebook 34 §7: (i) 111,291 rows, (iii) 110,925). Facts behind it (notebooks 34 §5, 30 §4; T8 verbatim in notebook 30 §4g, verdict ERRORS): `docs/data.md`,
       "Communities vs ZCTAs".
       **Next:** check against Hahn (`mode='hahn'`, criterion first); then `add_covariates` (FSF first).
       **Decided 2026-12-04 (user, after the talk with Hahn):** rows per **arm**, to reduce noise in the data (default `by='treated'`;
       per class stays as option);
       FSF: `raw-fsf/Flood Risk Data.csv` (= Hahn's hdf5) for row filter, covariate and forecast, its years 2022 / 2052 (Hahn) → forecast
       year stays 2052. `build.read_fsf` / `add_fsf` written (flags `fsf_missing`, `fsf_no_properties`; both left out by default,
       `FSF_EXCLUDE`, user 2026-12-04; notebook 34 §9e: (i) 107,011 of 108,587 rows kept).
       **Snapshot (user's request):** `build.rows` on the snapshot against Hahn's own nb0 output (notebook 34 §8c–8d, criterion verbatim there): **FAIL**, cause located: 3 claims of ZCTA 23178 (1985-11, 1998-02, 2003-09) without `policyCount`. Both sums skip it (first run: only 1998-02 differed, the row where the claim is alone: NaN in Hahn's, 0 here); with the guard they are left out (1998-02 missing, 1985-11 and 2003-09 differ in share and paid). All other rows agree; 2004–2020 (shown after the result, not a verdict): 87,816 rows, no difference. A missing value in the claim data, not the grouping; v3 claims all have `policyCount` ≥ 1; guard added (`rows` raises on them, test).
       **Check against Hahn done 2026-12-04** (planned `mode='hahn'` dropped: `claims` needs v3-only fields): workspace notebook 34 §8 (2026-12-04, criterion verbatim there): `build.rows` on Hahn's inputs (reported zipcode, the claim's own class field, no exclusions) reproduces his zipcode × month grouping of the 1,206,197 claims both keep exactly (106,880 rows, 0 keys on one side only, claims / policies / treated claims equal, paid identical) → **PASS**.
       Split by arm is safe for training (read 2026-12-03: `FEMA.prepare`, `FEMA.groups`, `split.py`, `train_causalflow.py`): no code assumes
       one row per ZCTA × month; `zipcode` and `event` splits keep both arm rows of a ZCTA × month on the same side; under `random` they can be
       split, but each arm trains its own flow on its own rows, so nothing leaks across arms; with rows per class, treated rows of one
       ZCTA-month (same X) can fall on both sides inside the treated arm under `random` (prefer `zipcode` / `event`). For `write_compiled`: `ZIPCODE` must cast to int
       (`groups`, `run_floody`), `CRS_TREAT` bool, outcome > 0 (claim table: `policyCount` ≥ 1, paid > 0 in all 1,206,309).
       **Location, decided 2026-12-03 (user):** flag both mismatches and leave them out of the rows by default, so the rows can be rebuilt
       with another choice: `zip_mismatch` (3,171 claims of the build) and `community_mismatch` (7,591; the community's polygon shares no area
       with the ZCTA). Which field is wrong is not known. `community_unmapped` (5,636, number not in FEMA's layer) is flagged, not excluded.
       Code: `location.community_shapes`, `location.community_reach`, `build.claims` step 6, `build.EXCLUDE` (tests pass). T9b not pursued
       (only the ambiguous side of the referee would change an outcome, about 450 claims); event referee draft kept in
       `docs/drafts/event_referee_test.md`. T9a (criterion verbatim in notebook 30 §5 and the draft §0):
       **T9a result (2026-12-03, notebook 30 §5, `notebooks/out/30_t9a_trials.csv`):** fake ZCTA **USABLE** (correct 55.16%, wrong 0.02%, too close 1.71%, can't tell 43.11%); fake community **AMBIGUOUS** (correct 49.92% < 50%, wrong 0.03%; 29 claims without a fake). Not re-cut. Correct share grows with distance (50–100 km ≈ 11%, 200–500 km ≈ 67–69%, > 500 km 76–84%); "can't tell" is mostly both ≥ 5 (big storms). Use of the referee for the fake-community side: user to decide.

## Item 8: CRS history and dated class per v3 claim

8. [ ] **CRS history and dated class per v3 claim.** Done 2026-11-25 (criteria, verbatim, and verdicts in workspace
       notebooks 18 and 19; facts and decisions in `docs/data.md`, "Dated CRS class"): lists 2003-10 … 2026-04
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

## Item 1: LOCA2 extraction, checks and city maps (done 2026-11-30 except b)

1. [ ] **LOCA2: extraction, checks and city maps done (2026-11-30); only b is open.** 550 outputs (ssp370, ssp245, ssp585)
       in `raw-loca2/cities/`. Results and facts: `docs/data.md` ("LOCA2 values and maps"); the forecast covariate
       (statistic, "worst", baseline) is still open → "Modelling question" below.
       b. [ ] **On hold (user, 2026-11-30).** User: talk to Hahn (download on TACC; then email Pierce questions 2–3
              only, workspace `docs/drafts/pierce_emails.md`: v20240915 vs v20220519, change ratio preserved, version
              to cite; fallback check only if unanswered, criterion first). Email 1 (range requests) only if we go
              back to byte ranges.
       Note for the forecast covariate: ensemble composition differs by SSP (e.g. CESM2-LENS 10 runs in ssp370,
       none in ssp245/585; MPI-ESM1-2-HR 10 vs 2; TaiESM1 not in ssp585) → comparing SSPs mixes scenario and
       ensemble differences unless restricted to common models/runs.
       `floody.loca2.RangeReader` stays (verified) but is not used for this run.

## Questions for Hahn: former question 1 (moot)

 (Former question 1, the CMIP6 file,
is moot: we switch to LOCA2 — decided 2026-11-23.)

## Questions for Hahn: answered part of question 2

2. (ICC, inflation, 2004 start, unpaid claims: answered 2026-12-02, see item 7. Net payment = 0: the user is discussing it.)

## Restructuring: treatment definition, history of the question

- [ ] **Treatment definition** (decision for the user). The snapshot class is not dated (notebook 15 §2); the dated
      class per v3 claim now exists (notebooks 18–19, 2026-11-25; rules for `gap`/`unknown`: Next steps 8d).
      Earlier facts: CRS class missing for 36.7% of raw claims (20–57% per
      year in 2004–2019, notebook 10) and set to 11 (= control) by Hahn; FEMA does not say what missing means;
      v3 cannot fill it. Check whether missing means "not in CRS" (e.g. against the historical CRS lists). Cano "score ≠ 11" vs floody
      `CRS_TREAT` (differ on 2,083 rows, score in [10, 11)). Rule now known (notebook 04
      §4): `crs_treat` = fraction of the row's claims with a discount (class ≤ 9);
      `CRS_TREAT` = fraction > 0. Options: any discount (floody), any CRS membership (Cano),
      majority, drop the mixed rows (Hahn's file: 5.45% of rows, 54.84% of claims; ours with `build.EXCLUDE`: 3.70% / 22.77%,
      workspace notebook 34 §5c–5d), or the fraction as a continuous treatment
      (Scenario C).

## Restructuring: misplaced rows (superseded by the claim-level fix, item 3)

- [ ] **Misplaced rows**: the row mask (3 r + 8 km, decided 2026-11-19) is superseded by the claim-level fix
      (Next steps 3). Notebook 08 (pre-registered, *mixed*): of 14,716 far claims, "coordinates wrong" 65.9%
      look like a coastal-ZCTA threshold artifact (zipcode fine → covariates fine), "zipcode wrong" 29.9% look
      real, undecided 4.1%; 28,261 claims have non-ZCTA zipcodes.

## Restructuring: rain of the month of loss vs forecast max (answered by notebook 31 §4–§6 and the 2026-12-03/04 decisions)

- [ ] Modelling question (not a bug): training uses the rainfall of the month of loss,
      while forecasts use the max monthly precipitation of the year. Discuss.

## Forecast precipitation covariate: points, directions and decisions up to 2026-12-04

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
      - **Decided 2026-12-03 (workspace notebook 31 §4–§6, criteria verbatim there; Hahn's training rows, raw `MEAN`): "average" = p50,
        "worst" = p90 of each zipcode's 30 yearly wettest months, 1991–2020.** p50 by the agreed rule (52.8% (49.5–56.4%) of flood rows
        below it → TYPICAL; replaced W, also TYPICAL, 57.0%); p90 by the **user's choice**, not by the rule (82.9% (79.5–86.0%) → AMBIGUOUS,
        p80 also AMBIGUOUS; p95 and a p80–p90 range set aside). User's L (mean of the other 11 months) dropped: LOW, 9.3%. Gulf-coast
        boxes (New Orleans, Miami): both percentiles wetter than most local flood months (descriptive).
      - **Decided 2026-12-04 by the agreed rule (workspace notebook 24 §3, criterion verbatim there): option 1** — p50 and p90 in 2052 =
        PRISM p50 / p90 (1991–2020) × each model's ratio of the mean of the yearly wettest months (2038–2067 / 1991–2020). q (noise between
        runs of a model / spread between models) for p90 ≥ 0.8 in 21 of 21 city × SSP cases (1.00–1.71). Central change of p90 vs mean
        within −1% … +7.5% (LA largest).
      - **Check σ_w(mean) vs σ_w(p90/p50): AGREED 2026-12-04 (user: "agreed"), to run as notebook 24 §3.1** (why the mean's ratio; does
        not reopen option 1). Verbatim from the session message (by script, containment asserted):
        > - **Hypothesis:** the noise between runs of one model (σ_w, in log ratio) is smaller for the mean than for p90 and p50.
        > - **Measurement:** σ_w(p90) / σ_w(mean) and σ_w(p50) / σ_w(mean), per zipcode, as the median per city × SSP (21 cases). This is descriptive data already computed, so it takes seconds.
        > - **Rule:**
        >   - p90 / mean ≥ 1.3 in at least 17 of 21 cases: the mean is clearly more stable, and option 1 is also the less noisy choice.
        >   - p90 / mean ≤ 1.1 in at least 17 cases: no stability gain; option 1 rests only on points 2 and 3.
        >   - Otherwise: ambiguous.
        > - **What it licenses:** option 1 stays decided either way, because §3's rule chose it. This check only says **why** it is the right choice, and how wide the noise is in the forecast.
        **Result (notebook 24 §3.1, 2026-12-04): σ_w(p90) / σ_w(mean) ≥ 1.3 in 20 of 21 cases (1.18–1.97) → the mean is clearly
        more stable; option 1 is also the less noisy choice.** One run's chance difference: mean ±6–20%, p90 ±10–30%.

## Forecast precipitation covariate: LOCA2 decision (2026-11-23)

      - **Decided 2026-11-23: use LOCA2** (supersedes NEX-GDDP-CMIP6, 2026-11-20): PresRat keeps each model's
        change ratio, up to 10 runs per model (refs [5]–[7]). Ratio applied to PRISM, not absolute values.


## Forecast precipitation covariate: band over models (resolved 2026-12-04, user: one ratio per SSP = ratio of the multi-model means)

      - **Open, to discuss with the user:** q of the mean is also 0.94–1.80 → the spread across the 21 models is mostly 30-year chance, not
        model disagreement (inference). So the user's "models as uncertainty (median, p10–p90)" band is a natural-variability band; how to
        present it (and whether runs should be pooled per model) is undecided.
      - **NEXT: compute the forecast inputs** for the 611 city zipcodes: PRISM p50, p90 (1991–2020, PRISM file per item 5) × LOCA2 mean
        ratio with baseline 1991–2020, per SSP; median and p10–p90 over the 21 models. New section of notebook 24.

## Item 7a as of 2026-12-04 (moved verbatim at the end of the session)

       a. **Next:** FSF done in code (`build.read_fsf`, `add_fsf`; workspace notebook 34 §9e; **decided 2026-12-04 (user): the CSV
          `raw-fsf/Flood Risk Data.csv` for everything**, row filter, covariate and forecast). Hahn (2026-12-04): the CSV's years are 2022 / 2052 →
          forecast year stays 2052 (LOCA2 window 2038–2067 as decided). Flags `fsf_missing` (997 rows of (i)) and `fsf_no_properties`
          (579) left out by default (user 2026-12-04). **Next: ACS (item 6), in a new conversation.** Then ACS (item 6), PRISM (item 5), `add_covariates`, (check against Hahn passed 2026-12-04, workspace notebook 34 §8;
          snapshot §8c: FAIL from 3 claims of 1985–2003 without `policyCount`; `rows` now raises on such claims),
          `write_compiled` (`ZIPCODE` castable to int, `CRS_TREAT` bool, outcome > 0), then part 4 (`data.py`).

## Item 5 (PRISM) as of 2026-12-04 (moved verbatim at the end of the session)
Handover steps a–b (done 2026-12-04: a = `floody.grid`; b = proposed order, chosen by the user):

       **Handover (2026-12-04, for a new session):** the zips are untouched (only read: `.info.txt`, sha256). Next, in order:
       a. **One general function** for cell-area weights over ZCTA polygons (2020 ZCTAs, `tl_2022_us_zcta520`), used by both grids:
          PRISM 4 km (2.5′, 1,405 × 621) and LOCA2 1/16°. Not interpolation: a ZCTA smaller than a cell gets its 1–2 cells.
       b. **To agree first — order of operations:** proposed = average the cells into one monthly series per ZCTA, then each year's
          wettest month, then the 30-yr mean (LOCA2) or p50 / p90 (PRISM); the other order (wettest month per cell, then average) is
          wetter, as cells peak in different months (inference). Proposed order = how the training covariate is built (ZCTA mean of a month).

Item text at the end of the session:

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
          year except 2002, 42%). Cause (§3e, criterion agreed, verbatim there): per zipcode, 811 agree ≥ 99% of months, 2,294
          ≤ 10%, 6,369 at 90–99%, 70 between; 2002 Apr–Sep agree ~8–9% (other months ~75%). H1 **AMBIGUOUS** (user: the agreed
          wording stands over the code's encoding, which printed REFUTED). §3f (criterion agreed, verbatim there): without Apr–Sep
          2002, 5,975 of the 6,369 at 90–99% agree in all 366 months = 93.81% → **AMBIGUOUS** (bar 95%); the other 394 each miss
          exactly one month, all December 2012 (descriptive). Open: whether Apr–Sep 2002 and Dec 2012 were recomputed by PRISM
          (release notes / `.info.txt` creation dates of those months); the 2,294 never-agreeing zipcodes (boundaries?), untested.
          Part 2 (descriptive): area-weighted vs his `MEAN`, median |rel. diff.| 0–2% by cells per ZCTA, p90 2.5–16%.
       d. LOCA2 R(SSP) per ZCTA with `grid.cell_weights` on the city cells (`grid.edges_from_centres` of the 1/16° centres; city
          boxes = ZCTA polygons + 0.25°, so they cover), runs averaged only after the wettest-month step (notebook 24), then the
          forecast inputs (rule (a) under Restructuring).

## Item 6 (ACS) a–b, done 2026-12-04 (moved verbatim, with the result)
       a. API key (user signs up; stored as a conda env var, not in the repos).
       b. Check the variable mapping: API 2016–20 vs `floody.acs_census.hdf5` (criterion first).
Result: key set by the user (`CENSUS_API_KEY` in env `cflow`). Criterion agreed 2026-12-04, verbatim in workspace notebook 34 §10;
**PASS**: all five covariates agree on all 30,563 ZCTAs in both (income, population equal; fractions within 1e-6). Hahn's file has
2,150 more ZCTAs, all without median income in the ACS and stored with income 0 (his nb4 drops income-0 rows; none in his 74,288
training rows). Code `floody.acs` (`release`, `numeric`, `covariates`, `agreement`), test `tests/test_acs.py`; release 2020 →
`raw-acs/acs5_2020.csv`. Found on the way: `in=state:*` returns all ZCTAs of a pre-2020 release in one request (2019: 33,120; a
ZCTA crossing a state line appears under one state only, e.g. 42223 under KY).

## Item 5 (PRISM) a, done 2026-12-07 (moved verbatim, with the result)
       a. **Creation dates** of 1990–2020 months (`prism_months.csv`): are Apr–Sep 2002 and Dec 2012 newer than the months that
          agree (re-released after Hahn's download)? Criterion first. Optional: the 2,294 never-agreeing zipcodes, criterion first.
Result (workspace notebook 35 §3g; criterion agreed 2026-12-07, verbatim there): **REFUTED**. December 2012 was created
2015-09-08 (`an81/r1503`), the most common date among the 365 agreeing months (135 months), so it was not re-released.
April–September 2002 were created 2026-10-29 (`an81/r2608`, release number 7, code `16.2-20250715`), the only months of 1990–2020
created after 2024-09-11 (the date in Hahn's file name); latest agreeing month 2022-03-28 (descriptive). First run parsed the
2002 dates (`yyyymmdd-HHMM`) as missing; fixed, verdict unchanged (Refuted checked first; note in §3g). Cause of Dec 2012 open.

## Item 6 (ACS) a (2011 mapping), done 2026-12-07 (moved verbatim, with the result)
       a. Mapping of the 2011 release (2007–11): education from B15002 (by sex; B15003 starts 2012). Labels checked (ref. [21]):
          bachelor's or more = B15002_015–018 (male) + _032–035 (female), denominator B15002_001 (population 25+); the other
          covariate variables exist in 2011 with the same labels. **Criterion (approved by the user 2026-12-07, verbatim):**
          Hypothesis: in one release, B15002 and B15003 tabulate the same population 25+ from the same weighted sample, so per
          ZCTA they give identical counts (total, bachelor's or more) → educated_fraction from B15002 = Hahn's from B15003.
          Measurement: release 2012 (2008–12), one API request with the 11 `VARIABLES` + B15002_001, _015–018, _032–035 (20
          variables), saved as `raw-acs/acs5_2012.csv` (also the 2012 release of b); on the ZCTAs where both tables have values,
          compare B15002_001 vs B15003_001, the bachelor's-or-more sums (8 vs 4 variables), and educated_fraction. Notebook 34 §10d.
          Decision rule: **PASS** = both counts exactly equal in every ZCTA; **FAIL** = counts differ in > 1% of the ZCTAs, or any
          educated_fraction differs by > 0.01; **AMBIGUOUS** = anything in between. PASS → `acs.covariates` takes education from
          B15002 for release 2011 only (2012 on: B15003, checked against Hahn); limitation: tested on 2012, so the 2007 survey year
          of release 2011 (old education question, changed 2008, ref. [21]) is covered only by the identical labels. FAIL → B15002
          not used; differences looked at; fallback to decide with the user (2004–2011 losses → release 2012). AMBIGUOUS → report
          and decide together.
Result (workspace notebook 34 §10d): **PASS**. Release 2012: 33,120 ZCTAs, all with values in both tables; population 25+ and
bachelor's or more equal in every ZCTA (educated_fraction identical). Code: `acs.B15002_VARIABLES`, `acs.EDUCATION`,
`acs.education_counts`, `acs.covariates(education='B15002')` for release 2011 only; test `tests/test_acs.py`. Release 2012 saved as
`raw-acs/acs5_2012.csv` with the 20 variables (README + SHA256SUMS).

## Item 5 (PRISM) c, done 2026-12-07 (moved verbatim, with the result; renumbered b after 5a was done)
       c. PRISM join in `build.add_covariates` (item 7) from `prism_zcta_months.parquet` (rain of the month of loss).
Result: `build.read_prism`, `build.add_prism` (+ `mean_monthly_rainfall`, `prism_frac`, flag `prism_missing`; default
`PRISM_EXCLUDE` = rows without rain left out, user 2026-12-07); test `tests/test_build.py`. Run (workspace notebook 34 §11, descriptive,
on the §7 rows): file (i) 1,247 rows without rain (5,936 claims), all outside the grid (PR 681, HI 355, AK 118, VI 76, GU 14, AS 3); 689
rows on 58 coastal ZCTAs with `prism_frac` < 1 (≥ 0.612); FSF + PRISM defaults keep (i) 105,881 of 108,587, (iii) 105,558 of 108,248.

## Item 5 (PRISM) a (LOCA2 R(SSP) per ZCTA), done 2026-12-07 (moved verbatim, with the result)
       a. LOCA2 R(SSP) per ZCTA with `grid.cell_weights` on the city cells (`grid.edges_from_centres` of the 1/16° centres; city
          boxes = ZCTA polygons + 0.25°, so they cover), runs averaged only after the wettest-month step (notebook 24), then the
          forecast inputs (rule (a) under Restructuring).
Also done (Restructuring, forecast covariate, moved verbatim):
      - **NEXT: compute the forecast inputs** for the 611 city zipcodes: PRISM p50, p90 (1991–2020, PRISM file per item 5) × R(SSP),
        LOCA2 cells area-weighted over the ZCTA (item 5). New section of notebook 24.
Result (workspace notebook 24 §4, descriptive; recipe restated by the user 2026-12-07: PRISM p50 / p90 of the 30 yearly wettest months
1991–2020; R = mean over the 21 models (runs averaged first) of the 30-yr mean of the yearly wettest month, 2038–2067 / 1991–2020; forecast =
PRISM × R; one R per ZCTA, one file): `raw-loca2/forecast_inputs_zcta.parquet`, 1,833 rows (611 ZCTAs × 3 SSPs). Weights: polygons inside
the boxes, summed weights = area within 0.044%, 11 ZCTAs partly over sea (valid share ≥ 0.728). R median per city: 0.96 (Cape Coral ssp370)
to 1.10 (New York ssp585), ZCTAs within a city ±0.04 at most. LOCA2 / PRISM of the 1991–2020 mean wettest month 0.82–1.01 by city.

## Item 6 (ACS) a (downloads), done 2026-12-07 (moved verbatim, with the result)
       a. Download the other 12 releases (2011, 2013–2019, 2021–2024) → `raw-acs/` (README line + SHA256SUMS in the same step), notebook 34 §10. Every launch
          confirmed by the user first (exact request shown: URL without key, variables, file; user, 2026-12-07).
Result (workspace notebook 34 §10e, requests shown to and approved by the user): 12 releases in `raw-acs/` (README + SHA256SUMS),
`acs.release_variables(year)` / `acs.education_table(year)`. ZCTAs 33,120 per release up to 2019, 33,774 (2021, 2022), 33,772 (2023,
2024); ZCTAs without median income 923 (2011) … 3,225 (2024). First run stopped at the 2019 request (error not kept; 2011–2018 saved),
2019 requested again. All variables present with the same labels in every release (metadata, ref. [21]); income in dollars of the
release's last year. Release 2025 not in the API on 2026-12-07.

## Item 6 (ACS) a (ZCTA conversion rule), done 2026-12-07 (moved verbatim, with the result)
       a. 2010→2020 ZCTA conversion of the releases up to 2020 (`raw-census/tab20_zcta510_zcta520_natl.txt`, land areas only).
          Rule A (user's preference): each 2020 ZCTA takes all values of the 2010 ZCTA with the largest share of its land; per row
          `acs_match_share` and same-code recorded, no cut. **Criterion of the release 2020 vs 2021 check (approved by the user
          2026-12-07, verbatim):** Hypothesis: converting release 2020 (2010 ZCTAs) onto 2020 ZCTAs with rule A adds little error
          compared with how much a ZCTA's values normally change from one release to the next. Measurement (notebook 34 §10f): for
          each 2020 ZCTA z with a training row in 2004–2018 (file (i)), m(z) = its largest-overlap 2010 ZCTA; per covariate, conversion
          difference = |release 2021 at z − release 2020 at m(z)| (one-year shift + change of geography), baseline difference =
          |release 2020 at m(z) − release 2019 at m(z)| (one-year shift, same geography); income and population relative, the three
          fractions absolute; ZCTAs missing a value in any of the three releases left out for that covariate. Groups: G1 same code,
          ≥ 99% overlap both ways; G2 same code, 90–99% both ways; G3 one 2010 ZCTA covers > 50%, other cases; G4 no 2010 ZCTA
          covers > 50%. Per group and covariate R = median conversion difference / median baseline difference; conversion effect
          Q = R(group) / R(G1). Decision rule (G2 and G3, five covariates): **PASS** = Q ≤ 1.5 for every covariate in both G2 and
          G3; **FAIL** = Q > 3 for any covariate in G2 or G3; **AMBIGUOUS** = anything in between. G4 and the all-ZCTA version
          reported, not in the decision. PASS → rule A for releases 2011–2020 (`acs_match_share` and same-code per row, no rows
          dropped). FAIL → rule A not used for the failing group/covariate; decide between B (area-weighted), C (population-weighted)
          or dropping the group, with a new criterion. AMBIGUOUS → report Q per group and covariate and decide together.
          Limitation: 2019→2020 and 2020→2021 are different pairs of years; the G1 ratio corrects for that only on average.
Result (workspace notebook 34 §10f): **PASS**. 16,727 training ZCTAs (79,952 rows 2004–2018, file (i)); Q in G2 / G3: income
0.97 / 0.87, population 0.61 / 0.67, renter 1.20 / 1.41, educated 1.13 / 1.34, white 1.06 / 1.31. Descriptive: G4 Q 1.16–2.27; all
ZCTAs G3 renter 1.53. Population in G1: R = 2.31 (release 2020→2021 changes more than 2019→2020; cause not checked). Code:
`acs.zcta_match`, `acs.to_2020`; test `tests/test_acs.py`.


## Item 7b (net > 0), done 2026-12-07 (moved verbatim, with the result)

       b. **Net > 0 decided (user with Hahn, 2026-12-07):** add net building + contents > 0 to the selection (`build.claims` step 2, so
          net < 0 goes too; reasons as in the user's emails to Hahn of 2026-12-02/03; −11,491 claims on Hahn's selection, notebook 32 §8).
          To do (next session, user 2026-12-07): cut + test, rerun notebook 34 (counts after the cut), update workspace
          `docs/drafts/build_scheme.md` (row 2, open points). **Outcome stays paid** (building + contents), not net (user, 2026-12-07).
Result (2026-12-07): `nfip.net_paid` (net building + contents, missing → 0, rounded to cents) and the cut in `build.claims` step 2
(`net_positive=True` by default; False = Hahn's selection alone); tests `test_claims_net_cut`, `test_net_paid`. Workspace notebook 34
rerun: step 2 removes 11,491 claims (1,208,291 → 1,196,800); 1,194,819 claims in the table (was 1,206,309); vs Hahn: both 1,194,707,
Hahn only 13,241 (11,490 net ≤ 0), ours only 112; §8 check still PASS; `negative_payment` 107 → 30; rows (i) 108,500, (iii) 108,161;
FSF + PRISM defaults keep (i) 105,797, (iii) 105,474. The claim with net exactly $0.01 (id 11252230, NY 2012, paid $14,680.07) is kept
(notebook 32 §8 used net > $0.01). Notebook 34 §6 now builds its own table without the cut (`cl6`); §7's check against §5b recomputes
the expected counts instead of typed-in numbers.


## Restructuring, forecast: checks B / M / support, done 2026-12-07 (moved verbatim, with the result)

      - **Checks B / M / support: AGREED 2026-12-07** (user: "1. yes 2. the max of each window, but also over the models 3. closed"),
        to run as workspace notebook 24 §5 (B, M) and notebook 31 §7 (support), before any number existed. Proposal verbatim from the session
        message (by script, containment asserted):
        > All three variants scale the same PRISM baseline as now: the 30 yearly wettest months of 1991–2020, per ZCTA. They differ only in which LOCA2 ratio multiplies it.
        >
        > | Variant | "average" | "worst" |
        > |---|---|---|
        > | **A** (built today) | p50 × R | p90 × R |
        > | **B** | p50 × R50 | p90 × R90 |
        > | **M** (your "max of each") | — | PRISM max × R_max |
        >
        > - **R** is the multi-model ratio of the mean, as now. R50, R90 and R_max are built the same way from the per-run p50, p90 and maximum (below).
        > - **M** uses the largest of the 30 yearly wettest months, roughly the 1-in-30-year month. I read "max of each" as the maximum of each 30-year window, PRISM and LOCA2 alike. If you meant the maximum over the models, as in Hahn's "max", tell me and I'll redo M.
        >
        > ---
        >
        > ## 1. Check B: R50 and R90
        >
        > **Hypothesis.** Across the 21 models, p90 and p50 of the yearly wettest months change differently from the mean, by more than 30-year chance can explain. If so, each scenario should get its own ratio.
        >
        > **How R50 and R90 are built.** Exactly like R, but with a different statistic:
        > 1. For each LOCA2 run and ZCTA, take the p50 and p90 of its 30 yearly wettest months, separately for 1991–2020 and for 2038–2067.
        > 2. Average the runs of each model, then average over the 21 models.
        > 3. Divide future by baseline.
        >
        > For the mean, this is identical to pooling all runs. For percentiles it is not, and I chose this form so that it runs parallel to R.
        >
        > **Measurement.** In workspace notebook 24, new §5. It reads `out/24_zcta_annmax.parquet`, which already exists.
        > - Per ZCTA and SSP: D90 = ln(R90 / R) and D50 = ln(R50 / R).
        > - One case = one city × SSP, 21 cases in all. A case's value is the median D over the city's ZCTAs.
        > - **Noise: bootstrap over years.**
        >   - 1,000 resamples with a fixed seed.
        >   - In each run and window, resample the 30 years with replacement, using the same years for every ZCTA of a city, as in §4f.
        >   - Recompute R, R50 and R90 on each resample, so D keeps the covariance between them.
        >   - Result: a 95% interval for each case's D.
        > - **Cost:** a few minutes on the CPU; no cluster needed.
        >
        > **Rule.** Applied separately to D90 (decides "worst") and D50 (decides "average"):
        >
        > | Cases where D's 95% interval excludes 0 | Decision for that statistic |
        > |---|---|
        > | **≥ 11 of 21** | **B**: it takes its own ratio (R90 or R50) |
        > | **≤ 3 of 21** | **A**: it keeps R |
        > | 4–10 | **ambiguous**: we look together; neither is the default |
        >
        > **Reported but not part of the rule:**
        > - The central D per case, as a % change.
        > - The width of the interval.
        > - Where B wins: how far "worst" moves.
        >
        > **Effects that could move the result:**
        > - **The 21 cases are not independent.** The three SSPs share the historical years up to 2014, and the ZCTAs of a city share cells.
        > - **The bootstrap treats years as independent.** Any ENSO-like persistence would make the intervals too narrow, which favours B.
        > - **It measures chance within these 21 models only**, not the choice of models.
        >
        > **What each outcome licenses:**
        > - **B:** "worst" (or "average") gets its own climate change, and we report its interval with the forecasts.
        > - **A:** the shared-ratio decision of 2026-12-04 is confirmed, and this time with the test suited to multi-model averaging.
        > - **Ambiguous:** nothing changes until we decide together.
        >
        > ## 2. M, maximum of each window: descriptive only, no verdict
        >
        > - **R_max:** per run, the largest of the 30 yearly wettest months in each window, then averaged over runs, then over models, then future ÷ baseline. M = PRISM max × R_max.
        > - **Reported:** per city and SSP, the median ZCTA of PRISM max, R_max and M, next to A's and B's "worst".
        > - **Noise of R_max** comes from the differences between runs of the same model (σ_w, as in §3). The bootstrap over years doesn't work for a maximum, because a resample can never go above the observed maximum. That is a known statistical result; I haven't checked a specific reference for it.
        > - **A caution:** M rests on one month per ZCTA, so I expect it to be the noisiest of the three. That is my inference, not yet measured.
        >
        > ## 3. Support: are the forecast rain values inside the training data?
        >
        > **What can be checked now.** The real support test is the `Support` flow on all 7 covariates. It needs the final training file, and the census (ACS) step is still missing. So today I can only check **rain alone**.
        > - If a value is outside the training rain range, the flow would surely extrapolate.
        > - If it is inside, that does **not** prove it is inside the joint support. So this check can only rule values out.
        >
        > **Measurement.** In workspace notebook 31, new §7, the one that already compared training rows with the forecast inputs.
        > - **Training rows:** file (i) after the FSF and PRISM defaults, 105,797 rows from 2004–2025. They are rebuilt from `out/34_rows_i.parquet` with `add_fsf` and `add_prism`. They are not the final file, because the ACS cut is still to come.
        > - **For each forecast value** (ZCTA × SSP × variant: A's average and worst, B's average and worst, M):
        >   - g = the share of all training rows with loss-month rain ≥ the value.
        >   - n_city = how many training rows of the same city have rain ≥ the value.
        > - **Cost:** seconds.
        >
        > **Rule, per variant:**
        > - A value is **outside** if g < 1%: fewer than 1 in 100 training rows nationally had that much rain.
        > - n_city < 10 is reported as **thin**, as description only.
        >
        > | Cases (city × SSP) | Verdict for the variant |
        > |---|---|
        > | ≤ 5% of ZCTAs outside, in **every** case | **in the 1-D support** |
        > | > 25% of ZCTAs outside, in **at least one** case | **not supported** |
        > | anything else | **ambiguous** (it depends on the city) |
        >
        > **What it licenses:**
        > - **Not supported:** that variant would ask the flows to extrapolate in rain, so we drop it or flag it.
        > - **In support:** only that rain is not the problem. The joint check with the `Support` flow follows after the build. I would add that to the Plan.
        >
        > **What we already know, without new numbers.** Notebook 31 §5 found that 82.9% of flood rows had loss-month rain below their zipcode's p90. That was on Hahn's rows, with his raw `MEAN`. Since R is at most 1.10, I expect A's "worst" to fall inside the rain range (inference). For M I have no basis to guess.
        User's answer 2 adds **M_top** (descriptive, as M; my reading, stated before the run): PRISM max × the largest over the 21 models of
        the model's R_max (model R_max = mean over its runs of the 2038–2067 window max ÷ the same for 1991–2020); M_top also goes through
        the support rule. Details fixed in the code, before the run: baseline per SSP = historical 1991–2014 + that SSP's 2015–2020 of
        the same run (as §4); percentiles linear (numpy default) of the 30 values; bootstrap B = 1,000, seed 0, year indices drawn
        independently per SSP, run and window, shared by the ZCTAs of a city; interval = 2.5–97.5 percentiles of the case value
        (median D over the city's ZCTAs); "excludes 0" = lower end > 0 or upper end < 0. σ_w as notebook 24 §3 (pooled within-model SD of
        ln run ratio over the models with ≥ 2 runs, per ZCTA; case = median ZCTA), printed for mean, p50, p90, max. Support: rows =
        `out/34_rows_i.parquet` → `add_fsf` (`FSF_EXCLUDE`) → `add_prism` (`PRISM_EXCLUDE`); g over all those rows; n_city over rows whose
        ZCTA is in the city's list (611 city ZCTAs of `forecast_inputs_zcta.parquet`); variants A_avg, A_worst, B_avg, B_worst, M, M_top,
        each judged by the rule whatever §5's verdict.
Result (2026-12-07; workspace notebook 24 §5, notebook 31 §7; verdicts there, not re-cut):
- **B:** D90's interval excludes 0 in 0 of 21 cases, D50's in 3 of 21 (Houston ssp370, Miami ssp370 / ssp585) → **A for both**: one ratio R,
  the decision of 2026-12-04 confirmed with the test suited to multi-model averaging. Descriptive: central D90 > 0 in 17 of 21 (−1.8% …
  +5.8%), D50 < 0 in 18 of 21 (−3.7% … +1.2%): the models lean towards a wider spread, no case separates from chance.
- **M / M_top (descriptive):** R_max 0.97–1.16, single-run σ_w of the max 23–37%; R_top 1.33–2.23 (mostly the luckiest model, inference).
  PRISM max: Houston 946 mm (Aug 2017 in 191 of 196 ZCTAs), New York 417 mm (Aug 2011 in 156 of 167).
- **Support (rain only; 105,797 training rows, p99 586 mm, p99.9 1,078 mm):** A_avg, B_avg IN 1-D SUPPORT; A_worst NOT SUPPORTED (New
  Orleans only, 29–35% of 17 ZCTAs outside; 0% in the other 18 cases); B_worst NOT SUPPORTED (New Orleans 29–59%, Houston 0.5%); M NOT
  SUPPORTED (Houston 99–99.5%, New Orleans 76–88%, Miami 35–58%); M_top NOT SUPPORTED (19 of 21 cases > 25%).

## Item 6 (ACS) a (`add_acs`), done 2026-12-07 (moved verbatim, with the result)
       a. [coded 2026-12-07: `build.read_acs` / `add_acs`, tests pass; run in notebook 34 §12 to do] `build.add_acs`: release per loss year (centre year nearest; release = loss year + 2, within 2011–2024), releases
          2011–2020 moved to 2020 ZCTAs by rule A (`acs.zcta_match` / `acs.to_2020`, §10f PASS) with `acs_match_share`, same-code
          and the release per row; income inflation-adjusted (see above); missing income → row dropped, as Hahn's income-0 rows.
 Result (workspace notebook 34 §12, descriptive; choices confirmed by the user 2026-12-07: release 2011 education from B15002
 inside `read_acs`; rows with any census covariate missing left out, missing income counted apart): `build.read_acs` /
 `add_acs` (tests in `tests/test_build.py`). File (i): 884 rows (242 treated, 6,201 claims) miss a covariate, all of them the
 median income; release 2011 holds losses 2004–2009, 2024 holds 2022–2025; rows on releases ≤ 2020: same code 99.0%,
 `acs_match_share` median 0.972, 470 rows ≤ 0.5. FSF + PRISM + ACS defaults keep (i) 105,253 of 108,500 rows, (iii) 104,930 of 108,161.

## Item 6 (ACS) b (losses in 2024 dollars), done 2026-12-07 (moved verbatim, with the result)
       b. Losses in 2024 dollars (`paid`, `outcome` × I(2024) / I(row year)), nominal columns kept; then the remaining "nominal"
          mentions (docs, build scheme).
 Result (workspace notebook 34 §13, descriptive): `build.in_base_dollars(rows, cpi)` (`paid`, `outcome` × I(2024) / I(year);
 `paid_nominal`, `outcome_nominal` kept; raises on a second call or a year without CPI; test in `tests/test_build.py`). File (i):
 paid 75.65 → 101.69 bn; median outcome 10,810 → 14,538. 9 rows per file exceed log10 outcome 6 in 2024 dollars (none as published;
 largest 1,614,913, a 2005 loss): outside `OUTCOME_RANGE` [−1, 6] → open item "Reconcile `outcome_range`". Remaining "nominal"
 mentions in the docs were already marked superseded; none left to change.

## Item 7 a (`add_covariates`, `write_compiled`), done 2026-12-07 (moved verbatim, with the result)
       a. **Next: `write_compiled`** (`add_covariates` done 2026-12-07: FSF, PRISM, ACS joins + `in_base_dollars` + step table, notebook 34 §14) (`ZIPCODE`
          castable to int, `CRS_TREAT` bool, outcome > 0), then part 4 (`data.py`). FSF done (record: `docs/plan_archive.md` § Item 7).
 Result: `build.add_covariates` (notebook 34 §14) and `build.compiled` / `write_compiled` (§15; tests incl. `FEMA.prepare` on a written
 file). File names decided with the user 2026-12-07: `FLOODY_DATA/build/floody.fema.v3.{i,iii}.hdf5` ("v3" marks the source and the
 coding: `cls_mean`, 10 = no discount; no `CRS_SCORE`, no `flood_risk_avg_score`). Full run of notebook 34 from `FLOODY_DATA`
 (2 min 41 s): every earlier output reproduced; (i) 105,253 rows, sha256 d94c2057…; (iii) 104,930 rows, sha256 28390024…;
 `build/README.md` + `SHA256SUMS`. Release 2025 (5-year 2021–25) not in the API on 2026-12-07 (HTTP 404; workspace ref. [20]).

## Item 7 a.1 (`FEMA` reads our files), done 2026-12-08 (moved verbatim, with the result)
          1. Part 4 (`data.py`): `FEMA` takes the file's path (default Hahn's `floody.fema.compiled.hdf5`), so it reads ours.
 Result: `FEMA(file='floody.fema.compiled.hdf5')` (relative to `data_dir()` or absolute; stored as `FEMA.file`);
 `train_causalflow.py --data` (default Hahn's), recorded as `data` in the study setup. Test `test_write_compiled_read_by_fema` now
 calls `FEMA(path)`; 52 tests pass. `FEMA(f).prepare(split_by='zipcode')` on the three files: Hahn's 74,288 rows, (i) 105,253
 (36,499 treated), (iii) 104,930 (36,299 treated), = `build/README.md`.

## Item 7 a.2 (review of notebook 34, floody copy), done 2026-12-09 (moved verbatim, with the result)
          2. Double-check notebook 34 with the user (user, 2026-12-07), then a copy in floody for reproducibility (user: the
             notebook that builds the files lives with the code; place, e.g. `bin/data/`, to agree). **Scope (user, 2026-12-09): only
             the cells that build our files, no comparison with Hahn.** Review (2026-12-09, §1–§15 done); fixes found:
             F1 header out of date (net cut, three files, whole build) · F2 step 5 (multi-unit flag) has no line in the step table ·
             F3 cell 5 prints no count of assigned zipcodes · F4 done in code 2026-12-09 (`claims` gives a drop reason for every step);
             notebook 34 §2 still shows the old label "not dropped in steps 3-4" until its next rerun. §3 in the copy: `crs_flag` counts and
             our treated share per year only (user, 2026-12-09). The copy writes only the final files in `FLOODY_DATA/build/`, no
             intermediate tables (user, 2026-12-09). F5 cell 12 comment types notebook 30's counts: drop in the copy. §4: 4b out of the copy. §5 (all, incl. 5b–5d) out of the copy.
             F6 cells 19–20 unlabelled lookups, cell 21 empty · F7 5d text quotes 3,788 (notebook 30 §4d), run gives 3,787. §6 out of the copy; F8 §6 header: note that the cut is net ≤ 0 (11,491 = 11,411 net = 0 + 80). §7 in the copy:
             `rows(by='treated')` for the three files + step table, and the (ii) vs (i) check as an assert (user); cells 37, 38, 40, 41 out.
             F9 cell 40 displays the per-class table, files are per arm. §8 out of the copy; F10 cell 43 prints a typed "§2: 1,206,197"
             (before the net cut): compute it from §2 · F11 8b step 6 labelled "= file (i)": file (i) is step 5 (per arm).
             §9 out of the copy (FSF step counted by the `add_covariates` step table, §14). F12 Result 9d quotes the pre-net-cut run
             (105,741 / 1,849 / 822 rows), run gives 105,657 / 1,848 (10,203 claims) / 820 (3,620) / 175 (447) · F13 Result 9e same
             (run: flags 995 rows (4,067 claims) / 579 (4,921), kept 106,926 of 108,500 in (i) and (ii), 106,588 of 108,161 in (iii);
             zeros 674, 95 real 0%); (ii) not named; workspace `build_scheme.md` row 7 quotes 107,011 of 108,587 too · F14 Result §9:
             add "later" pointers (column names confirmed by 9c C1–C4; years 2022/2052 from Hahn 2026-12-04), verdicts unchanged.
             §10 out of the copy (input checks and downloads; the build reads `raw-acs/`, the match table and `raw-bls/` through
             `read_acs` / `read_cpi`). F15 §10 header "income nominal" and Result 10 "2011 not yet mapped": "later" pointers (income in
             2024 dollars since 2026-12-07, §10g/§12; B15002 mapped, §10d) · F16 10e header "which releases is still open": settled
             2026-12-07 (per loss year, confirmed with Hahn) · F17 Result 10f quotes 16,727 ZCTAs / 79,952 rows, run gives 16,722 /
             79,879 (Q values and PASS unchanged); G4 "132 ZCTAs" = those with values, 133 with rows · F18 cell 79 types
             `CPI_BASE = 2024`: use `build.CPI_BASE`.
             Copy starts with a cell that checks every input file against its folder's `SHA256SUMS` (user, 2026-12-09).
             §11 out of the copy (PRISM step in the §14 step table). F19 Results 11–14 say "run on the §7 rows read back from
             `out/34_rows_{i,iii}.parquet`": the cells use `built` from §7 → say so; cell comments "both files" (9e, 11a) → three files;
             Result 11 numbers match the run, (ii) not named (= (i)).
             §12 out of the copy (ACS step in the §14 step table). F20 Result 12: "median row income 51–77k as published" → 51–78k
             (2023: 77,516); (ii) not named (= (i)); other numbers match the run.
             §13 out of the copy (`in_base_dollars` inside `add_covariates`). F21 Result 13 / 13b: add the row at exactly 10⁶ in 2024
             dollars (ZCTA 72687, 2024-07, nominal 1,000,000 × factor 1, in all three files) and that §13 counts before the covariate
             exclusions (9 / 11 / 9 > 10⁶) while the files have 8 / 10 / 8 (§15b); 13a comment "(i) and (iii)" → three files.
             §14 in the copy: `read_fsf` / `read_prism` / `read_acs` / `read_cpi` once, `add_covariates` per file + its step table; the
             "same rows as the joins one by one" assert out (chain covered by `tests/test_build.py::test_add_covariates`). Result 14
             numbers match the run; (ii) not named (= (i)); header under F19.
             §15 in the copy: `write_compiled` per file, read-back check, sha256 compared with `build/SHA256SUMS` (not with the file
             before). F22 open, to decide with the user: 15a's `meta['code']` names workspace notebook 34, so a copy naming itself
             writes other bytes (other sha256) · F23 15b stats lack the minimum behind Result 15b's "down to log10 ≈ 0.6" (CSV: first
             bin 0.6–0.7, so right): add `min`. §15b out of the copy (descriptive). Results 15 / 15b numbers match the run.
             Review done 2026-12-09. Next: one edit of notebook 34 with F1–F3, F5–F23 + one rerun (Results checked against outputs;
             the files must keep their sha256 unless F22 changes the meta), then the floody copy.
 Result (2026-12-09): review of notebook 34 done section by section with the user; F4 in code (`claims` drop reasons), F1–F3,
 F5–F23 in one edit + one full rerun (every earlier output reproduced except the intended changes; §6 now prints net = 0 11,411 and
 net < 0 79 on `cl6`, so the "11,411 + 80" of F8 was wrong arithmetic, not an output). F22: `build.compiled_meta` / `COMPILED_FILES` /
 `BUILD_NOTEBOOK` (user: metadata names the floody copy) → the three files rewritten once, new sha256 (i) `9316ec83…`, (ii) `3033cf58…`,
 (iii) `de4bb74e…` (`build/SHA256SUMS`, README). Copy: floody `bin/data/build_fema_v3.ipynb` (user: path), build cells only, first cell
 `build.check_inputs()` (user; 29 input files vs their `SHA256SUMS`; added then: `raw-prism/SHA256SUMS` line for
 `prism_zcta_months.parquet`, new `tl_2022_us_zcta520/SHA256SUMS`); writes `<name>.new.hdf5`, keeps the recorded file unless
 `REPLACE = True`: reproduced the three files byte for byte (1 min 44 s). 73 floody tests pass.

## Reconcile `outcome_range` ("After the training file" §1; completed 2026-12-09)
- [ ] Reconcile `outcome_range` (`[-1, 6]` vs `[0, 6]` in log10 claims). **Before training on the new build** (2026-12-07, notebook 34
      §13): in 2024 dollars 8 rows per file ((ii): 10, §15b) exceed log10 6 and 1 sits exactly at 6 (1,000,000; recount 2026-12-08) (max 1,614,913 = 6.21; none as published, max exactly 1,000,000); smallest
      2.66 (log10 0.42). sbi 0.25 read 2026-12-09 (code, no test; `CausalFlow/docs/causalflow.md`, design notes): the box is ignored in
      training (all rows used) and truncates every prediction by rejection. **Decided (user, 2026-12-09): option B, raise the upper bound**
      (rows kept as they are; `inverse_cdf` is independent of this choice, workspace Plan §3b). Left:
      a. Value of the upper bound: notebook 34 §15c (criterion agreed 2026-12-09, run by the user): if confirmed, upper =
         log10(1,000,000 × largest factor to 2024 in 2004–2025); if refuted or ambiguous, choose again (data maximum or a tail rule).
         File (ii) is per claim, not bounded by a per-unit limit: its bound to settle apart if (ii) is trained.
      b. Lower bound: `-1` (script) or `0` (Hahn's notebook); no row below log10 0.42, so it only cuts predictions under $1–$10.
      c. Then: one value in `OUTCOME_RANGE` (`train_causalflow.py`) and `bin/causalflow/causalflow.ipynb`; `UPPER` in notebook 34 §15b.
 Result (2026-12-09): sbi 0.25 read (code, no test; `CausalFlow/docs/causalflow.md`, design notes). Option B (user). Notebook 34 §15c,
 hypothesis "nominal paid per insured unit ≤ 1,000,000, reached only by non-residential buildings", rule agreed before the run
 (Confirmed: ≤ 0.01% of kept claims with coverage per unit > 1,000,000 and every claim behind a row ≥ 10⁶ of (i)/(iii) non-residential
 with paid per unit ≤ 1,000,000; Refuted: > 0.1%, or a residential claim > 1,000,000 per unit behind such a row; else Ambiguous):
 **CONFIRMED** (29 of 1,194,819 = 0.0024%; the 11 claims behind the 9 rows all non-residential, occupancy 4/6/18, ≤ 1,000,000) →
 licensed upper log10(1,000,000 × 1.670) = 6.2226. **Decided (user): `outcome_range` = [0, 6.5]** (round number above it; lower 0 as
 Hahn's notebook, no row below log10 0.42); set in `train_causalflow.py` (`OUTCOME_RANGE`) and `bin/causalflow/causalflow.ipynb`.
 Hahn question 4 ([-1, 6] or [0, 6]) settled by this. Outside the rule: 5 non-residential claims paid > 1,000,000 per unit (max
 1,250,000) not in any row ≥ 10⁶ (§15c (c)); paid > own coverage field in 1,958 building / 7,025 contents claims.
 §15c (c) (2026-12-09, descriptive): the 5 claims paid > 1,000,000 per unit are non-residential, $500k + $500k coverage, paid above
 their own coverage on one part (contents 539k–750k; one building 1,000,000); 4 sit in rows of 32–2,793 claims (row outcome ≈ 93k–118k
 in 2024 dollars); the fifth (52242, IA, 2008-06, 1,250,000) is in the 3-claim row at 1,003,570 (log10 6.0015), left out by ACS
 (`acs_missing`). Reading (user, 2026-12-09): the rows above 10⁶ come from the inflation adjustment (none above 10⁶ as published; the
 row at exactly 10⁶ is the 1,000,000 limit, factor 1) → no further action; 6.5 contains them.
 §15c (d) (2026-12-09, descriptive, asked by the user): rows ≥ 10⁶ by population density of the ZCTA (no urban file; user: no download):
 6 of 9 above the 70th percentile of file (i)'s ZCTAs, 3 low (12th–36th); the two (ii)-only rows at the 97th / 99.6th; `reportedCity`
 unavailable in v3 for these claims.

## Split seed ("After the training file" §3), done 2026-12-09 (moved verbatim, with the result)
- [ ] **Split seed** (user, 2026-12-08: may change it): with `--split-seed 42` and `event`, month 2004-09 = 20.9% of the v3 validation rows
      (test: largest 8.5%; workspace notebook 06 §1d). Choose the seed (or look at a few) before the training runs; all studies combined
      into one CATE must share file, `split_by` and seed.
      **Criterion (agreed with the user 2026-12-09, before any number; workspace notebook 06 §1e):** file (i),
      `FEMA('build/floody.fema.v3.i.hdf5').prepare(split_by=g, seed=s)`, default fractions 0.8 / 0.1 / 0.1, seeds 0–99, for both
      `g = event` and `g = zipcode`. Checked on validation and test, separately for each arm:
      S1 (dominance): the largest group holds ≤ 15% of that arm's rows in the part.
      S2 (arm balance): each arm gets 7–13% of its own rows in validation and in test (target 10% ± 30%).
      A seed passes if S1 and S2 hold for both groupings; **the smallest passing seed is taken** (not the "best" one). If no seed in
      0–99 passes: report it and rethink the rule; thresholds are not moved after seeing the numbers. Reported, not deciding:
      whether the same seed also passes on file (iii).
      **Result (workspace notebook 06 §1e, run 2026-12-09; data `notebooks/out/06_seed_{checks,pass}.csv`): seed = 1** (smallest
      passing; 36 of 100 pass). Passing per condition: S1 `event` 37, S2 `event` 99, `zipcode` 100 for both (S1 on `event` binds:
      median largest-month share 11–14% per arm and part, max 28%). Consistency: seed 42, `event`, validation fails S1 (2004-09 = 19.9%
      treated / 21.5% control). Seed 1: `event` largest group 7.8% / 14.0% (2011-04) in validation (treated / control), 10.4% / 11.3%
      in test; `zipcode` ≤ 1.8%; each arm holds out 9.5–10.6% of its rows per part. File (iii), seed 1: passes too.

## Treatment definition ("After the training file" §1), decided 2026-12-10 (moved verbatim, with the result)
- [ ] **Treatment definition** (decision for the user): built today = binary `treated` (class ≤ 9 on the date of loss, dated
      history), rows per arm (2026-12-04); alternatives: class as continuous treatment (scenario C), Cano's "in CRS" (class 10 included; entry
      dates known). History of the question: `docs/plan_archive.md`.
      **Decided (user, 2026-12-10): A, treated = class ≤ 9 on the date of loss** (as built; files unchanged). The "Cano" rule above
      is the rule of Hahn's upstream CausalFlow scripts (`bin/flow_optuna.py`, `support_optuna.py`: control =
      `communityRatingSystemDiscount == 11`), not read from the paper (arXiv:2312.03843 not checked for it).
      Size of B against A (workspace notebook 19 §6, run 2026-12-10, descriptive; tables `notebooks/out/19_b_vs_a_{by_year,communities}.csv`):
      37,482 of 1,194,819 build claims (3.14%) are class 10 but in CRS (7.45% of control claims, 2.12% of paid; 2005: 16.28% of
      control); 219 communities, 15 hold 67%; 10,444 after a discount, 27,038 without one in the history (lists from 2003-10 only);
      file (i) grouping: B changes 3,076 of 108,500 rows (2.84%, 6.78% of claims): 2,352 control rows move whole, 441 split, 283
      treated rows gain claims. Scenario C not taken now. A sensitivity check with B: optional, Plan §3.

## Flood-risk covariate ("After the training file" §1), decided 2026-12-10 (moved verbatim, with the result)
- [ ] **Flood-risk covariate**: Cano `avg_risk_score_all` vs floody `flood_risk100`
      (static FSF 2022 per zipcode) — choose and document. `risk100` labels checked
      (notebook 05: nesting and future > current hold); the avg score differs from Cano's
      (see Data).
      **Decided (user, 2026-12-10): `flood_risk100`** (`pct_fs_risk_2022_100` of `raw-fsf/Flood Risk Data.csv`, as built; files
      unchanged). Reasons: it is the only one of the two with a 2052 value in the file (`build.FSF_NAMES`: no 2052 average score), so
      the forecast for ~2052 can move flood risk as well as rain (Hahn's `get_X` interpolates `risk100` 2022 → 2052); already in the
      three files (no rebuild); Hahn's floody chose it too (`data.py:134`, "proxy for flood risk average score"). Given up (inference,
      not tested): one return period and an exposure share, not depth; the Flood Factor average summarises more but has no future
      value. Agreement of the two on our rows not measured (offered, not asked). Hahn's reason: asked in Open questions 5.

## Data: FSF `avg_risk.2022` vs Cano `avg_risk_score_all` (dropped 2026-12-10: the avg score is not the covariate)
- [ ] FSF `avg_risk.2022` ≠ Cano `avg_risk_score_all` (notebook 05 §4, 89.6% of training
      zipcodes differ, mostly by < 0.1, extremes up to ±10). Find out why (rounding /
      different FSF release / zero = missing) — matters only if the avg score is chosen as
      the flood-risk covariate; Questions for Hahn (2).
      Not pursued: `flood_risk100` chosen (2026-12-10), so the difference no longer affects the build.

## `validate_flow.ipynb` ("After the training file" §3), done 2026-12-10 (moved verbatim, with the result)
- [ ] `bin/causalflow/validate_flow.ipynb`: `_validate` now needs `outcome_range` and
      returns `(alpha, ecp)` correctly (workspace Plan §3a); update the calls. Its old
      plots were reflected about the diagonal (swapped TARP outputs).
      **Done 2026-12-10:** notebook rewritten. It reads data file, split (`split_by`, seed, fractions) and `outcome_range` from the
      studies' recorded setup (attributes of `train_causalflow.py`), refuses a file whose sha256 differs, arms with different setups,
      and a split whose training-row count differs from the study's; test rows from `FEMA.prepare`; `_validate(..., outcome_range)`;
      `N_REPEAT` TARP runs per arm (median and range; table of every run `tarp_<studies>.csv` + figure in `OUT`). Hahn's Della path,
      duplicated control cell and LaTeX fonts removed. Saved outputs = smoke run on workspace notebook 06's `test.flow` (control,
      2 trials × 2 epochs, Hahn's file, 200 test units, 1,000 samples): runs in 24 s; near the diagonal (median ecp at 0.5: 0.481, rerun 0.500),
      which a 2-epoch flow should not earn: TARP with one outcome dimension is a weak check (inference, not tested).
      Not changed: `flow_valid.pdf` in the same folder is Hahn's old (reflected) plot; the notebook no longer writes it.

## Known bug `flood_saving` support + model paths / reloading ("After the training file" §4), done 2026-12-10 (moved verbatim, with the result)
- [ ] `flood_saving` loads `support.control` for **both** `support_control` and
      `support_treated` (`src/floody/floody.py`) → treated support is never checked.
- [ ] `flood_loss` / `flood_saving`: stop reloading flows on every call; take model
      paths as arguments.
      **Done 2026-12-10** (user chose "load once"): `floody.floody.load_models(study_dir, flows, supports, n_ensemble=5, device)`
      → one `CausalFlowA` with `flow_<arm>` and `support_<arm>` (each support from its own arm's study: bug fixed), studies checked by
      `study_setups` (recorded model / arm, shared data file + sha256 + split, flow studies' `outcome_range`); `flood_loss(models, ...)`
      (control: loss without CRS, user 2026-12-10) and `flood_saving(models, ...)` (CATE, both arms) no longer load anything;
      `covariates()` builds X (float32). `bin/run_floody.py`: `--study-dir`, study names (default `flow.control` ...),
      `--n-ensemble`, `--out` instead of Della paths; loads once (its `get_X` / CMIP6 inputs unchanged: §4 rewrite). Smoke test
      (scratchpad, not kept): notebook 06's control test studies + treated ones trained the same way (2 × 2 epochs) → ensembles load,
      treated support distinct, loss and CATE return, swapped / mismatched arms refused. `validate_flow.ipynb` uses `study_setups`.
      Hahn's `doc/nb/*.ipynb` still call the old signature (his Della files; not run here).

## Replace `get_X` with our forecast covariates ("After the training file" §4), done 2026-12-10 (moved verbatim, with the result)
- [ ] **Replace `get_X` (`data.py:290`) with our forecast covariates** (noted 2026-12-10; the issue is `get_X` itself, which reads Hahn's
      processed files; `run_floody.py` only calls it). Today: rain "2022" = max monthly PRISM of the single year 2022, rain 2052 = old
      CMIP6 file (additive delta / 5-yr max, interpolation bug); `risk100` 2022 → 2052 interpolated from Hahn's FSF hdf5; census from
      Hahn's `acs_census.hdf5` (release 2016–20, nominal income), the same values for every forecast year 2022–2052 and for all his
      training rows (`docs/data.md`, notebook 03 §1): no separate forecast choice in his code; keyed by zipcode with shapefile lat/lon (only for CMIP6). Ours: rain =
      `raw-loca2/forecast_inputs_zcta.parquet` (per ZCTA × SSP: "average" = PRISM p50 × R, "worst" = p90 × R; present = p50 / p90 of
      1991–2020); `flood_risk100` from `raw-fsf/Flood Risk Data.csv` (`build.read_fsf`; 2022 present, `risk100.2052` for 2052); census
      from `raw-acs/` (`build.read_acs`) with **income in 2024 dollars** as in training; 2020 ZCTAs. **Decided (user, 2026-12-10):** ACS release
      **2020–24** for both the present and 2052 (held fixed: an assumption to state), a **parameter** of the new code (7a.3's 2021–25
      only changes the argument; its income then × I(2024)/I(2025)); the present is called **`baseline`** (rain PRISM 1991–2020, FSF
      2022, ACS 2020–24; each covariate's period recorded in the output metadata), the future `2052` × SSP × scenario.
      `run_floody.py`: loop SSPs × {average, worst} (+ present) instead of years × one scenario; record support per point (next item).
      **Done 2026-12-10:** `floody.data.forecast_X` (+ `read_forecast_rain`, `rain_share`, constants `FORECAST_*`, `RAIN_SHARE_MIN`):
      index (climate, scenario, zcta), census / FSF 2022 through `build.add_acs` / `build.add_fsf`, flags kept (ZCTA kept, NaN),
      `rain_extrapolated` with the training rain; tests `tests/test_data.py`. Not removed (unlike the plan): `get_X` and Hahn's loader
      classes, still used by workspace notebooks 03, 06, 22, 24 (cell 1 feeds §4), 31, 34 (lesson 2026-12-10, tools). Check in workspace
      notebook 24 §6, rule agreed before the numbers: **PASS** (0 mismatches; `flood_risk100` 8,504 rows / 547 ZCTAs, census 1,163 rows
      / 409 ZCTAs with `acs_release` 2024, rain 8 climate × scenario columns). Descriptive: no ACS income in release 2024 for 33921
      (Cape Coral), 90071 (Los Angeles), 33039 (Miami); `rain_extrapolated` on file (i) only New Orleans `worst` in the SSPs, 5–6 of 17
      ZCTAs (g min 0.79%), as notebook 31 §7; `run_floody.py` still calls `get_X` until (c).

## Prediction script and out-of-support recording ("After the training file" §4), done 2026-12-10 (moved verbatim, with the result)
- [ ] **(c) Prediction script** (`forecast_X` done 2026-12-10, archived): `run_floody.py` takes our covariates (`data.forecast_X`)
      instead of Hahn's `get_X`; loop over climates `baseline` + SSPs × {average, worst}; record support and `rain_extrapolated` per point
      (next item). User (2026-12-10): keep `run_floody.py` for one case and add a **second script that loops** over it; agreed in
      principle with moving its body into a function called once per case with models loaded once (details when writing it).
      Test end to end on throwaway flows (2-trial `--max-epochs 2` studies, numbers not read).
- [ ] Out of support only **warns** (`flood_loss`, `CausalFlowA.CATE`), and Python shows a warning once per code location by default,
      so in `run_floody`'s loops most out-of-support points pass unnoticed (reading of the default filter, not tested). With the
      prediction-code rewrite: return / record in-or-out per point and arm in the city result files (with `rain_extrapolated`).
      **Done 2026-12-10:** `floody.floody.predict` (many points; support percentile per arm stored, **no threshold**: the cut comes
      from the (d) rules, applied when reading the files; estimation agreed with the user: Hahn's 11 repeats of Nsample over the
      ensemble → `_mc_se` = SD over repeats / √11, plus `_member_sd` = spread over ensemble members (CATE: all treated × control
      pairs), estimates from all draws pooled; `loss_mean` and `loss_median` both kept). `bin/run_floody.py` = one case per call,
      `run()` + main; `bin/run_cities.py` imports `run`, loops over cities × climates × scenarios with models loaded once, skips
      existing files. Test `tests/test_floody.py` (fake flows). End to end (scratchpad, not kept): 2-trial `--max-epochs 2` studies on
      file (i) → one case, existing file refused, loop over 2 cities × 2 cases with one skip, rerun all skipped, files complete
      (33921 not predicted), sha256 mismatch refused; numbers not read. Default sizes (2 × 110,000 draws per point): 8 s for 27 points
      on the local CPU with 2-epoch flows. `flood_loss` / `flood_saving` still only warn (interactive use).

## Monitor reading code (training track, "Next session" note), done 2026-12-11 (moved verbatim, with the result)
(4) the monitor reading code (function + cell in `validate_flow.ipynb`, criterion verbatim from workspace
`docs/drafts/monitor_set_design.md` §4, before the first read at ~100 trials, COMPLETE trials only).
- Result (2026-12-11, choices of the user: points 1, 2, 3, 5 of the proposal): `causalflow.study.trials` (completed trials in order of
  completion), `floody.floody.monitor_read` (one arm, the first `n_first` completed trials, so a read is repeatable from the final journal;
  raises on a missing / non-finite loss) and `monitor_rule` (both arms); `validate_flow.ipynb` §2 (journals only, runs before the data and
  TARP sections; §4 text copied by script, containment asserted; trial table CSV + figure). Tests: `CausalFlow/tests/test_study.py`,
  `tests/test_floody.py` (31 passed with the CausalFlow tests). Smoke run on `studies-test/t.cpu.flow.control` (control only, 7 trials ×
  2 epochs; numbers mean nothing): q = 0.903 against the exact 19/21 = 0.905 over all 5-of-7 sets, ρ equal to pandas' Spearman, top =
  `best_trials`. Open: point 4 (an extra reported ρ(`seen_loss`, `monitor_loss`)), workspace Plan 3b.
- Point 4, 2026-12-11 (user: yes, reported only): `rho_seen` = Spearman ρ(`seen_loss`, `monitor_loss`) in `monitor_read`, the notebook's
  table and figure title; the rule unchanged.
