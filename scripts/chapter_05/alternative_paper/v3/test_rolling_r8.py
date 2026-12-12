import sys
import unittest
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rolling_r8_diagnostic import intervals

class RollingR8Tests(unittest.TestCase):
 def setUp(self):
  self.days=pd.date_range('2026-05-01',periods=35,freq='D');self.history=pd.DataFrame({'z':np.arange(35,dtype=float)},index=self.days);self.pred=pd.Series({'z':50.});self.origin=pd.Timestamp('2026-05-29')
 def test_future_labels_cannot_change_interval(self):
  first,used=intervals(self.origin,self.history,self.pred,14);changed=self.history.copy();changed.loc[changed.index+pd.Timedelta(days=8)>self.origin,'z']=1e12;second,used2=intervals(self.origin,changed,self.pred,14);pd.testing.assert_frame_equal(first,second);self.assertTrue(used.equals(used2))
 def test_r8_boundary_and_oldest_excluded(self):
  _,used=intervals(self.origin,self.history,self.pred,14);self.assertEqual(used[-1],self.origin-pd.Timedelta(days=8));self.assertEqual(len(used),14)
 def test_cold_start_and_missing(self):
  self.assertIsNone(intervals(pd.Timestamp('2026-05-10'),self.history,self.pred,14));h=self.history.copy();h.loc[self.origin-pd.Timedelta(days=8),'z']=np.nan
  with self.assertRaises(ValueError):intervals(self.origin,h,self.pred,14)
if __name__=='__main__':unittest.main()
