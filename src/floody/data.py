'''

module to interface with different datasets 

'''
import os
import numpy as np 
import pandas as pd
import geopandas as gpd
from astropy.table import Table


class ZipData(object): 
    def __init__(self): 
        ''' generic base database where ZIPCODE is one of the columns. This
        class will have a number of convenient methods for dealing with zipcode
        data.
        '''
        self._data = None 

    def _find_zipcode(self, zcode, col): 
        ''' find value corresponding to zipcode for column col 

        args: 
            zcode: int, specifying the zipcode 

            col: str, specifying the column 
        '''
        is_zcode = (self._data['ZIPCODE'] == zcode) 

        if np.sum(is_zcode) == 0: 
            print('zipcode %i has no entry' % zcode) 
            return None  # there are no zipcodes 

        return self._data[col][is_zcode]

    def columns(self): 
        return self._data.columns


class FEMA(ZipData): 
    def __init__(self, file='floody.fema.compiled.hdf5'): 
        ''' compiled FEMA table (astropy Table in HDF5).

        kwargs:
            file: path relative to `data_dir()`, or absolute. Default: Hahn's
                `floody.fema.compiled.hdf5`; our builds from NFIP v3:
                'build/floody.fema.v3.i.hdf5', 'build/floody.fema.v3.iii.hdf5'.
        '''
        self.file = file
        self.path = os.path.join(data_dir(), file)     # absolute `file` stays as is
        self._data = _load_data(file)

    # covariates X in the order the flows expect; log10 applied to income, population
    COVARIATES = ['mean_monthly_rainfall', 'flood_risk100', 'median_household_income',
                  'population', 'renter_fraction', 'educated_fraction', 'white_fraction']
    LOG10 = ['median_household_income', 'population']

    def groups(self, split_by):
        ''' group label per row for the validation/test split.

        args:
            split_by: 'random' (rows, returns None), 'zipcode' (unseen places),
                or 'event' (unseen (year, month of loss), i.e. unseen storms)
        '''
        if split_by == 'random': return None
        if split_by == 'zipcode': return np.asarray(self._data['ZIPCODE']).astype(int)
        if split_by == 'event':
            return (np.asarray(self._data['YEAROFLOSS']).astype(int) * 100 +
                    np.asarray(self._data['MONTHOFLOSS']).astype(int))
        raise ValueError("split_by must be 'random', 'zipcode' or 'event'")

    def prepare(self, split_by='event', val_fraction=0.1, test_fraction=0.1, seed=2):
        ''' training data for CausalFlow, split once on the full table and then
        by treatment arm, so held-out groups are unseen by both arms.

        Y = log10 `paid_claim_per_policy`; X = COVARIATES with log10 on LOG10;
        treatment = `CRS_TREAT`. Raises ValueError if any Y or X is not finite.

        kwargs:
            split_by: see `groups` (default 'event': chosen 2026-12-09, workspace Plan 3b).
            val_fraction, test_fraction: fractions of all rows (see
                `causalflow.split.train_val_test`).
            seed: int, seed of the split (default 2: chosen 2026-12-14 by S1–S3 of workspace notebook 06 §1e and §1h;
                1 from 2026-12-09, the `t.*` test studies).

        returns:
            dict {'train'|'val'|'test': {'treated'|'control': (Y, X, index)}}
            with Y (N,), X (N, 7) and `index` the rows of the compiled table.
        '''
        from causalflow.split import train_val_test

        Y = np.log10(np.asarray(self._data['paid_claim_per_policy'], dtype=float))
        X = np.array([np.asarray(self._data[c], dtype=float) for c in self.COVARIATES]).T
        for c in self.LOG10:
            j = self.COVARIATES.index(c)
            X[:, j] = np.log10(X[:, j])
        bad = ~(np.isfinite(Y) & np.isfinite(X).all(axis=1))
        if bad.any():
            raise ValueError('%i rows with a non-finite outcome or covariate (missing, or log10 of a value <= 0), '
                             'first rows: %s' % (bad.sum(), np.flatnonzero(bad)[:5].tolist()))
        treated =np.asarray(self._data['CRS_TREAT']).astype(bool)

        parts = dict(zip(['train', 'val', 'test'],
                         train_val_test(len(Y), val_fraction=val_fraction,
                                        test_fraction=test_fraction,
                                        groups=self.groups(split_by), seed=seed)))
        out = {}
        for name, idx in parts.items():
            out[name] = {}
            for arm, keep in (('treated', treated[idx]), ('control', ~treated[idx])):
                out[name][arm] = (Y[idx][keep], X[idx][keep], idx[keep])
        return out

    def prepare_train_test(self, sample, split=0.9, seed=42): 
        ''' prepare training and testing datasets (numpy arrays) for CausalFlow

        args: 
            sample: str, specifying whether 'treated' or 'control' sample. 


        kwargs: 
            split: float between 0-1 specifying the train/test split. 
                (Default: 0.9) 
            seed: random seed for shuffling the data. Order will be preserved
                for same seed.

        return: 
            train_data, test_data: np.array, specifying the training and
                testing data. 

        '''
        # data will be read in this column order 
        columns = ['paid_claim_per_policy', # claim paid per policy 
                   'mean_monthly_rainfall', # mean monthly rainfall 
                   'flood_risk100', #'flood_risk_avg_score' we're using 'flood risk 100 as a proxy for flood risk average score 
                   'median_household_income',
                   'population', 
                   'renter_fraction', 
                   'educated_fraction',
                   'white_fraction'] 

        treated = self._data['CRS_TREAT'] 
        if sample == 'treated':  # treated sample
            keep = treated
        elif sample == 'control':  # control sample 
            keep = ~treated
        else: raise ValueError

        data = np.array([self._data[col] for col in columns]).T[keep]

        # shuffle dataset 
        ishfl = np.arange(data.shape[0])
        np.random.seed(seed) 
        np.random.shuffle(ishfl)

        # train data split 
        Ntrain = int(split * float(data.shape[0]))

        return data[ishfl][:Ntrain], data[ishfl][Ntrain:]


class Forecast(ZipData): 
    def __init__(self): 
        ''' precipitation forecasts from CMIP6 models 
        '''
        self._data = _load_data('floody.cmip6.precip_forecast.hdf5')

        # latitude grid 
        self.lat_grid = np.linspace(-89.25, 89.25, 120)
        self.dlat = 1.5

        # longitude_grid
        self.lon_grid = np.linspace(0, 358.5, 240)
        self.dlon = 1.5

    def forecast_latlon(self, lat, lon, year, month): 
        ''' Given latitude and longitude, interpolate precipitation forecast
        bilinearly from the 4 surrounding grid points for given year and month.

        args:
            lat: float, latitude 
            lon: float, longitude
            year: int, year 
            month: int, month 
        '''
        if lat < self.lat_grid[0] or lat > self.lat_grid[-1]: raise ValueError('latitude out of range') 
        if lon < self.lon_grid[0] or lon > self.lon_grid[-1]: raise ValueError('longitude out of range') 

        i_lat = np.digitize(lat, self.lat_grid) # get latitude bins
        i_lon = np.digitize(lon, self.lon_grid) # get longitude bins

        # specified precipitation 
        precip = self._data['precip.%i.%i' % (year, month)] 

        # precipitation predicted by the models, bilinear (cloud-in-cell) interpolation:
        # each corner is weighted by the area of the sub-rectangle opposite to it
        predict = 1./(self.dlat * self.dlon) * (
                (precip[240*i_lat + i_lon] * (lat - self.lat_grid[i_lat-1]) * (lon - self.lon_grid[i_lon-1])) +
                (precip[240*i_lat + i_lon - 1] * (lat - self.lat_grid[i_lat-1]) * (self.lon_grid[i_lon] - lon)) +
                (precip[240*(i_lat-1) + i_lon] * (self.lat_grid[i_lat] - lat) * (lon - self.lon_grid[i_lon-1])) +
                (precip[240*(i_lat-1) + i_lon - 1] * (self.lat_grid[i_lat] - lat) * (self.lon_grid[i_lon] - lon))
                )
        return predict 


class FloodRisk(ZipData): 
    def __init__(self): 
        ''' Flood risk data compiled from the Floodrisk
        '''
        self._data = _load_data('floody.fsf.floodrisk_forecast.hdf5')


class Precip(ZipData): 
    def __init__(self): 
        ''' Precipitation data from PRISM
        '''
        self._data = _load_data('floody.prism.precip.hdf5', dtype='table')
        # the file stores longitudes under `lat` and latitudes under `long`
        # (inherited from the raw PRISM zipcode CSV); name them from the values
        _name_latlon(self._data, 'lat', 'long')


class Census(ZipData): 
    def __init__(self): 
        ''' ACS Census data from 2016-2020
        '''
        self._data = _load_data('floody.acs_census.hdf5', dtype='table') 


def _name_latlon(table, col_a, col_b):
    ''' rename two coordinate columns to `latitude` and `longitude`, whichever
    of the two holds which. Latitudes lie within [-90, 90]; US longitudes go
    beyond (west of -90 deg), so the column with |value| > 90 is the longitude.
    Raises ValueError if this does not single out one column (e.g. a table
    with only eastern-US points).
    '''
    big_a = np.nanmax(np.abs(table[col_a])) > 90.
    big_b = np.nanmax(np.abs(table[col_b])) > 90.
    if big_a == big_b:
        raise ValueError('cannot tell latitude from longitude in columns %s, %s' % (col_a, col_b))
    lon, lat = (col_a, col_b) if big_a else (col_b, col_a)
    table.rename_columns([lat, lon], ['latitude', 'longitude'])


def data_dir():
    ''' directory with the floody data files, from the environment variable
    FLOODY_DATA
    '''
    path = os.environ.get('FLOODY_DATA')
    if path is None:
        raise EnvironmentError('set the environment variable FLOODY_DATA to the directory with the floody data files')
    if not os.path.isdir(path):
        raise NotADirectoryError('FLOODY_DATA=%s is not a directory' % path)
    return path


def _load_data(filename, dtype='table'):
    ''' load a data file from data_dir()
    '''
    path = os.path.join(data_dir(), filename)
    if dtype == 'table':
        return Table.read(path)
    elif dtype == 'gpd':
        return gpd.read_file(path)
    else:
        raise ValueError('unknown dtype %s' % dtype)


def read_zipshape(zipcodes): 
    ''' select shape files for given zipcodes from following file: 
    https://catalog.data.gov/dataset/tiger-line-shapefile-2022-nation-u-s-2020-census-5-digit-zip-code-tabulation-area-zcta5
    '''
    data = _load_data('tl_2022_us_zcta520/tl_2022_us_zcta520.shp', dtype='gpd')

    # some sensible renaming of the columns 
    data = data.rename(columns={'ZCTA5CE20': 'ZIPCODE',
                                  'INTPTLAT20': 'LATITUDE',
                                  'INTPTLON20': 'LONGITUDE'})
    
    # select specifieid zipshapes  
    is_zips = np.zeros(len(data)).astype(bool)
    for z in zipcodes: 
        is_zip = np.array(data['ZIPCODE']).astype(int) == z
        if np.sum(is_zip) != 1:
            raise ValueError('Zipcode %i not list the list' % z) 
        is_zips[is_zip] = True

    return data[is_zips]


def get_X(zipcodes, latitude, longitude, year, scenario='average'): 
    ''' get compiled covariates X for specified year 

    Hahn's forecast covariates (old CMIP6 file, PRISM 2022, ACS 2016-20 nominal): superseded by `forecast_X` (2026-12-10),
    kept only for the notebooks that compare with it (workspace 03 §2, 24 §2; Hahn's doc/nb).
    '''
    # check inputs
    if year not in [2022, 2030, 2040, 2052]: raise ValueError 
    if scenario not in ['average', 'max']: raise ValueError

    assert len(zipcodes) == len(latitude)
    assert len(zipcodes) == len(longitude)

    prism   = Precip()
    fsf     = FloodRisk()
    acs     = Census()
    cmip    = Forecast()

    X_20XX = np.empty((len(zipcodes), 7))
    for i, zcode in enumerate(zipcodes):
        # precipitation 
        if year == 2022: 
            # maximum monthly precipitation in 2022
            X_20XX[i,0] = np.max(prism._find_zipcode(zcode, 'precip.2022'))
        else: 
            if scenario == 'average': 
                # average scenario based on the mean of the CMIP6 forecasts  

                # maximum monthly precipitation in 20XX
                _precip = []
                for month in range(1, 13):
                    _precip.append(cmip.forecast_latlon(latitude[i], longitude[i] % 360, 2022, month))
                # mean of max annual monthly preciptiation of 36 models
                max2022 = np.mean(np.max(np.array(_precip), axis=0)) 

                _precip = []
                for month in range(1, 13):
                    _precip.append(cmip.forecast_latlon(latitude[i], longitude[i] % 360, year, month))

                X_20XX[i,0] = (np.mean(np.max(np.array(_precip), axis=0)) - max2022) + np.max(prism._find_zipcode(zcode, 'precip.2022'))

            elif scenario == 'max': 
                # worst case scenario based on the max of the CMIP6 forecasts in over a 5 year period
                
                _precip = []
                for _y in range(year-4, year+1): 
                    for month in range(1, 13):
                        _precip.append(cmip.forecast_latlon(latitude[i], longitude[i] % 360, _y, month))

                X_20XX[i,0] = np.max(np.array(_precip))

        # flood risk100 
        if year == 2022: # 2022
            X_20XX[i,1] = fsf._find_zipcode(zcode, 'risk100.2022')[0]
        else: 
            # interpolate between 2022-2052
            _risk2052 = fsf._find_zipcode(zcode, 'risk100.2052')[0]
            _risk2022 = fsf._find_zipcode(zcode, 'risk100.2022')[0]
            X_20XX[i,1] = _risk2022 + (_risk2052 - _risk2022)/30. * (year - 2022)

        # median income
        X_20XX[i,2] = acs._find_zipcode(zcode, 'income')[0]

        # population
        X_20XX[i,3] = acs._find_zipcode(zcode, 'population')[0]

        # renter fraction
        X_20XX[i,4] = acs._find_zipcode(zcode, 'renter_fraction')[0]

        # educated fraction
        X_20XX[i,5] = acs._find_zipcode(zcode, 'educated_fraction')[0]

        # white fraction
        X_20XX[i,6] = acs._find_zipcode(zcode, 'white_fraction')[0]

    return X_20XX


# Forecast covariates per ZCTA (user, 2026-12-10; floody Plan "After the training file" §4). Climates: 'baseline' = rain of the
# 1991-2020 climate (PRISM), FSF 2022, ACS release FORECAST_RELEASE; each SSP = around 2052: baseline rain x LOCA2 ratio R
# (2038-2067 / 1991-2020), FSF 2052, the same ACS release (census held fixed: an assumption). Scenarios: 'average' = PRISM p50,
# 'worst' = PRISM p90 of the 30 yearly wettest months (workspace notebooks 24 §4, 31).
FORECAST_RELEASE = 2024
FORECAST_SSPS = ('ssp245', 'ssp370', 'ssp585')
FORECAST_CLIMATES = ('baseline',) + FORECAST_SSPS
FORECAST_SCENARIOS = ('average', 'worst')
# column of `forecast_inputs_zcta.parquet` with the rain of each (climate, scenario)
FORECAST_RAIN = {**{('baseline', 'average'): 'prism_p50', ('baseline', 'worst'): 'prism_p90'},
                 **{(ssp, s): s for ssp in FORECAST_SSPS for s in FORECAST_SCENARIOS}}
FORECAST_FLAGS = ('fsf_missing', 'fsf_no_properties', 'acs_missing', 'acs_income_missing')
# `rain_extrapolated` = share of training rows with rain >= the forecast value below this (user, 2026-12-07; notebook 31 §7)
RAIN_SHARE_MIN = 0.01


def read_forecast_rain(path=None):
    ''' forecast rain per city ZCTA and SSP, `raw-loca2/forecast_inputs_zcta.parquet` in FLOODY_DATA (or the file `path`; built in
    workspace notebook 24 §4) -> DataFrame indexed by (zcta, ssp) with prism_p50, prism_p90, R, average (= prism_p50 x R), worst
    (= prism_p90 x R), ... (mm; columns as in the file's README entry).
    '''
    path = path or os.path.join(data_dir(), 'raw-loca2', 'forecast_inputs_zcta.parquet')
    out = pd.read_parquet(path).astype({'zcta': str, 'ssp': str}).set_index(['zcta', 'ssp'])
    if not out.index.is_unique:
        raise ValueError('ZCTA-SSPs repeated in the forecast rain file')
    return out


def rain_share(values, train_rain):
    ''' share of the training rows whose rain is >= each value (g of workspace notebook 31 §7; `rain_extrapolated` = g <
    `RAIN_SHARE_MIN`). `train_rain`: the loss-month rain of the training rows (`mean_monthly_rainfall` of the training file).
    Raises ValueError if `train_rain` is empty or not finite, or a value is not finite.
    '''
    t = np.sort(np.asarray(train_rain, dtype=np.float64))
    v = np.asarray(values, dtype=np.float64)
    if len(t) == 0 or not np.isfinite(t).all():
        raise ValueError('training rain empty or not finite')
    if not np.isfinite(v).all():
        raise ValueError('forecast rain not finite')
    return (len(t) - np.searchsorted(t, v, side='left')) / len(t)


def forecast_X(zctas, release=FORECAST_RELEASE, rain=None, fsf=None, census=None, cpi=None, train_rain=None, base=None):
    ''' forecast covariates X of the given 2020 ZCTAs, with the definitions of the training file (`floody.build`; names and order of
    `FEMA.COVARIATES`, values not in log10: `floody.covariates` takes the log10 as `FEMA.prepare` does).

    args:
        zctas: 2020 ZCTAs, 5-digit strings or ints; no repeats
    kwargs:
        release: ACS 5-year release (last year) of the census covariates, for every climate (user, 2026-12-10: 2024 = 2020-24)
        rain, fsf, census, cpi: inputs as returned by `read_forecast_rain`, `build.read_fsf`, `build.read_acs`, `build.read_cpi`
            (default: read from FLOODY_DATA; `census` needs `release` among its releases)
        train_rain: loss-month rain of the training rows; if given, adds `rain_share` and `rain_extrapolated`
        base: dollars of the income (default `build.CPI_BASE` = 2024, as the training file)

    returns:
        DataFrame indexed by (climate, scenario, zcta), climate in `FORECAST_CLIMATES`, scenario in `FORECAST_SCENARIOS`, with
        `FEMA.COVARIATES` and the flags `FORECAST_FLAGS` of `build.add_fsf` / `build.add_acs`, whose meaning is the training
        file's; a ZCTA with a flag keeps its row, the missing value NaN (`fsf_no_properties`: the file's 0). `attrs['periods']`:
        source and period of each covariate per climate. Raises ValueError if a ZCTA repeats or lacks rain for a climate.
    '''
    from floody import build
    base = build.CPI_BASE if base is None else base
    zctas = pd.Index([z if isinstance(z, str) else '%05d' % z for z in zctas], name='zcta')
    if not zctas.is_unique:
        raise ValueError('ZCTAs repeated: %s' % sorted(set(zctas[zctas.duplicated()])))
    rain = read_forecast_rain() if rain is None else rain
    fsf = build.read_fsf() if fsf is None else fsf
    census = build.read_acs(releases=(release,)) if census is None else census
    cpi = build.read_cpi() if cpi is None else cpi
    census = census[census.index.get_level_values('release') == release]
    if len(census) == 0:
        raise ValueError('no ACS release %d in census' % release)

    # census and FSF 2022 through the training file's own joins (no row left out), loss year = release - 2 -> that release
    static = build.add_acs(build.add_fsf(pd.DataFrame({'zcta': zctas, 'year': release - 2}), fsf, exclude=()),
                           census, cpi, exclude=(), base=base).set_index('zcta')
    risk2052 = fsf['pct_fs_risk_2052_100'].reindex(zctas).to_numpy()

    parts = {}
    for climate in FORECAST_CLIMATES:
        ssp = FORECAST_SSPS[0] if climate == 'baseline' else climate        # baseline rain: the same in every SSP row (checked)
        for scenario in FORECAST_SCENARIOS:
            col = FORECAST_RAIN[(climate, scenario)]
            r = rain[col].xs(ssp, level='ssp').reindex(zctas)
            if climate == 'baseline' and (rain[col].groupby(level='zcta').nunique() > 1).any():
                raise ValueError('%s differs between SSPs' % col)
            if r.isna().any():
                raise ValueError('no %s rain (%s) for %s' % (climate, scenario, sorted(r.index[r.isna()])))
            t = static[FEMA.COVARIATES[1:] + list(FORECAST_FLAGS)].copy()
            t.insert(0, 'mean_monthly_rainfall', r.to_numpy())
            if climate != 'baseline':
                t['flood_risk100'] = risk2052
            if train_rain is not None:
                t['rain_share'] = rain_share(t['mean_monthly_rainfall'], train_rain)
                t['rain_extrapolated'] = t['rain_share'] < RAIN_SHARE_MIN
            parts[(climate, scenario)] = t
    out = pd.concat(parts, names=['climate', 'scenario', 'zcta'])
    acs_period = 'census: ACS 5-year %d-%d, income in %d dollars (R-CPI-U-RS)' % (release - 4, release, base)
    out.attrs['periods'] = {
        'baseline': 'rain: PRISM 1991-2020, p50 (average) / p90 (worst) of the yearly wettest month; flood_risk100: FSF 2022; '
                    + acs_period,
        'ssp': 'rain: baseline x LOCA2 ratio R of the SSP (2038-2067 / 1991-2020, 21-model mean); flood_risk100: FSF 2052; '
               + acs_period + ' (held fixed)'}
    return out


def CityZipcodes(city):
    ''' return zipcode array given city 
    '''
    if city == 'houston': 
        zcodes = np.array([77002, 77003, 77004, 77005, 77006, 77007, 77008, 77009, 77010, 77011, 77012, 77013, 77014, 77015, 77016, 77017, 77018, 77019, 77020, 77021, 77022, 77023, 77024, 77025, 77026, 77027, 77028, 77029, 77030, 77031, 77032, 77033, 77034, 77035, 77036, 77037, 77038, 77039, 77040, 77041, 77042, 77043, 77044, 77045, 77046, 77047, 77048, 77049, 77050, 77051, 77053, 77054, 77055, 77056, 77057, 77058, 77059, 77060, 77061, 77062, 77063, 77064, 77065, 77066, 77067, 77068, 77069, 77070, 77071, 77072, 77073, 77074, 77075, 77076, 77077, 77078, 77079, 77080, 77082, 77083, 77084, 77085, 77086, 77087, 77088, 77089, 77090, 77092, 77093, 77094, 77095, 77096, 77098, 77099, 77301, 77302, 77303, 77304, 77306, 77316, 77318, 77327, 77328, 77336, 77338, 77339, 77345, 77346, 77354, 77355, 77356, 77357, 77362, 77365, 77372, 77373, 77375, 77377, 77378, 77379, 77380, 77381, 77382, 77384, 77385, 77386, 77388, 77389, 77396, 77401, 77406, 77407, 77423, 77429, 77430, 77433, 77441, 77447, 77449, 77450, 77459, 77461, 77469, 77471, 77477, 77478, 77479, 77480, 77484, 77486, 77489, 77493, 77494, 77498, 77502, 77503, 77504, 77505, 77506, 77510, 77511, 77515, 77517, 77520, 77521, 77530, 77531, 77532, 77534, 77535, 77536, 77539, 77541, 77545, 77546, 77550, 77551, 77554, 77562, 77563, 77565, 77566, 77568, 77571, 77573, 77575, 77578, 77581, 77583, 77584, 77586, 77587, 77590, 77591, 77598, 77650])
    elif city == 'capecoral': 
        zcodes = np.array([33901, 33903, 33903, 33904, 33905, 33905, 33907, 33908, 33909, 33912, 33913, 33913, 33914, 33916, 33917, 33917, 33919, 33920, 33921, 33922, 33928, 33931, 33936, 33956, 33957, 33971, 33972, 33990, 33990, 33991, 33993, 33993, 34134, 34134, 34135])
    elif city == 'chicago': 
        zcodes = np.array([60601, 60602, 60603, 60604, 60605, 60606, 60607, 60608, 60609, 60610, 60611, 60612, 60613, 60614, 60615, 60616, 60617, 60618, 60619, 60620, 60621, 60622, 60623, 60624, 60625, 60626, 60628, 60629, 60630, 60631, 60632, 60633, 60634, 60636, 60637, 60638, 60639, 60640, 60641, 60642, 60643, 60644, 60645, 60646, 60647, 60649, 60651, 60652, 60653, 60654, 60655, 60656, 60657, 60659, 60660, 60661, 60706, 60707, 60803, 60804, 60805, 60827])
    elif city == 'losangeles': 
        zcodes = np.array([90001, 90002, 90005, 90006, 90003, 90004, 90007, 90008, 90013, 90014, 90017, 90021, 90011, 90012, 90015, 90016, 90018, 90019, 90020, 90022, 90025, 90027, 90031, 90032, 90023, 90024, 90026, 90028, 90029, 90033, 90034, 90037, 90039, 90042, 90043, 90045, 90035, 90036, 90038, 90040, 90041, 90044, 90046, 90048, 90057, 90058, 90047, 90049, 90056, 90059, 90062, 90063, 90064, 90065, 90066, 90061, 90067, 90068, 90071, 90077])
    elif city == 'miami': 
        zcodes = np.array([33012, 33015, 33186, 33157, 33033, 33027, 33178, 33142, 33177, 33032, 33161, 33165, 33196, 33125, 33176, 33018, 33175, 33193, 33126, 33016, 33179, 33147, 33162, 33155, 33169, 33010, 33160, 33172, 33014, 33134, 33055, 33030, 33056, 33139, 33183, 33135, 33141, 33180, 33174, 33013, 33130, 33150, 33133, 33143, 33156, 33173, 33127, 33145, 33054, 33144, 33138, 33185, 33166, 33167, 33189, 33168, 33140, 33184, 33131, 33137, 33181, 33034, 33187, 33136, 33154, 33146, 33149, 33035, 33129, 33182, 33170, 33190, 33132, 33037, 33128, 33031, 33194, 33158, 33122, 33039, 33109])
    elif city == 'neworleans': 
        zcodes = np.array([70118, 70119, 70122, 70115, 70127, 70126, 70131, 70117, 70114,
       70125, 70124, 70128, 70130, 70129, 70116, 70113, 70112])
    elif city == 'newyorkcity': 
        zcodes = np.array([10001, 10002, 10003, 10004, 10005, 10006, 10007, 10009, 10010, 10011, 10012, 10013, 10014, 10016, 10017, 10018, 10019, 10021, 10022, 10023, 10024, 10025, 10026, 10027, 10029, 10030, 10031, 10032, 10033, 10034, 10035, 10036, 10038, 10039, 10040, 10044, 10128, 11201, 11203, 11204, 11205, 11207, 11208, 11209, 11210, 11211, 11212, 11213, 11214, 11215, 11216, 11217, 11218, 11219, 11220, 11221, 11222, 11223, 11224, 11225, 11226, 11228, 11229, 11230, 11231, 11232, 11233, 11234, 11235, 11236, 11237, 11238, 11239, 11004, 11005, 11101, 11102, 11103, 11104, 11105, 11106, 11354, 11355, 11356, 11357, 11358, 11360, 11361, 11362, 11363, 11364, 11365, 11366, 11367, 11368, 11369, 11370, 11372, 11373, 11374, 11375, 11377, 11378, 11379, 11385, 11411, 11413, 11414, 11415, 11416, 11417, 11418, 11419, 11420, 11421, 11422, 11423, 11426, 11427, 11428, 11429, 11432, 11433, 11434, 11435, 11436, 11691, 11692, 11693, 11694, 11697, 10451, 10452, 10453, 10454, 10455, 10456, 10457, 10458, 10459, 10460, 10460, 10461, 10462, 10463, 10464, 10464, 10465, 10466, 10467, 10468, 10468, 10469, 10470, 10471, 10472, 10472, 10473, 10474, 10301, 10302, 10303, 10304, 10305, 10306, 10307, 10308, 10309, 10310, 10312, 10314])
    else: 
        raise NotImplementedError
    return zcodes
