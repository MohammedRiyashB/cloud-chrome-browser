"""Authenticated WebRTC host agent. Render carries signaling only, never desktop media."""
from __future__ import annotations
import asyncio,json,logging,os,time,urllib.request
from typing import Any
import psutil,websockets
from aiortc import RTCPeerConnection,RTCSessionDescription,RTCConfiguration,RTCIceServer,RTCRtpSender
from cloudpc.protocol.events import parse_event
from cloudpc.vm_host.input import InputController
from cloudpc.streaming.capture import DesktopVideoTrack,PulseAudioTrack,probe_nvenc
log=logging.getLogger("cloudpc.host")
class HostAgent:
 def __init__(self,control_plane,session_id,host_token,config):
  self.control_plane=control_plane.rstrip("/");self.session_id=session_id;self.token=host_token;self.cfg=config
  self.ws=None;self.peers={};self.input=InputController(str(config.qmp_socket),config.display)
  self.video_tracks={};self.audio_tracks={};self.nvenc=probe_nvenc();self.started=time.monotonic()
 def _ice_servers(self):
  url=self.control_plane+"/api/ice"
  try:
   with urllib.request.urlopen(url,timeout=8) as response:data=json.loads(response.read())
   return [RTCIceServer(urls=x["urls"],username=x.get("username"),credential=x.get("credential")) for x in data.get("iceServers",[])]
  except Exception as exc:
   log.warning("ICE config unavailable; direct STUN/TURN may fail: %s",exc);return []
 def _ws_url(self):
  scheme="wss" if self.control_plane.startswith("https:") else "ws"
  base=self.control_plane.split("://",1)[1]
  return f"{scheme}://{base}/ws/{self.session_id}/host"
 async def send(self,payload):
  if self.ws:await self.ws.send(json.dumps(payload,separators=(",",":")))
 async def run(self):
  delay=1
  while True:
   try:
    async with websockets.connect(self._ws_url(),ping_interval=20,ping_timeout=20,max_size=65536) as ws:
     self.ws=ws;await ws.send(json.dumps({"type":"auth","token":self.token}))
     delay=1
     async for raw in ws:
      msg=json.loads(raw);kind=msg.get("type")
      if kind=="client_joined":log.info("client joined: %s",msg.get("peer_id"))
      elif kind=="client_left":await self.close_peer(msg.get("peer_id"))
      elif kind=="peer_message":await self.handle_signal(msg.get("peer_id"),msg.get("role"),msg.get("message",{}))
   except asyncio.CancelledError:raise
   except Exception as exc:
    log.warning("signaling reconnect: %s",exc);await self.close_all();await asyncio.sleep(delay);delay=min(30,delay*2)
   finally:self.ws=None
 async def handle_signal(self,peer_id,role,message):
  if not isinstance(peer_id,str) or role not in {"tv","phone"}:return
  if message.get("type")=="bye":await self.close_peer(peer_id);return
  if message.get("type")!="offer" or peer_id in self.peers:return
  ice=await asyncio.to_thread(self._ice_servers)\n  pc=RTCPeerConnection(RTCConfiguration(iceServers=ice));self.peers[peer_id]=pc
  @pc.on("datachannel")
  def on_datachannel(channel):
   @channel.on("message")
   def on_message(raw):
    try:
     event=parse_event(raw)
     asyncio.create_task(asyncio.to_thread(self.input.handle,event))
    except (ValueError,TypeError) as exc:log.debug("discarded input event: %s",exc)
  @pc.on("connectionstatechange")
  async def on_state():
   if pc.connectionState in {"failed","closed"}:await self.close_peer(peer_id)
  await pc.setRemoteDescription(RTCSessionDescription(sdp=message.get("sdp",""),type="offer"))
  if role=="tv":
   video=DesktopVideoTrack(self.cfg.width,self.cfg.height,self.cfg.fps);audio=PulseAudioTrack(os.getenv("CLOUDPC_AUDIO_MONITOR","cloudpc.monitor"))
   self.video_tracks[peer_id]=video;self.audio_tracks[peer_id]=audio
   pc.addTrack(video);pc.addTrack(audio)
   for transceiver in pc.getTransceivers():
    if transceiver.kind=="video":
     caps=RTCRtpSender.getCapabilities("video").codecs
     h264=[c for c in caps if c.mimeType.lower()=="video/h264"]
     if h264:
      try:transceiver.setCodecPreferences(h264)
      except Exception:pass
  answer=await pc.createAnswer();await pc.setLocalDescription(answer)
  deadline=time.monotonic()+8
  while pc.iceGatheringState!="complete" and time.monotonic()<deadline:await asyncio.sleep(.05)
  await self.send({"type":"deliver","peer_id":peer_id,"message":{"type":"answer","sdp":pc.localDescription.sdp}})
 async def close_peer(self,peer_id):
  pc=self.peers.pop(peer_id,None)
  for group in (self.video_tracks,self.audio_tracks):
   track=group.pop(peer_id,None)
   if track:track.stop()
  if pc:
   try:await pc.close()
   except Exception:pass
 async def close_all(self):
  for peer_id in list(self.peers):await self.close_peer(peer_id)
 async def telemetry(self):
  while True:
   vm=psutil.virtual_memory();cpu=psutil.cpu_percent(interval=None)
   gpu={"available":False}
   try:
    import pynvml
    pynvml.nvmlInit();dev=pynvml.nvmlDeviceGetHandleByIndex(0)
    util=pynvml.nvmlDeviceGetUtilizationRates(dev);mem=pynvml.nvmlDeviceGetMemoryInfo(dev)
    gpu={"available":True,"utilization_pct":util.gpu,"memory_used_mb":round(mem.used/1048576),"memory_total_mb":round(mem.total/1048576)}
   except Exception:pass
   fps={k:v.frames/max(.001,time.monotonic()-v.started) for k,v in self.video_tracks.items()}
   metrics={"cpu_pct":cpu,"ram_used_mb":round(vm.used/1048576),"ram_total_mb":round(vm.total/1048576),
    "gpu":gpu,"encoder_probe":self.nvenc,"capture_fps":round(sum(fps.values()),1),"capture_ms":round(max((v.last_capture_ms for v in self.video_tracks.values()),default=0),2),
    "active_peers":len(self.peers),"uptime_s":round(time.monotonic()-self.started)}
   try:await self.send({"type":"telemetry","metrics":metrics})
   except Exception:pass
   await asyncio.sleep(2)
 async def serve(self):
  tasks=[asyncio.create_task(self.run()),asyncio.create_task(self.telemetry())]
  try:await asyncio.gather(*tasks)
  finally:
   for t in tasks:t.cancel()
   await self.close_all()
async def main_async(control_plane,session_id,token,config):
 await HostAgent(control_plane,session_id,token,config).serve()
