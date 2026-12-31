import tempfile,unittest
from pathlib import Path
from cloudpc.vm_host.storage import StorageError,VMStorage
class StorageTests(unittest.TestCase):
 def test_generation_restore_disk_nvram_tpm(self):
  with tempfile.TemporaryDirectory() as root:
   w=Path(root)/"work";d=Path(root)/"durable";s=VMStorage(w,d);s.prepare()
   (w/"windows11.qcow2").write_bytes(b"disk")
   (w/"OVMF_VARS.fd").write_bytes(b"vars")
   (w/"tpm"/"state.bin").write_bytes(b"tpm")
   result=s.checkpoint();self.assertTrue(result["ok"])
   w2=Path(root)/"next";VMStorage(w2,d).prepare()
   self.assertEqual((w2/"windows11.qcow2").read_bytes(),b"disk")
   self.assertEqual((w2/"OVMF_VARS.fd").read_bytes(),b"vars")
   self.assertEqual((w2/"tpm"/"state.bin").read_bytes(),b"tpm")
 def test_refuses_active_or_empty_state(self):
  with tempfile.TemporaryDirectory() as root:
   w=Path(root)/"work";d=Path(root)/"durable";s=VMStorage(w,d);s.prepare()
   with self.assertRaises(StorageError):s.checkpoint(vm_running=True)
   (w/"windows11.qcow2").touch();(w/"OVMF_VARS.fd").touch()
   with self.assertRaises(StorageError):s.checkpoint()
if __name__=="__main__":unittest.main()
