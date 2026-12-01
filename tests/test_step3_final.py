import tempfile, unittest, zipfile, json
from pathlib import Path
import pandas as pd
import numpy as np
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import step3_final as s

class PresentTests(unittest.TestCase):
 def test_aggregation(self):
  t=pd.DataFrame({'a':[2.,1.],'b':[2.,1.]})
  self.assertAlmostEqual(s.combine(t,{'a':1,'b':1}).iloc[0],100)
  self.assertAlmostEqual(s.combine(t,{'a':1,'b':1}).iloc[1],75)
  self.assertAlmostEqual(s.combine(t,{'a':1,'b':1},'mean').mean(),100)
 def test_alias_normalization(self):
  self.assertEqual(s.norm('Boston Dynamics, Inc.'),'BOSTON DYNAMICS INC')
  self.assertEqual(s.ALIASES[s.norm('Boston Dynamics, Inc.')],'BOSTON DYNAMICS')
 def test_maturity_zero_and_scope(self):
  f=pd.DataFrame({'year':[2018,2018,2020],'pub':[2019,2019,2022],'globalization':[1.,2.,1.],'quadrilateral':[0.,0.,0.]},index=pd.Index([1,2,3],name=s.K))
  a=pd.DataFrame({s.K:[1,2,3],'filing':[2018,2018,2020],'granted':['Y','N','Y'],'appln_auth':['CN','CN','US']})
  c=pd.DataFrame({'cited_family':[1,1,1],'citing_family':[10,11,12],'citing_year':[2020,2024,2025],'lag':[1,5,6]})
  classes={'ipc':pd.DataFrame({s.K:[1,2,3],'class':['B25J']*3})}
  q=s.family_panel(f,a,c,classes,2025,2010,2020,5)
  self.assertEqual(list(q.index),[1,2]);self.assertEqual(q.loc[1,'citations'],2);self.assertEqual(q.loc[2,'citations'],0);self.assertEqual(q.loc[1,'influence'],2);self.assertEqual(q.loc[2,'influence'],0)
  o=pd.DataFrame({s.K:[1,2],'firm':['A','B']});t,_=s.aggregate(q,o);self.assertEqual(t.loc['A','success'],1);self.assertEqual(t.loc['B','success'],0);self.assertEqual(t.loc['A','volume'],.5)
 def test_checksum_rejection(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'data.zip'
   with zipfile.ZipFile(p,'w') as z:
    z.writestr('manifest.json',json.dumps({'tables':{'a.csv':{'rows':1,'sha256':'bad'}}}));z.writestr('a.csv','x\n1\n')
   with self.assertRaises(AssertionError):s.load(p,'manifest.json')
if __name__=='__main__':unittest.main()
