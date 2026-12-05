import json,os,unittest
from unittest.mock import patch
from step3_review_transport import seal,unseal,private,pub,b64,un64
class TransportTest(unittest.TestCase):
 def test_roundtrip(self):
  with patch.dict(os.environ,{"GEMR_API_KEY":"synthetic-secret-0123456789"}):
   s=bytes(range(32)); offer={"version":1,"salt":b64(s),"public":b64(pub(private(s)))}
   e=seal(b"private test",offer)
   self.assertEqual(unseal(e),b"private test")
   c=un64(e["ciphertext"]); e["ciphertext"]=b64(c[:-1]+bytes([c[-1]^1]))
   with self.assertRaises(Exception): unseal(e)
 def test_rotated_secret(self):
  s=bytes(range(32))
  with patch.dict(os.environ,{"GEMR_API_KEY":"synthetic-secret-0123456789"}):
   e=seal(b"private test",{"version":1,"salt":b64(s),"public":b64(pub(private(s)))})
  with patch.dict(os.environ,{"GEMR_API_KEY":"synthetic-rotated-9876543210"}):
   with self.assertRaises(ValueError): unseal(e)
if __name__=="__main__": unittest.main()
