import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import step3_final as s


class ReviewRegressions(unittest.TestCase):
    def test_bad_methods_and_weights(self):
        t = pd.DataFrame({'a':[2.,1.], 'b':[1.,2.]})
        for weights,method in [({'a':1},'typo'),({'a':-1,'b':2},'rrf'),({'a':0},'rrf'),({'a':np.inf},'rrf')]:
            with self.subTest(weights=weights,method=method), self.assertRaises(ValueError):
                s.combine(t,weights,method)

    def test_empty_manifest_and_optimized_hash(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'data.zip'
            with zipfile.ZipFile(p,'w') as z:
                z.writestr('m.json',json.dumps({'tables':{}}))
            with self.assertRaises(ValueError):
                s.load(p,'m.json')
            with zipfile.ZipFile(p,'w') as z:
                z.writestr('m.json',json.dumps({'tables':{'a.csv':{'rows':1,'sha256':'bad'}}}))
                z.writestr('a.csv','x\n1\n')
            run=subprocess.run([sys.executable,'-O','-c',f'import step3_final as s; s.load({str(p)!r}, "m.json")'],cwd=Path(s.__file__).parent,capture_output=True)
            self.assertNotEqual(run.returncode,0)
            self.assertIn(b'Checksum mismatch',run.stderr)

    def test_invalid_chronology(self):
        f=pd.DataFrame({'year':[2018],'pub':[2017],'globalization':[1.],'quadrilateral':[0.]},index=pd.Index([1],name=s.K))
        a=pd.DataFrame({s.K:[1],'filing':[2018],'granted':['Y'],'appln_auth':['CN']})
        c=pd.DataFrame(columns=['cited_family','citing_family','citing_year','lag'])
        cl={'ipc':pd.DataFrame({s.K:[1],'class':['B25J']})}
        self.assertTrue(s.family_panel(f,a,c,cl,2025,2010,2020,5).empty)

    def test_duplicate_links_do_not_change_metrics(self):
        q=pd.DataFrame({'influence':[0.,2.],'globalization':[1.,3.],'quadrilateral':[0.,0.],'family_success':[1.,0.],'ep_success':[1.,0.],'influence_year_only':[0.,2.],'citations':[0.,2.],'grant_yes':[1.,0.],'grant_n':[1.,1.],'expected':[.5,.5]},index=pd.Index([1,2],name=s.K))
        o=pd.DataFrame({s.K:[1,2],'firm':['A','A']})
        x,_=s.aggregate(q,o)
        y,_=s.aggregate(q,pd.concat([o,o.iloc[:1]]))
        pd.testing.assert_frame_equal(x,y)


if __name__ == '__main__':
    unittest.main()
