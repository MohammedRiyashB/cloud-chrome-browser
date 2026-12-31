"""Runtime configuration for the authorized Linux VM host."""
from __future__ import annotations
import os
from pathlib import Path
from dataclasses import dataclass
@dataclass(frozen=True)
class HostConfig:
 data_dir:Path;persist_dir:Path|None;qmp_socket:Path;tpm_socket:Path;display:str
 width:int;height:int;fps:int;bitrate_kbps:int;memory_mb:int;cpus:int;disk_size_gb:int
 @classmethod
 def from_env(cls):
  data=Path(os.getenv("CLOUDPC_DATA_DIR","/kaggle/working/cloudpc-work")).expanduser()
  persist=os.getenv("CLOUDPC_PERSIST_DIR","").strip()
  width=max(640,min(3840,int(os.getenv("CLOUDPC_WIDTH","1920"))))//2*2
  height=max(480,min(2160,int(os.getenv("CLOUDPC_HEIGHT","1080"))))//2*2
  return cls(data,Path(persist).expanduser() if persist else None,
   Path(os.getenv("CLOUDPC_QMP_SOCKET",str(data/"qmp.sock"))).expanduser(),
   Path(os.getenv("CLOUDPC_TPM_SOCKET",str(data/"tpm"/"swtpm.sock"))).expanduser(),
   os.getenv("DISPLAY",":99"),width,height,max(15,min(60,int(os.getenv("CLOUDPC_FPS","60")))),
   max(1500,min(50000,int(os.getenv("CLOUDPC_BITRATE_KBPS","16000")))),
   max(4096,int(os.getenv("CLOUDPC_MEMORY_MB","8192"))),max(2,int(os.getenv("CLOUDPC_CPUS","4"))),
   max(64,int(os.getenv("CLOUDPC_DISK_SIZE_GB","96"))))
def validate_host_policy():
 # This remote Windows desktop workload is not an allowed Kaggle notebook workload.
 kaggle_markers=("KAGGLE_KERNEL_RUN_TYPE","KAGGLE_URL_BASE","KAGGLE_DATA_PROXY_URL")
 if any(os.getenv(k) for k in kaggle_markers) or Path("/kaggle").exists():
  raise RuntimeError("Kaggle is not a supported host for this Windows Cloud PC: its Acceptable Use Policy restricts compute to ML/data-science activity and prohibits server farming. Use an authorized KVM VM provider instead.")
 provider=os.getenv("CLOUDPC_PROVIDER","").strip().lower()
 if provider=="colab" and os.getenv("CLOUDPC_HOST_POLICY_ACK")!="I_HAVE_PERMISSION":
  raise RuntimeError("Confirm that your Colab plan and workload are permitted before starting.")
