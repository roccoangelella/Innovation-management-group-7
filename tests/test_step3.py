import sys
import unittest
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from step3_extract import queries
from step3_score import combine


class Step3Tests(unittest.TestCase):
    def test_query_scope(self):
        q = queries([12, 34])
        self.assertIn("cited_docdb_family_id IN (12,34)", q["forward_citations"][1])
        self.assertNotIn("AND docdb_family_id IN", q["forward_citations"][1])
        self.assertIn("citation_categories", q)
        self.assertNotIn("legal_events", q)
        self.assertNotIn("detailed_citations", queries([12], False))

    def test_aggregation(self):
        t = pd.DataFrame({"a":[2.,1.], "b":[2.,1.]})
        w = {"a":1,"b":1}
        self.assertAlmostEqual(combine(t,w,"rrf").iloc[0],100)
        self.assertAlmostEqual(combine(t,w,"rrf").iloc[1],75)
        self.assertAlmostEqual(combine(t,w,"mean").mean(),100)

    def test_missing(self):
        with self.assertRaises(ValueError):
            combine(pd.DataFrame({"a":[None]}), {"a":1}, "rrf")

if __name__ == "__main__":
    unittest.main()
