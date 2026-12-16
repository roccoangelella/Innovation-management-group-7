import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from step3_present_value import (map_applicants, percentile_scores, compute_volume,
                                 compute_influence, compute_success, compute_globalization)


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

    def test_sony_stem_consistency_and_bilingual_renxing_shanghai(self):
        data = pd.DataFrame({
            'psn_name': [
                'SONY CORPORATION', 'SONY GROUP CORP', 'SONY GROUP CORPORATION',
                'RENXING ROBOT (SHANGHAI) CO., LTD.', 'HUMANOID ROBOT (SHANGHAI) CO., LTD.',
                'BEIJING RENXING ROBOT INNOVATION CENTER CO., LTD.',
            ],
            'han_name': [
                'SONY GROUP CORP', 'SONY GROUP CORP', 'SONY GROUP CORPORATION',
                'RENXING ROBOT (SHANGHAI) CO., LTD.', 'HUMANOID ROBOT (SHANGHAI) CO., LTD.',
                'BEIJING RENXING ROBOT INNOVATION CENTER CO., LTD.',
            ],
            'psn_sector': ['COMPANY', 'UNKNOWN', 'UNKNOWN', 'UNKNOWN', 'UNKNOWN', 'UNKNOWN'],
            'person_ctry_code': ['JP', '', '', '', 'CN', ''],
            'docdb_family_id': [10, 11, 12, 94568590, 94568590, 20],
        })
        x = map_applicants(data)
        self.assertEqual(list(x.firm[:3]), ['SONY CORPORATION'] * 3)
        self.assertEqual(list(x.firm[3:5]), ['RENXING ROBOT SHANGHAI', 'RENXING ROBOT SHANGHAI'])
        self.assertEqual(x.firm.iloc[5], 'BEIJING RENXING ROBOT INNOVATION CENTER')

    def test_hash_free_sort_order(self):
        t = pd.DataFrame({
            'influence': [np.nan, np.nan, np.nan],
            'volume': [0.01, 0.05, 0.05],
            'success': [np.nan, np.nan, np.nan],
            'globalization': [np.nan, np.nan, np.nan],
        }, index=['ZETA', 'BETA', 'ALPHA'])
        x = percentile_scores(t)
        self.assertEqual(list(x.index), ['ALPHA', 'BETA', 'ZETA'])

    def test_missing_indicator_bounds(self):
        t = pd.DataFrame({'influence': [1., np.nan], 'volume': [1., 2.],
                          'success': [1., np.nan], 'globalization': [1., np.nan]}, index=['A', 'B'])
        x = percentile_scores(t)
        self.assertEqual(x.loc['A', 'metrics_observed'], 4)
        self.assertEqual(x.loc['B', 'metrics_observed'], 1)
        self.assertAlmostEqual(x.loc['B', 'present_lower'], 25)
        self.assertAlmostEqual(x.loc['B', 'present_upper'], 100)
        self.assertTrue(pd.isna(x.loc['B', 'present_score']))
        self.assertTrue(pd.isna(x.loc['B', 'present_rank']))
        self.assertEqual(x.loc['A', 'present_rank'], 1)
        self.assertEqual(x.loc['B', 'evidence_level'], 'INSUFFICIENT_EVIDENCE')


    def setUp(self):
        self.k = 'docdb_family_id'
        self.cutoff = pd.Timestamp('2025-12-31')
        self.f = pd.DataFrame({'pub': pd.to_datetime(['2020-01-01'] * 10 + ['2025-01-01']),
                               'year': [2020] * 10 + [2025]},
                              index=pd.Index(range(1, 12), name=self.k))
        self.owners = pd.DataFrame({self.k: range(1, 12), 'firm': ['A'] * 5 + ['B'] * 5 + ['C']})

    def test_volume(self):
        links = pd.concat([self.owners, self.owners.iloc[[0]], pd.DataFrame({self.k: [1], 'firm': ['B']})])
        v = compute_volume(links, self.f)
        self.assertAlmostEqual(v['A'], 5 / 11)
        self.assertAlmostEqual(v['B'], 6 / 11)

    def test_influence(self):
        rows = [(100 + i, i, '2021-01-01') for i in range(1, 6)]
        rows += [(101, 1, '2020-06-01'), (999, 1, '2021-01-02')]
        c = pd.DataFrame(rows, columns=['citing_family', 'cited_family', 'citing_date'])
        ipc = pd.DataFrame({self.k: range(1, 12), 'ipc_class_symbol': ['B25J'] * 11})
        pairs = set(map(tuple, c[['citing_family', 'cited_family']].to_numpy()))
        n, v = compute_influence(self.f, self.owners, c, ipc, self.cutoff, pairs)
        self.assertEqual(n['A'], 5)
        self.assertAlmostEqual(v['A'], 2)
        self.assertAlmostEqual(v['B'], 0)
        self.assertNotIn('C', v.index)

    def test_success(self):
        nat = pd.DataFrame({self.k: [1, 2, 3, 4, 5, 1, 11],
                            'filing': pd.to_datetime(['2020-12-31'] * 6 + ['2025-01-01']),
                            'grant_date': pd.to_datetime(['2023-01-01'] * 3 + [None] * 4),
                            'granted': ['Y'] * 3 + ['N', 'N', 'Y', 'N']})
        n, v = compute_success(self.f, self.owners, nat, self.cutoff)
        self.assertEqual(n['A'], 5)
        self.assertAlmostEqual(v['A'], .6)
        self.assertNotIn('C', v.index)

    def test_globalization(self):
        rows = [(i, office, '2023-01-01') for i in range(1, 6) for office in ['EP', 'US']]
        rows += [(1, 'EP', '2022-01-01'), (1, 'CN', '2023-01-02')]
        nat = pd.DataFrame(rows, columns=[self.k, 'office', 'published'])
        nat['published'] = pd.to_datetime(nat.published)
        nat['filing'] = nat.published
        n, v = compute_globalization(self.f, self.owners, nat, self.cutoff)
        self.assertEqual(n['A'], 5)
        self.assertAlmostEqual(v['A'], 2)
        self.assertTrue(pd.isna(v['B']))
        self.assertNotIn('C', v.index)


if __name__ == '__main__':
    unittest.main()
