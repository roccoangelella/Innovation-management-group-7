import unittest,os
from step3_gemrouter_review import validate,metrics,encrypt,decrypt,merge_decision,BadResponse
class ReviewTests(unittest.TestCase):
 def setUp(self):
  self.r=[{"review_id":"R1","abstract_en":"Robot balance control."}]
  self.d={"review_id":"R1","label":"CORE","confidence":"HIGH","evidence_quote":"balance control","reason":"Human-type motion"}
 def test_quote_and_ids(self):
  self.assertEqual(validate([self.d],self.r)["R1"],self.d)
  for change in [{"evidence_quote":"absent"},{"review_id":"R2"},{"label":"yes"},{"reason":""}]:
   with self.assertRaises(BadResponse): validate([{**self.d,**change}],self.r)
 def test_benchmark(self):
  ref={str(i):("CORE" if i<50 else "OUT_OF_SCOPE") for i in range(100)}
  self.assertTrue(metrics(ref,{i:{"label":v} for i,v in ref.items()})["passed"])
  self.assertFalse(metrics(ref,{i:{"label":"CORE"} for i in ref})["passed"])
 def test_encryption(self):
  k=os.urandom(32); x=encrypt(b"private",k); self.assertEqual(decrypt(x,k),b"private")
  with self.assertRaises(Exception): decrypt(x[:-1]+bytes([x[-1]^1]),k)
 def test_disagreement(self):
  self.assertEqual(merge_decision(self.d,{**self.d,"label":"ADJACENT"})["label"],"UNCERTAIN")
  self.assertEqual(merge_decision(self.d,self.d)["label"],"CORE")
if __name__=="__main__": unittest.main()
