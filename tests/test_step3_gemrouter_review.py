import unittest,os,json,tempfile,io,zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import step3_gemrouter_review as app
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
class PipelineTests(unittest.TestCase):
 def run_fixture(self, directory, wrong=False, fail_after=None, resume=None, bad_id=None):
  # Synthetic inputs only; no real API calls, no private reviewer data.
  batches={app.BENCH:[{"review_id":"R"+str(i),"abstract_en":"Robot balance control."} for i in range(100)]}
  batches.update({n:[{"review_id":n,"abstract_en":"Robot balance control."}] for n in app.BATCHES[1:]})
  ref={r["review_id"]:("CORE" if i<50 else "OUT_OF_SCOPE") for i,r in enumerate(batches[app.BENCH])}
  key=b"k"*32; calls=[]
  class MockClient:
   attempts=0
   def __init__(self,*a): pass
   def request(self,rr,model):
    if fail_after is not None and self.attempts>=fail_after: raise app.Stop("mock quota")
    self.attempts+=1; calls.extend(r["review_id"] for r in rr)
    if any(r["review_id"]==bad_id for r in rr): raise app.BadResponse("quote or reason")
    return {r["review_id"]:{"review_id":r["review_id"],"label":"CORE" if wrong else ref.get(r["review_id"],"CORE"),"confidence":"HIGH","evidence_quote":"balance control","reason":"synthetic"} for r in rr}
  args=SimpleNamespace(source="unused",out=str(directory),model="mock",secondary_model="mock",rpm=20,max_requests=650,max_seconds=6600,resume=resume)
  with patch.dict(os.environ,{"STEP3_REVIEW_PLAN":"mock"}),patch.object(app,"load_plan",return_value=({"reference":ref},key)),patch.object(app,"materialize",return_value=batches),patch.object(app,"Client",MockClient),patch("builtins.print"):
   if wrong or fail_after is not None or bad_id is not None:
    with self.assertRaises(app.Stop): app.run(args)
   else: app.run(args)
  return calls,key
 def test_failed_gate_blocks_production(self):
  with tempfile.TemporaryDirectory() as d:
   calls,key=self.run_fixture(d,wrong=True)
   self.assertEqual(len(calls),100); self.assertTrue(all(i.startswith("R") for i in calls))
   with zipfile.ZipFile(io.BytesIO(app.decrypt((Path(d)/"results.zip.enc").read_bytes(),key))) as z:
    self.assertFalse(json.loads(z.read("REVIEW_PROVENANCE.json"))["benchmark"]["passed"])
    self.assertFalse(any(n.endswith("_labels.csv") for n in z.namelist()))
 def test_resume_skips_validated_records(self):
  with tempfile.TemporaryDirectory() as d:
   calls,key=self.run_fixture(d,fail_after=26)
   self.assertEqual(len(calls),101)
   resume=str(Path(d)/"checkpoint.enc")
   later,_=self.run_fixture(d,resume=resume)
   self.assertFalse(set(calls)&set(later))
   self.assertEqual(len(later),16)
   with zipfile.ZipFile(io.BytesIO(app.decrypt((Path(d)/"results.zip.enc").read_bytes(),key))) as z:
    meta=json.loads(z.read("REVIEW_PROVENANCE.json"))
    self.assertTrue(meta["complete"]); self.assertEqual(len(meta["completed_batches"]),17)
 def test_persistent_bad_record_does_not_block_other_batches(self):
  with tempfile.TemporaryDirectory() as d:
   calls,key=self.run_fixture(d,bad_id="batch_02")
   self.assertIn("batch_18",calls)
   with zipfile.ZipFile(io.BytesIO(app.decrypt((Path(d)/"results.zip.enc").read_bytes(),key))) as z:
    meta=json.loads(z.read("REVIEW_PROVENANCE.json"))
    self.assertFalse(meta["complete"]); self.assertEqual(len(meta["completed_batches"]),16)
    self.assertEqual([x["review_id"] for x in json.loads(z.read("PRIVATE_pending_records.json"))],["batch_02"])
   later,_=self.run_fixture(d,resume=str(Path(d)/"checkpoint.enc"))
   self.assertEqual(later,["batch_02"])
   with zipfile.ZipFile(io.BytesIO(app.decrypt((Path(d)/"results.zip.enc").read_bytes(),key))) as z:
    self.assertTrue(json.loads(z.read("REVIEW_PROVENANCE.json"))["complete"])
class RateLimitTests(unittest.TestCase):
 def test_retry_after(self):
  self.assertEqual(app.retry_delay("120"),120)
  self.assertEqual(app.retry_delay("Thu, 01 Jan 1970 00:02:00 GMT",now=0),120)
  self.assertEqual(app.retry_delay("bad"),0)
 def test_429_cooldown_then_success(self):
  client=app.Client("https://example.invalid","test",4,100,6600)
  with patch.object(client,"one",side_effect=[app.RateLimited(420),{"ok":1}]),patch.object(app.time,"sleep") as sleep,patch("builtins.print"):
   self.assertEqual(client.request([],"mock"),{"ok":1})
   sleep.assert_called_once_with(420)
 def test_long_retry_after_stops_without_retry(self):
  client=app.Client("https://example.invalid","test",4,100,6600)
  with patch.object(client,"one",side_effect=app.RateLimited(86400)) as one,patch.object(app.time,"sleep") as sleep:
   with self.assertRaises(app.Stop): client.request([],"mock")
   self.assertEqual(one.call_count,1); sleep.assert_not_called()
 def test_persistent_rate_limit_is_bounded(self):
  client=app.Client("https://example.invalid","test",4,100,6600)
  with patch.object(client,"one",side_effect=app.RateLimited(0)) as one,patch.object(app.time,"sleep") as sleep,patch("builtins.print"):
   with self.assertRaises(app.Stop): client.request([],"mock")
   self.assertEqual(one.call_count,5)
   self.assertEqual([x.args[0] for x in sleep.call_args_list],[300,600,1200,1800])
if __name__=="__main__": unittest.main()
