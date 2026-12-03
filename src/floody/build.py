''' Build of the training file from the raw OpenFEMA v3 claims (our version of Hahn's `noah` pipeline).

Scheme and the differences with Hahn: workspace `docs/drafts/build_scheme.md`. Stages (one function each):

1. `claims`: raw v3 claims -> one row per kept claim, with its CRS class, its ZCTA and the flags (steps 1-5 below);
2. `rows` (to write): claims -> ZCTA x year x month x arm (decided 2026-12-02), leaving out the claims that carry any
   of the flags in `EXCLUDE` (user, 2026-12-03: location flags are excluded, not cut, so rows can be rebuilt with
   another choice);
3. `add_covariates` (to write): + FSF, ACS, PRISM;
4. `write_compiled` (to write): the file read by `floody.data.FEMA`.

Steps of `claims`, in order (each returns its count in the step table):
1. window: date of loss inside `WINDOW` (2004-01-01 ... 2025-12-31; Hahn: from 2004, applied at the end);
2. Hahn's claim selection without his zipcode filter (`nfip.hahn_selection`: state present, paid > 0, coverage > 0);
   flags kept, no cut: `negative_payment`, `fully_recovered` (net payment = 0);
3. CRS: class in force on the date of loss (`crs.crs_history` with the rule-8 fixes, `crs.class_at`), by the rated
   community number; drop the claims whose number is not in their state (state prefix, missing number included)
   or is neither in the Status Book nor in the CRS lists (floody Plan 8d); `crs_flag` 'gap' / 'unknown' kept;
4. location: `location.zip_case` (block group vs zipcode); drop the claims left without a ZCTA;
5. multi-unit claims (`policyCount` > 1): flagged only; `rows` chooses how to count them;
6. rated community against the ZCTA (`location.community_reach`, FEMA community layer 2024): flags only,
   `community_mismatch` (the community's polygon shares no area with the ZCTA; T8: errors) and `community_unmapped`
   (the number is not in the layer, which is a gap of the layer, not of the claim).
'''
import os
import numpy as np
import pandas as pd

from floody import crs, location, nfip

WINDOW = ('2004-01-01', '2025-12-31')
# flags whose claims `rows` leaves out by default (user, 2026-12-03): the two location mismatches
EXCLUDE = ('zip_mismatch', 'community_mismatch')
# v3 columns read by `claims` (Hahn's selection columns under their v3 names, plus ours)
V3_COLUMNS = [{v: k for k, v in nfip.V3_TO_V1.items()}.get(c, c) for c in nfip.COLUMNS] + [
    'id', 'nfipRatedCommunityNumber', 'censusGeoid', 'netBuildingPaymentAmount', 'netContentsPaymentAmount',
    'latitude', 'longitude']


def read_v3(path=None):
    ''' v3 claims (the columns `claims` needs) from `raw-fema/NfipClaimsV3.parquet` in FLOODY_DATA '''
    from floody.data import data_dir
    path = path or os.path.join(data_dir(), 'raw-fema', 'NfipClaimsV3.parquet')
    return pd.read_parquet(path, columns=V3_COLUMNS)


def read_inputs(path=None):
    ''' every other input of `claims`, from FLOODY_DATA (or `path`) -> dict of keyword arguments '''
    from floody.data import data_dir
    d = path or data_dir()
    cen = os.path.join(d, 'raw-census')
    zctas20 = location.bg_zctas(os.path.join(cen, 'tab20_zcta520_tabblock20_natl.txt'))
    return {'lists': crs.read_lists(os.path.join(d, 'raw-crs', 'crs_lists_all.csv')),
            'status_book': crs.read_status_book(os.path.join(d, 'raw-fema', 'NfipCommunityStatusBook.csv')),
            'zctas20': zctas20,
            'zctas10': location.bg10_zctas(os.path.join(cen, 'tab20_blkgrp20_blkgrp10_natl.txt'), zctas20),
            'shapes': location.zcta_shapes(os.path.join(d, 'tl_2022_us_zcta520', 'tl_2022_us_zcta520.shp')),
            'communities': location.community_shapes(
                os.path.join(d, 'raw-fema', 'NfipCommunityLayerNoOverlapsWhole_2024v1.parquet'))}


def claims(v3, lists, status_book, zctas20, zctas10, shapes, communities, window=WINDOW,
           set_class=crs.RULE8_SET_CLASS, follow=crs.RULE8_FOLLOW):
    ''' raw v3 claims -> (table, steps, dropped).

    `table`: one row per kept claim (index of `v3`) with
    - id, loss (date), year, month, state, policyCount, paid (building + contents, absolute values), lat, lon;
    - flags: negative_payment, fully_recovered, multi_unit (policyCount > 1);
    - CRS: community (rated number, 6 digits), cls (class on the date of loss; NaN = unknown), crs_flag
      ('' | 'gap' | 'unknown'), treated (cls <= 9), crs_hahn (the claim's own class field, missing -> 11, as Hahn);
    - location: zip_reported (5 digits), zcta (the one to use), case, zip_assigned, zip_mismatch, bg_vintage,
      community_mismatch, community_unmapped (`communities` from `location.community_shapes`).
    `steps`: claims left after each step and claims removed by it.
    `dropped`: reason of each claim removed in steps 3-4 (index of `v3`): 'community not in the claim state',
    'community in no list', 'no ZCTA'.
    `set_class`, `follow`: the per-community fixes of `crs.crs_history` (default: rule 8).
    '''
    steps = [('raw v3 claims', len(v3))]

    # 1. window on the date of loss
    loss = pd.to_datetime(v3['dateOfLoss'].astype(str).str[:10], errors='coerce')
    inside = (loss >= window[0]) & (loss <= window[1])
    v3 = v3[inside]
    steps.append((f'1. loss {window[0]} ... {window[1]}', len(v3)))

    # 2. Hahn's selection (state, paid > 0, coverage > 0), no zipcode cut
    sel = nfip.hahn_selection(v3)
    keep = pd.Series(True, index=v3.index)
    for flag, label in [('has_state', '2. state present'), ('paid_ok', '2. paid > 0'), ('covered', '2. coverage > 0')]:
        keep &= sel[flag]
        steps.append((label, int(keep.sum())))
    v3 = v3[keep]
    sel = sel[keep]

    out = pd.DataFrame(index=v3.index)
    out['id'] = v3['id']
    out['loss'] = loss.loc[out.index]
    out['year'] = out['loss'].dt.year
    out['month'] = out['loss'].dt.month
    out['state'] = sel['state']
    out['policyCount'] = sel['policyCount']
    out['paid'] = sel['paid']
    out['lat'] = pd.to_numeric(v3['latitude'], errors='coerce').astype(float)
    out['lon'] = pd.to_numeric(v3['longitude'], errors='coerce').astype(float)
    out['negative_payment'] = sel['negative_payment']
    out['fully_recovered'] = nfip.fully_recovered(v3)
    out['multi_unit'] = out['policyCount'] > 1

    # 3. CRS class on the date of loss, by the rated community number
    out['community'] = v3['nfipRatedCommunityNumber'].astype('string').str.strip().str.zfill(6)
    history, entry = crs.crs_history(lists, status_book, set_class=set_class, follow=follow)
    dated = crs.class_at(history, entry, out['community'].fillna(''), out['loss'], crs.full_list_dates(lists))
    out['cls'] = dated['cls'].to_numpy()
    out['crs_flag'] = dated['flag'].to_numpy()
    out['treated'] = out['cls'] <= 9
    out['crs_hahn'] = sel['crs']
    fips = out['state'].map(location.STATE_FIPS)
    prefix_ok = (out['community'].str[:2] == fips).fillna(False).astype(bool)
    known = out['community'].isin(set(status_book['community']) | set(lists['community'])).fillna(False).astype(bool)
    steps.append(('3. community number in the claim state', int(prefix_ok.sum())))
    steps.append(('3. and in the Status Book or the CRS lists', int((prefix_ok & known).sum())))
    reason = np.where(~prefix_ok, 'community not in the claim state', 'community in no list')
    dropped = [pd.Series(reason, index=out.index)[~(prefix_ok & known)]]
    out = out[prefix_ok & known]
    v3 = v3.loc[out.index]
    sel = sel.loc[out.index]

    # 4. location: zipcode against the census block group
    cl = pd.DataFrame({'zip5': sel['zip'].map(lambda z: '%05d' % z if pd.notna(z) else None),
                       'bg': v3['censusGeoid'].astype('string').str.zfill(12)}, index=out.index)
    out['zip_reported'] = cl['zip5'].astype('string')
    zc = location.zip_case(cl, zctas20, zctas10, shapes)
    out = out.join(zc[['zcta', 'case', 'zip_assigned', 'zip_mismatch', 'bg_vintage']])
    dropped.append(pd.Series('no ZCTA', index=out.index[out['zcta'].isna()]))
    out = out[out['zcta'].notna()]
    steps.append(('4. a ZCTA to use (zip_case)', len(out)))

    # 6. rated community against the ZCTA: flags only
    reach = location.community_reach(out['zcta'], out['community'], shapes, communities)
    out['community_unmapped'] = ~out['community'].isin(communities.index).fillna(False).astype(bool)
    out['community_mismatch'] = (~reach).fillna(False).astype(bool)

    steps = pd.DataFrame(steps, columns=['after step', 'claims'])
    steps['removed'] = (-steps['claims'].diff()).fillna(0).astype(int)
    return out, steps, pd.concat(dropped)
