import sys
import unittest
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tiny_scenario_reference import tail, enumerate_schedules, analyze

class TinyTests(unittest.TestCase):
 def test_weighted_tail_with_ties(self):
  self.assertAlmostEqual(tail([1,2,2],[.2,.3,.5],.4),1.5)
  self.assertAlmostEqual(tail([1,2,2],[.2,.3,.5],.4,True),2)
  self.assertAlmostEqual(tail([1,2],[.25,.75],1),1.75)
  self.assertAlmostEqual(tail([0,.5,1],[.1,.2,.7],.25),.3)
  self.assertAlmostEqual(tail([0,.5,1],[.7,.2,.1],.25,True),.7)
 def test_feasibility(self):
  sched=enumerate_schedules(3,3,1,[0],1,1);self.assertEqual(len(sched),5)
  for path in sched:
   self.assertEqual(path[0],frozenset({0}));self.assertLessEqual(sum(len(b-a) for a,b in zip(path,path[1:])),1)
 def test_risk_neutral_equivalence(self):
  x=analyze(np.array([[[1,3,2],[2,1,4]],[[2,1,3],[4,2,1]]]),[.4,.6],1,[0],1,1,.3,0)
  self.assertTrue(np.allclose(x['expected_coverage']+x['expected_regret'],x['oracle']@np.array([.4,.6])))
  self.assertEqual(np.argmax(x['expected_coverage']),np.argmin(x['expected_regret']))
 def test_invalid_values(self):
  for a,p in [(np.zeros((2,2,2)),[.5,.5]),(np.ones((2,2,2)),[.2,.2])]:
   with self.assertRaises(ValueError):analyze(a,p,1,[0],1,1,.1,.5)
 def test_tail_counterexample(self):
  scenarios=np.array([[[4,0],[0,6]],[[0,6],[4,0]]],dtype=float)
  result=analyze(scenarios,[.5,.5],1,[0],1,1,.5,1)
  coverage_choice=int(np.argmax(result['coverage_objective']))
  regret_choice=int(np.argmin(result['regret_objective']))
  self.assertNotEqual(coverage_choice,regret_choice)
  np.testing.assert_allclose(result['coverage'][coverage_choice],[.4,.4])
  np.testing.assert_allclose(result['coverage'][regret_choice],[1.,0.])
  np.testing.assert_allclose(result['oracle'],[1.,.4])
 def test_mean_scenario_coverage_can_differ_from_raw_count_objective(self):
  scenarios=np.array([[[0,0],[45,55]],[[0,0],[6,4]]],dtype=float)
  probability=np.array([.5,.5])
  schedules=enumerate_schedules(2,2,1,[0],1,1)
  reference=analyze(scenarios,probability,1,[0],1,1,.5,0)
  raw_counts=[]
  for path in schedules:
   selected=np.zeros((2,2),dtype=bool)
   for t,zone_set in enumerate(path):selected[t,list(zone_set)]=True
   raw_counts.append(float(((scenarios*selected).sum((1,2))@probability)))
  raw_counts=np.asarray(raw_counts)
  raw_choice=int(np.argmax(raw_counts))
  mean_coverage_choice=int(np.argmax(reference['expected_coverage']))
  self.assertNotEqual(raw_choice,mean_coverage_choice)
  self.assertEqual(schedules[raw_choice][1],frozenset({1}))
  self.assertEqual(schedules[mean_coverage_choice][1],frozenset({0}))
if __name__=='__main__':unittest.main()
