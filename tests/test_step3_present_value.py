import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from step3_present_value import map_applicants, percentile_scores


class PresentValueTests(unittest.TestCase):
    def test_aliases_and_quarantine(self):
        names = ['UBTECH ROBOTICS CORP LTD', 'SHENZHEN YOUSHIJIE ROBOT CO LTD',
                 'SHANGHAI KEPLER EXPLORATION ROBOT CO LTD', 'SHANGHAI KEPLER ROBOT CO LTD',
                 'UNION BROTHER MACHINERY COMPANY', 'FOURIER POWER BEIJING TECHNOLOGY CO LTD',
                 'FOURIER POWER BEIJING TECHNOLOGY CO LTD']
        data = pd.DataFrame({'psn_name': names, 'han_name': names,
                             'psn_sector': ['UNKNOWN'] * len(names), 'person_ctry_code': ['CN'] * len(names),
                             'docdb_family_id': [1, 2, 3, 4, 5, 87674064, 999]})
        x = map_applicants(data)
        self.assertEqual(list(x.firm[:4]), ['UBTECH ROBOTICS', 'UBTECH ROBOTICS', 'SHANGHAI KEPLER ROBOT', 'SHANGHAI KEPLER ROBOT'])
        self.assertFalse(x.included.iloc[4])
        self.assertTrue(x.roster_excluded.iloc[4])
        self.assertEqual(x.firm.iloc[5], 'FOURIER INTELLIGENCE')
        self.assertNotEqual(x.firm.iloc[6], 'FOURIER INTELLIGENCE')

    def test_missing_indicator_bounds(self):
        t = pd.DataFrame({'influence': [1., np.nan], 'volume': [1., 2.],
                          'success': [1., np.nan], 'globalization': [1., np.nan]}, index=['A', 'B'])
        x = percentile_scores(t)
        self.assertEqual(x.loc['A', 'metrics_observed'], 4)
        self.assertEqual(x.loc['B', 'metrics_observed'], 1)
        self.assertAlmostEqual(x.loc['B', 'present_lower'], 25)
        self.assertAlmostEqual(x.loc['B', 'present_upper'], 100)
        self.assertAlmostEqual(x.loc['B', 'present_score'], 62.5)
        self.assertEqual(x.loc['B', 'evidence_level'], 'LOW_EVIDENCE')


if __name__ == '__main__':
    unittest.main()
