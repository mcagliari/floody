''' Consistency of a claim's reported zipcode with its coordinates and county.

Used for NFIP claims (workspace notebook 08 on the Aug-2020 snapshot; notebook 17 on OpenFEMA v3), but
nothing here is specific to one file: callers pass a table with `zip5` (5-character string), `lat`, `lon`
and `county5` (5-character county FIPS or missing).

- `zcta_points`: 2020 ZCTA internal points and a size-aware distance threshold 3 r + 8 km,
  r = sqrt(land area / pi) (coastal / island ZCTAs get a small r because land area excludes water);
- `zcta_county`: Census 2020 ZCTA-county relationship -> set of (zcta, county) pairs, county -> ZCTAs;
- `far_claims`: distance from each claim's point to its zipcode's ZCTA point; `far` = beyond the threshold;
- `classify_far`: for far claims, `county_ok` (the claim's county is among those its zipcode overlaps) and
  `coords_near_county` (the point is within the threshold of some ZCTA overlapping the claim's county) ->
  class 'coordinates wrong' (county_ok) / 'zipcode wrong' (not county_ok, county known, coords near county) /
  'undecided'.
- `STATE_FIPS`: two-letter state abbreviation -> 2-digit state FIPS code (50 states, DC, 5 territories); the
  first two digits of an NFIP community number and of a county FIPS code are this code.

Location fix (walk-through part 3, decided with the user 2026-12-02; workspace notebooks 30 and 33, proposal in
`docs/drafts/location_fix_proposal.md`). The claim's block group (`censusGeoid`, 12 digits) is the referee of its
reported zipcode; `far_claims` / `classify_far` above are not used for it (kept for notebooks 08 and 17):
- `bg_zctas`: 2020 ZCTA-block file -> 2020 block group -> ZCTAs its blocks lie in (empty set: no block in a ZCTA);
- `bg10_zctas`: 2020-2010 block-group file -> 2010 block group -> ZCTAs of the 2020 block groups sharing land with
  it (the "2010 reading"; used only for numbers not in the 2020 list: 99.86% of those are 2010 numbers, T4);
- `zcta_shapes`: TIGER ZCTA shapes in metres (EPSG:5070);
- `zip_case`: one case per claim and the zipcode to use:
  OK (zipcode among the block group's ZCTAs), A (code is not a 2020 ZCTA), B (a ZCTA, but not among the block
  group's), C (no code: missing, 99999, 00000), unknown (no usable block group). A and C get the block group's
  ZCTA when it has exactly one, else they are dropped (`zcta` missing). B keeps its zipcode; `zip_mismatch` when the
  reported ZCTA does not share a border with any ZCTA of the block group (gap > 0 m, exact). A number in the 2020
  list is always read as 2020 (T5 ambiguous, user: 2020 reading only).

Rated community against the ZCTA (workspace notebook 30 §4, 2026-12-02/03; T8: the mismatches are errors, not outdated
numbers; T9a: the flood event cannot say reliably which of the two fields is wrong):
- `community_shapes`: FEMA NFIP Community Layer (No Overlaps Whole 2024v1) -> one polygon per community number, metres;
- `community_reach`: per claim, does its community's polygon overlap its ZCTA (shared area > 0; touching = no)?
'''
import numpy as np
import pandas as pd

STATE_FIPS = {
    'AL': '01', 'AK': '02', 'AZ': '04', 'AR': '05', 'CA': '06', 'CO': '08', 'CT': '09', 'DE': '10', 'DC': '11',
    'FL': '12', 'GA': '13', 'HI': '15', 'ID': '16', 'IL': '17', 'IN': '18', 'IA': '19', 'KS': '20', 'KY': '21',
    'LA': '22', 'ME': '23', 'MD': '24', 'MA': '25', 'MI': '26', 'MN': '27', 'MS': '28', 'MO': '29', 'MT': '30',
    'NE': '31', 'NV': '32', 'NH': '33', 'NJ': '34', 'NM': '35', 'NY': '36', 'NC': '37', 'ND': '38', 'OH': '39',
    'OK': '40', 'OR': '41', 'PA': '42', 'RI': '44', 'SC': '45', 'SD': '46', 'TN': '47', 'TX': '48', 'UT': '49',
    'VT': '50', 'VA': '51', 'WA': '53', 'WV': '54', 'WI': '55', 'WY': '56',
    'AS': '60', 'GU': '66', 'MP': '69', 'PR': '72', 'VI': '78'}


def haversine_km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2)**2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2)**2
    return 2 * 6371.0088 * np.arcsin(np.sqrt(a))


def zcta_points(shapefile):
    ''' TIGER ZCTA shapefile (2020 ZCTAs) -> DataFrame indexed by `zip5` with zlat, zlon, r_km, thr_km '''
    import pyogrio
    z = pyogrio.read_dataframe(shapefile, columns=['ZCTA5CE20', 'ALAND20', 'INTPTLAT20', 'INTPTLON20'], read_geometry=False)
    z = z.rename(columns={'ZCTA5CE20': 'zip5'})
    z['zlat'] = z['INTPTLAT20'].astype(float)
    z['zlon'] = z['INTPTLON20'].astype(float)
    z['r_km'] = np.sqrt(z['ALAND20'].astype(float) / np.pi) / 1000.
    z['thr_km'] = 3 * z['r_km'] + 8
    return z.set_index('zip5')


def zcta_county(relfile):
    ''' Census 2020 ZCTA-county relationship file -> (set of (zcta, county) pairs, Series county -> list of ZCTAs) '''
    rel = pd.read_csv(relfile, sep='|', dtype=str, usecols=['GEOID_ZCTA5_20', 'GEOID_COUNTY_20']).dropna().drop_duplicates()
    pairs = set(zip(rel['GEOID_ZCTA5_20'], rel['GEOID_COUNTY_20']))
    return pairs, rel.groupby('GEOID_COUNTY_20')['GEOID_ZCTA5_20'].apply(list)


def far_claims(cl, z):
    ''' adds zip_is_zcta, has_coords, d_km, thr_km, far to a copy of `cl` (needs zip5, lat, lon) '''
    cl = cl.copy()
    cl['zip_is_zcta'] = cl['zip5'].isin(z.index)
    cl['has_coords'] = cl['lat'].notna() & cl['lon'].notna()
    ev = cl['zip_is_zcta'] & cl['has_coords']
    zz = z.loc[cl.loc[ev, 'zip5']]
    cl.loc[ev, 'd_km'] = haversine_km(cl.loc[ev, 'lat'].values, cl.loc[ev, 'lon'].values, zz['zlat'].values, zz['zlon'].values)
    cl.loc[ev, 'thr_km'] = zz['thr_km'].values
    cl['far'] = ev & (cl['d_km'] > cl['thr_km'])
    return cl


def classify_far(far, z, pairs, county_zctas):
    ''' far claims (needs zip5, county5, lat, lon) -> copy with county_known, county_ok, coords_near_county, cls '''
    far = far.copy()
    far['county_known'] = far['county5'].isin(county_zctas.index)
    far['county_ok'] = [(zp, ct) in pairs for zp, ct in zip(far['zip5'], far['county5'])]
    far['coords_near_county'] = False
    need = far['county_known'] & ~far['county_ok']
    out = pd.Series(False, index=far.index[need])
    for ct, g in far[need].groupby('county5'):
        zs = z.loc[[x for x in county_zctas[ct] if x in z.index]]
        d = haversine_km(g['lat'].values[:, None], g['lon'].values[:, None], zs['zlat'].values[None, :], zs['zlon'].values[None, :])
        out.loc[g.index] = (d <= zs['thr_km'].values[None, :]).any(axis=1)
    far.loc[need, 'coords_near_county'] = out
    far['cls'] = 'undecided'
    far.loc[far['county_ok'], 'cls'] = 'coordinates wrong'
    far.loc[~far['county_ok'] & far['county_known'] & far['coords_near_county'], 'cls'] = 'zipcode wrong'
    return far


NO_CODE = ('99999', '00000')


def bg_zctas(blockfile):
    ''' Census 2020 ZCTA-block relationship -> Series: 2020 block group (12 digits) -> frozenset of 2020 ZCTAs.
    Every 2020 block group is in the index; one whose blocks lie in no ZCTA maps to an empty set. '''
    b = pd.read_csv(blockfile, sep='|', dtype=str, usecols=['GEOID_ZCTA5_20', 'GEOID_TABBLOCK_20'], encoding='utf-8-sig')
    b = b.dropna(subset=['GEOID_TABBLOCK_20'])
    b['bg'] = b['GEOID_TABBLOCK_20'].str[:12]
    z = b.dropna(subset=['GEOID_ZCTA5_20']).groupby('bg')['GEOID_ZCTA5_20'].agg(frozenset)
    return z.reindex(sorted(set(b['bg']))).map(lambda s: s if isinstance(s, frozenset) else frozenset())


def bg10_zctas(relfile, zctas20):
    ''' Census 2020-2010 block-group relationship + `bg_zctas` output -> Series: 2010 block group -> frozenset of
    the 2020 ZCTAs of the 2020 block groups that share land (AREALAND_PART > 0) with it. '''
    r = pd.read_csv(relfile, sep='|', dtype=str, usecols=['GEOID_BLKGRP_20', 'GEOID_BLKGRP_10', 'AREALAND_PART'], encoding='utf-8-sig')
    r = r[pd.to_numeric(r['AREALAND_PART']) > 0].dropna(subset=['GEOID_BLKGRP_10', 'GEOID_BLKGRP_20'])
    r = r.assign(z=r['GEOID_BLKGRP_20'].map(zctas20)).dropna(subset=['z'])
    return r.groupby('GEOID_BLKGRP_10')['z'].agg(lambda s: frozenset().union(*s))


def zcta_shapes(shapefile):
    ''' TIGER ZCTA shapefile (2020 ZCTAs) -> GeoDataFrame indexed by zip5, in metres (EPSG:5070) '''
    import geopandas as gpd
    z = gpd.read_file(shapefile, columns=['ZCTA5CE20'], engine='pyogrio')
    return z.rename(columns={'ZCTA5CE20': 'zip5'}).set_index('zip5').to_crs(5070)


def zcta_gap_m(zip5, zctas, shapes):
    ''' smallest distance in metres between the shape of `zip5` and the shapes of `zctas` (0 = they touch or
    overlap); NaN when a shape is missing '''
    others = [s for s in zctas if s in shapes.index]
    if zip5 not in shapes.index or not others:
        return np.nan
    return float(shapes.loc[others].distance(shapes.geometry[zip5]).min())


def zip_case(cl, zctas20, zctas10, shapes):
    ''' claims with `zip5` (5-character string or missing) and `bg` (12-digit block group or missing) ->
    DataFrame on the same index:
    - `bg_vintage`: '2020' (number in the 2020 list), '2010' (only in the 2010 list), '' (missing or in neither);
    - `case`: 'OK', 'A', 'B', 'C', 'unknown' (see the module docstring);
    - `zcta`: the zipcode to use (reported, or assigned for A / C); missing = drop the claim (no location);
    - `zip_assigned`: A / C given the only ZCTA of the block group;
    - `gap_m` (B only) and `zip_mismatch` (B whose ZCTAs do not touch; a missing shape counts as not touching).
    `shapes` (from `zcta_shapes`) also defines the valid ZCTAs. '''
    zip5 = cl['zip5'].astype('string')
    bg = cl['bg'].astype('string')
    in20 = bg.isin(zctas20.index).fillna(False).to_numpy(bool)
    in10 = (~in20) & bg.isin(zctas10.index).fillna(False).to_numpy(bool)
    out = pd.DataFrame(index=cl.index)
    out['bg_vintage'] = np.where(in20, '2020', np.where(in10, '2010', ''))
    reading = [zctas20[g] if a else zctas10[g] if b else frozenset() for g, a, b in zip(bg, in20, in10)]
    no_code = (zip5.isna() | zip5.isin(NO_CODE)).fillna(True).to_numpy(bool)
    valid = zip5.isin(shapes.index).fillna(False).to_numpy(bool) & ~no_code
    inside = np.array([v and (z in r) for z, r, v in zip(zip5, reading, valid)], dtype=bool)
    usable = np.array([len(r) > 0 for r in reading], dtype=bool)
    out['case'] = np.select([no_code, ~valid, ~usable, inside], ['C', 'A', 'unknown', 'OK'], 'B')
    # A and C: the block group's only ZCTA, else drop
    single = np.array([next(iter(r)) if len(r) == 1 else None for r in reading], dtype=object)
    ac = np.isin(out['case'].to_numpy(), ['A', 'C'])
    out['zcta'] = pd.Series(np.where(ac, single, zip5.to_numpy(dtype=object)), index=cl.index, dtype='string')
    out['zip_assigned'] = ac & pd.notna(single)
    # B: border rule
    isb = (out['case'] == 'B').to_numpy()
    out['gap_m'] = np.nan
    pairs = {(z, r) for z, r, b in zip(zip5, reading, isb) if b}
    gaps = {p: zcta_gap_m(p[0], p[1], shapes) for p in pairs}
    out.loc[isb, 'gap_m'] = [gaps[(z, r)] for z, r, b in zip(zip5, reading, isb) if b]
    out['zip_mismatch'] = isb & ~(out['gap_m'] == 0).to_numpy()
    return out


def community_shapes(parquet):
    ''' FEMA NFIP Community Layer (`raw-fema/NfipCommunityLayerNoOverlapsWhole_2024v1.parquet`, notebook 30 §4a) ->
    GeoDataFrame indexed by the 6-digit community number, one (multi)polygon per number (the layer repeats some numbers:
    dissolved), in metres (EPSG:5070). Polygons without a number are left out. '''
    import geopandas as gpd
    c = gpd.read_parquet(parquet, columns=['cis_cid', 'geometry'])
    c = c.dropna(subset=['cis_cid']).to_crs(5070).dissolve('cis_cid')
    c.index.name = 'community'
    return c[['geometry']]


def community_reach(zcta, community, zshapes, cshapes):
    ''' per claim (two aligned Series: ZCTA, 6-digit community number) -> boolean Series on the same index:
    True = the community's polygon shares area with the ZCTA's, False = no shared area (touching only included),
    missing = the community is not in `cshapes` or the ZCTA not in `zshapes`. Shapes from `zcta_shapes` and
    `community_shapes` (same CRS). '''
    import shapely
    claims = pd.DataFrame({'zcta': zcta.astype('string'), 'community': community.astype('string')})
    pairs = claims.dropna().drop_duplicates()
    pairs = pairs[pairs['zcta'].isin(zshapes.index) & pairs['community'].isin(cshapes.index)]
    area = shapely.area(shapely.intersection(zshapes.geometry.reindex(pairs['zcta']).to_numpy(),
                                             cshapes.geometry.reindex(pairs['community']).to_numpy()))
    reach = pd.Series(area > 0, index=pd.MultiIndex.from_frame(pairs), dtype='boolean')
    return pd.Series(reach.reindex(pd.MultiIndex.from_frame(claims)).to_numpy(), index=claims.index, dtype='boolean')
