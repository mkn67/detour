import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import numpy as np,pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from joint_scenario_diagnostic import generate,energy
from scenario_milp import ScenarioSolveError,solve
class TestJoint(unittest.TestCase):
 def test_future_unchanged(self):
  dates=pd.date_range('2026-05-01',periods=45);h=pd.DataFrame(np.arange(90).reshape(45,2),index=dates,columns=['a','b']);o=pd.Timestamp('2026-06-14');pred=pd.Series([30.,50.],index=['a','b'])
  a,b,used,_=generate(o,h,pred,10,42);changed=h.copy();changed.loc[changed.index+pd.Timedelta(days=8)>o]=999999;c,d,used2,_=generate(o,changed,pred,10,42)
  np.testing.assert_array_equal(a,c);np.testing.assert_array_equal(b,d);self.assertTrue(used.equals(used2))
  first=solve(a[:,None,:],[.1]*10,1,[True,False],0,0,.2,.5,'coverage')['schedule']
  second=solve(c[:,None,:],[.1]*10,1,[True,False],0,0,.2,.5,'coverage')['schedule']
  np.testing.assert_array_equal(first,second)
 def test_cold_and_energy(self):
  h=pd.DataFrame([[1,2]],index=pd.to_datetime(['2026-05-01']),columns=['a','b'])
  with self.assertRaises(ValueError):generate('2026-05-09',h,pd.Series([1,2],index=['a','b']),10,1)
  self.assertEqual(energy(np.ones((3,2)),np.ones(2)),0)
 def test_missing_scenario_history_or_forecast_fails(self):
  dates=pd.date_range('2026-05-01',periods=35);h=pd.DataFrame(np.ones((35,2)),index=dates,columns=['a','b']);o=pd.Timestamp('2026-06-14')
  missing_history=h.copy();missing_history.iloc[-1,0]=np.nan
  with self.assertRaisesRegex(ValueError,'missing or misaligned'):generate(o,missing_history,pd.Series([1.,2.],index=['a','b']),10,1)
  missing_forecast=pd.Series([1.,np.nan],index=['a','b'])
  with self.assertRaisesRegex(ValueError,'missing or misaligned'):generate(o,h,missing_forecast,10,1)
 def test_main_solver_timeout_fails_closed(self):
  with patch('scenario_milp.milp',return_value=SimpleNamespace(status=1,x=None,message='timeout')):
   with self.assertRaisesRegex(ScenarioSolveError,'not proven optimal'):solve(np.ones((2,2,2)),[.5,.5],1,[True,False],1,1,.5,.5,'coverage')
 def test_oracle_timeout_fails_closed(self):
  with patch('scenario_milp.optimize',return_value=(SimpleNamespace(status=1,secondary=None,mip_gap=.2),None)):
   with self.assertRaisesRegex(ScenarioSolveError,'oracle not proven optimal') as caught:
    solve(np.ones((2,2,2)),[.5,.5],1,[True,False],1,1,.5,.5,'regret')
  self.assertEqual(caught.exception.diagnostics['failure']['stage'],'oracle')
  self.assertEqual(caught.exception.diagnostics['oracle_scenario_calls'],1)
 def test_oracle_secondary_gap_fails_closed(self):
  secondary=SimpleNamespace(status=0,x=np.zeros(1),mip_gap=.1,message='gap remains')
  primary=SimpleNamespace(status=0,x=np.zeros(1),mip_gap=0.,secondary=secondary,message='optimal')
  schedule=np.array([[True,False],[True,False]])
  with patch('scenario_milp.optimize',return_value=(primary,schedule)):
   with self.assertRaisesRegex(ScenarioSolveError,'not proven optimal') as caught:
    solve(np.ones((2,2,2)),[.5,.5],1,[True,False],1,1,.5,.5,'regret')
  failure=caught.exception.diagnostics['failure']
  self.assertEqual(failure['stage'],'oracle')
  self.assertEqual(failure['secondary']['mip_gap'],.1)
if __name__=='__main__':unittest.main()
