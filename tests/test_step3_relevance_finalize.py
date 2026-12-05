import unittest, pandas as pd
from step3_relevance_finalize import validate,vote,score
class Tests(unittest.TestCase):
 def test_vote(self):
  self.assertEqual(vote('CORE','ADJACENT','CORE'),'CORE')
  self.assertEqual(vote('CORE','ADJACENT','OUT_OF_SCOPE'),'UNCERTAIN')
  self.assertIsNone(vote('CORE','ADJACENT',None))
 def test_validation(self):
  a=pd.DataFrame({'abstract_en':['test abstract']},index=['R1']); d=pd.DataFrame([['R1','CORE','HIGH','test','reason']],columns=['review_id','label','confidence','evidence_quote','reason'])
  validate(d,a,['R1'])
  with self.assertRaises(ValueError): validate(d.assign(evidence_quote='missing'),a,['R1'])
  with self.assertRaises(ValueError): validate(pd.concat([d,d]),a,['R1'])
  with self.assertRaises(ValueError): validate(d,a,['R2'])
 def test_refit(self):
  # Synthetic fixture only; no synthetic classifications used in actual analysis.
  q=pd.DataFrame({'year':[2020]*10,'citations':[2]*5+[8]*5,'globalization':[1]*10,'family_success':[1]*10,'grant_yes':[1]*10,'grant_known':[1]*10,'grant_eligible':[1]*10},index=pd.Index(range(10),name='docdb_family_id'))
  cls=pd.DataFrame({'docdb_family_id':range(10),'class':['B25J']*10}); owners=pd.DataFrame({'docdb_family_id':range(10),'firm':['A']*5+['B']*5})
  t=score(q,cls,owners); self.assertAlmostEqual(t.loc['A','influence'],.4); self.assertAlmostEqual(t.loc['B','influence'],1.6)
  s=score(q.iloc[:5],cls,owners); self.assertAlmostEqual(s.loc['A','influence'],1); self.assertAlmostEqual(s.loc['A','volume'],1); self.assertAlmostEqual(s.loc['A','present_score'],100)
  z=score(q.iloc[:4],cls,owners); self.assertTrue(pd.isna(z.loc['A','present_score']))
if __name__=='__main__': unittest.main()
