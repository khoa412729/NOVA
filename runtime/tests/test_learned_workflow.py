import unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import universal_runtime as rt
class LearnedWorkflow(unittest.TestCase):
 def test_transient_observation(self):
  class A:
   n=0
   def observe(self,include_text):
    self.n+=1
    if self.n==1:raise rt.CommandError({"error":"Requested window unavailable"})
    return {"window":1,"geometry":{"display_id":0,"window_bounds_verified":True,"window_bounds":[0,0,10,10],"display_size":[10,10]},"nodes":[{"id":"x"}]}
  a=A()
  self.assertEqual(rt.settled_window(a,True)["window"],1)
  self.assertGreaterEqual(a.n,3)
 def test_unrelated_error_not_replayed(self):
  class A:
   def observe(self,_):raise rt.CommandError({"error":"Node changed"})
  with self.assertRaisesRegex(rt.CommandError,"Node changed"):rt.settled_window(A())
if __name__=="__main__":unittest.main()
