import unittest
from unittest.mock import patch
from cloudpc.vm_host.diagnostics import inspect_host
class DiagnosticsTests(unittest.TestCase):
 @patch("cloudpc.vm_host.diagnostics.shutil.which",return_value=None)
 @patch("cloudpc.vm_host.diagnostics.Path.exists",return_value=False)
 @patch("cloudpc.vm_host.diagnostics.Path.is_file",return_value=False)
 @patch("cloudpc.vm_host.diagnostics.os.access",return_value=False)
 def test_missing_host_fails_closed(self,*_):
  result=inspect_host();self.assertFalse(result["ready"]);self.assertFalse(result["kvm_read_write"])
  self.assertTrue(result["blockers"])
if __name__=="__main__":unittest.main()
