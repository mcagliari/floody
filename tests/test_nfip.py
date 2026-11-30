import numpy as np
import pandas as pd

from floody import nfip


def test_zip_number():
    z = pd.Series(['70605-0304', '07758', '985', '', None, '77001.0', 33050, 'abc', '7060-50304'], dtype=object)
    np.testing.assert_array_equal(nfip.zip_number(z).values,
                                  np.array([70605, 7758, 985, np.nan, np.nan, 77001, 33050, np.nan, np.nan]))
