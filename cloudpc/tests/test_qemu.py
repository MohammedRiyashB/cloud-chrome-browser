import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from cloudpc.vm_host.qemu import VMHostError,build_command
class QemuTests(unittest.TestCase):
 def test_install_command_has_secure_boot_and_tpm(self):
  with tempfile.TemporaryDirectory() as root:
   p=Path(root);iso=p/"win.iso";code=p/"OVMF_CODE.secboot.fd";vars=p/"OVMF_VARS.ms.fd"
   for x in (iso,code,vars):x.write_bytes(b"x")
   host={"ready":True,"firmware":{"code":str(code),"vars":str(vars)},"tools":{"qemu-system-x86_64":"/usr/bin/qemu"}}
   with patch("cloudpc.vm_host.qemu.inspect_host",return_value=host):
    args=build_command(str(iso),str(p/"disk.qcow2"),tpm_socket=str(p/"tpm.sock"))
   joined=" ".join(args)
   self.assertIn("q35,smm=on,accel=kvm",joined);self.assertIn("tpm-tis,tpmdev=tpm0",joined)
   self.assertIn("property=secure,value=on",joined);self.assertIn("bus=sata.1",joined)\n   self.assertIn("hda-output,audiodev=cloudpc-audio",joined)
 def test_installed_disk_boots_without_iso(self):
  with tempfile.TemporaryDirectory() as root:
   p=Path(root);code=p/"code";vars=p/"vars";code.touch();vars.touch()
   host={"ready":True,"firmware":{"code":str(code),"vars":str(vars)},"tools":{"qemu-system-x86_64":"/usr/bin/qemu"}}
   with patch("cloudpc.vm_host.qemu.inspect_host",return_value=host):
    args=build_command(None,str(p/"disk"),tpm_socket=str(p/"tpm.sock"))
   self.assertIn("order=c"," ".join(args));self.assertNotIn("ide-cd"," ".join(args))
 def test_tpm_required(self):
  with tempfile.TemporaryDirectory() as root:
   p=Path(root);iso=p/"win.iso";code=p/"code";vars=p/"vars"
   for x in (iso,code,vars):x.touch()
   host={"ready":True,"firmware":{"code":str(code),"vars":str(vars)},"tools":{"qemu-system-x86_64":"/usr/bin/qemu"}}
   with patch("cloudpc.vm_host.qemu.inspect_host",return_value=host):
    with self.assertRaises(VMHostError):build_command(str(iso),str(p/"disk"),tpm_socket=None)
if __name__=="__main__":unittest.main()
