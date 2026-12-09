''' tests for floody.data.FEMA.prepare on a toy table (no file, no FLOODY_DATA) '''
import numpy as np
import pytest
from astropy.table import Table

from floody.data import FEMA


def _fema(n_zip=40, n_months=12, seed=0):
    ''' FEMA on a toy table: every zipcode-month has a treated row, two in three also a control row '''
    rng = np.random.default_rng(seed)
    rows = [(z, 2010 + m // 6, 1 + m % 6, arm) for z in range(n_zip) for m in range(n_months)
            for arm in (True, False) if arm or (z + m) % 3 != 0]
    zipcode, year, month, treated = map(np.array, zip(*rows))
    n = len(rows)
    t = Table({'ZIPCODE': 10000 + zipcode, 'YEAROFLOSS': year, 'MONTHOFLOSS': month, 'CRS_TREAT': treated,
               'paid_claim_per_policy': 1000. + np.arange(n)})          # distinct outcomes: rows can be traced
    for c in FEMA.COVARIATES:
        t[c] = rng.uniform(1., 100., n)
    f = FEMA.__new__(FEMA)                         # prepare only reads `_data`
    f._data = t
    return f


def _part_of_row(parts, n):
    ''' part name per table row, checking that every row is in exactly one part and arm '''
    where = np.full(n, '', dtype=object)
    for name in parts:
        for arm in ('treated', 'control'):
            idx = parts[name][arm][2]
            assert (where[idx] == '').all(), 'row in two parts'
            where[idx] = name
    assert (where != '').all(), 'row in no part'
    return where


@pytest.mark.parametrize('split_by', ['random', 'zipcode', 'event'])
@pytest.mark.parametrize('seed', [1, 2, 3])
def test_prepare_rows_arms_and_index(split_by, seed):
    f = _fema()
    t = f._data
    parts = f.prepare(split_by=split_by, val_fraction=0.2, test_fraction=0.2, seed=seed)
    _part_of_row(parts, len(t))
    for name in parts:
        for arm in ('treated', 'control'):
            Y, X, idx = parts[name][arm]
            assert len(Y) == len(X) == len(idx) and X.shape[1] == len(FEMA.COVARIATES)
            # index points back to the rows: outcome, covariates (log10 where listed), arm
            assert np.array_equal(Y, np.log10(np.asarray(t['paid_claim_per_policy'][idx])))
            for j, c in enumerate(FEMA.COVARIATES):
                expect = np.asarray(t[c][idx])
                assert np.allclose(X[:, j], np.log10(expect) if c in FEMA.LOG10 else expect)
            assert (np.asarray(t['CRS_TREAT'][idx]) == (arm == 'treated')).all()


@pytest.mark.parametrize('split_by', ['zipcode', 'event'])
@pytest.mark.parametrize('seed', [1, 2, 3])
def test_prepare_groups_and_arm_pairs_stay_together(split_by, seed):
    f = _fema()
    t = f._data
    parts = f.prepare(split_by=split_by, val_fraction=0.2, test_fraction=0.2, seed=seed)
    where = _part_of_row(parts, len(t))
    # no group (zipcode, or year-month) in two parts
    g = f.groups(split_by)
    for label in np.unique(g):
        assert len(set(where[g == label])) == 1
    # the treated and control rows of a zipcode-month are in the same part
    key = np.char.add(np.asarray(t['ZIPCODE']).astype(str),
                      np.char.add('-', (np.asarray(t['YEAROFLOSS']) * 100 + np.asarray(t['MONTHOFLOSS'])).astype(str)))
    pairs = 0
    for k in np.unique(key):
        rows = key == k
        pairs += rows.sum() == 2
        assert len(set(where[rows])) == 1
    assert pairs > 0                               # the toy table does contain both-arm zipcode-months
