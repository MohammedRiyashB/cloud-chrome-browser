"""Authenticated WebRTC host agent. Render carries signaling only, never desktop media."""
from __future__ import annotations
import asyncio,json,logging,os,time,urllib.request
from collections import defaultdict,deque
import psutil,websockets
from aiortc import RTCPeerConnection,RTCSessionDescription,RTCConfiguration,RTCIceServer,RTCRtpSender
from cloudpc.protocol.events import parse_event
from cloudpc.vm_host.input import InputController
from cloudpc.streaming.capture import DesktopVideoTrack,PulseAudioTrack,probe_nvenc
log=logging.getLogger("cloudpc.host")
class HostAgent:
 def __init__(self,control_plane,session_id,host_token,config):
  self.control_plane=control_plane.rstrip("/");self.session_id=session_id;self.token=host_token;self.cfg=config
  self.ws=None;self.peers={};self.peer_roles={};self.closing_peers=set()
  self.held_keys=defaultdict(set);self.held_buttons=defaultdict(set);self.input_lock=asyncio.Lock()
  self.input=InputController(str(config.qmp_socket),config.display)
  self.video_tracks={};self.audio_tracks={};self.nvenc=probe_nvenc();self.started=time.monotonic()
  self.input_queue=asyncio.Queue(maxsize=512);self.latest_pointer={};self.event_rates=defaultdict(deque)
 def _ice_servers(self):
  try:
   with urllib.request.urlopen(self.control_plane+"/api/ice",timeout=8) as response:data=json.loads(response.read())
   return [RTCIceServer(urls=x["urls"],username=x.get("username"),credential=x.get("credential")) for x in data.get("iceServers",[])]
  except Exception as exc:
   log.warning("ICE config unavailable; direct connection may fail: %s",exc);return []
 def _ws_url(self):
  scheme="wss" if self.control_plane.startswith("https:") else "ws"
  return f"{scheme}://{self.control_plane.split('://',1)[1]}/ws/{self.session_id}/host"
 async def send(self,payload):
  if self.ws:await self.ws.send(json.dumps(payload,separators=(",",":")))
 @staticmethod
 def _event_allowed(role,event_type):
  if role=="phone":return event_type in {"key","text"}
  if role=="tv":return event_type in {"pointer","button","wheel"}
  return False
 def _accept_input(self,peer_id,event):
  role=self.peer_roles.get(peer_id)
  if peer_id in self.closing_peers or not self._event_allowed(role,event.get("type")):return False
  now=time.monotonic();q=self.event_rates[peer_id]
  while q and now-q[0]>1:q.popleft()
  limit=240 if event.get("type")=="pointer" else 120
  if len(q)>=limit:return False
  q.append(now)
  if event.get("type")=="pointer":
   # Unreliable TV mouse channel: keep only the newest position.
   self.latest_pointer[peer_id]=event
  else:
   try:self.input_queue.put_nowait((peer_id,event))
   except asyncio.QueueFull:
    log.warning("input queue full; dropping event for %s",peer_id)
    return False
  return True
 def _record_input_state(self,peer_id,event):
  kind=event.get("type")
  if kind=="key":
   if event.get("action")=="down":self.held_keys[peer_id].add(event["code"])
   else:self.held_keys[peer_id].discard(event["code"])
  elif kind=="button":
   if event.get("action")=="down":self.held_buttons[peer_id].add(event["button"])
   else:self.held_buttons[peer_id].discard(event["button"])
 async def _input_worker(self):
  while True:
   item=None
   try:item=await asyncio.wait_for(self.input_queue.get(),timeout=.004)
   except asyncio.TimeoutError:pass
   if item:
    peer_id,event=item
    async with self.input_lock:
     if peer_id in self.peers and peer_id not in self.closing_peers:
      try:
       await asyncio.to_thread(self.input.handle,event)
       self._record_input_state(peer_id,event)
      except Exception as exc:log.debug("input injection failed: %s",exc)
   if self.latest_pointer:
    peer_id=next(iter(self.latest_pointer));event=self.latest_pointer.pop(peer_id)
    async with self.input_lock:
     if peer_id in self.peers and peer_id not in self.closing_peers and self.peer_roles.get(peer_id)=="tv":
      try:await asyncio.to_thread(self.input.handle,event)
      except Exception as exc:log.debug("pointer injection failed: %s",exc)
 async def run(self):
  delay=1
  while True:
   try:
    async with websockets.connect(self._ws_url(),ping_interval=20,ping_timeout=20,max_size=65536) as ws:
     self.ws=ws;await ws.send(json.dumps({"type":"auth","token":self.token}));delay=1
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
  if not isinstance(peer_id,str) or len(peer_id)>64 or role not in {"tv","phone"} or not isinstance(message,dict):return
  registered_role=self.peer_roles.get(peer_id)
  if registered_role is not None and registered_role!=role:
   log.warning("signal role mismatch for peer %s",peer_id);return
  if message.get("type")=="bye":await self.close_peer(peer_id);return
  if message.get("type")!="offer" or peer_id in self.peers:return
  if not isinstance(message.get("sdp"),str) or len(message["sdp"])>60000:return
  ice=await asyncio.to_thread(self._ice_servers)
  pc=RTCPeerConnection(RTCConfiguration(iceServers=ice));self.peers[peer_id]=pc;self.peer_roles[peer_id]=role
  @pc.on("datachannel")
  def on_datachannel(channel):
   @channel.on("message")
   def on_message(raw):
    try:self._accept_input(peer_id,parse_event(raw))
    except (ValueError,TypeError) as exc:log.debug("discarded input event: %s",exc)
   @channel.on("close")
   def on_channel_close():
    # A closed input channel means that peer can no longer own held inputs.
    asyncio.create_task(self.close_peer(peer_id))
  @pc.on("connectionstatechange")
  async def on_state():
   if pc.connectionState in {"failed","closed"}:await self.close_peer(peer_id)
  await pc.setRemoteDescription(RTCSessionDescription(sdp=message["sdp"],type="offer"))
  if role=="tv":
   video=DesktopVideoTrack(self.cfg.width,self.cfg.height,self.cfg.fps)
   audio=PulseAudioTrack(os.getenv("CLOUDPC_AUDIO_MONITOR","cloudpc.monitor"))
   self.video_tracks[peer_id]=video;self.audio_tracks[peer_id]=audio
   pc.addTrack(video);pc.addTrack(audio)
   for transceiver in pc.getTransceivers():
    if transceiver.kind=="video":
     h264=[codec for codec in RTCRtpSender.getCapabilities("video").codecs if codec.mimeType.lower()=="video/h264"]
     if h264:
      try:transceiver.setCodecPreferences(h264)
      except Exception:pass
  answer=await pc.createAnswer();await pc.setLocalDescription(answer)
  deadline=time.monotonic()+10
  while pc.iceGatheringState!="complete" and time.monotonic()<deadline:await asyncio.sleep(.05)
  await self.send({"type":"deliver","peer_id":peer_id,"message":{"type":"answer","sdp":pc.localDescription.sdp}})
 async def close_peer(self,peer_id):
  if peer_id in self.closing_peers:return
  self.closing_peers.add(peer_id)
  self.latest_pointer.pop(peer_id,None)
  try:
   # Serialize with the worker: any in-flight key/button down completes before
   # the matching release, while queued future events are rejected by the
   # closing-peers guard.
   async with self.input_lock:
    keys=self.held_keys.pop(peer_id,set())
    buttons=self.held_buttons.pop(peer_id,set())
    if keys or buttons:
     try:await asyncio.to_thread(self.input.release,keys,buttons)
     except Exception as exc:log.error("failed to release held input for %s: %s",peer_id,exc)
   pc=self.peers.pop(peer_id,None);self.peer_roles.pop(peer_id,None);self.event_rates.pop(peer_id,None)
   for group in (self.video_tracks,self.audio_tracks):
    track=group.pop(peer_id,None)
    if track:track.stop()
   if pc:
    try:await pc.close()
    except Exception:pass
  finally:
   self.held_keys.pop(peer_id,None);self.held_buttons.pop(peer_id,None)
   self.latest_pointer.pop(peer_id,None);self.closing_peers.discard(peer_id)
 async def close_all(self):
  for peer_id in list(self.peers):await self.close_peer(peer_id)
 async def telemetry(self):
  while True:
   vm=psutil.virtual_memory();gpu_devices=[]
   try:
    import pynvml
    pynvml.nvmlInit()
    for i in range(pynvml.nvmlDeviceGetCount()):
     dev=pynvml.nvmlDeviceGetHandleByIndex(i);util=pynvml.nvmlDeviceGetUtilizationRates(dev);mem=pynvml.nvmlDeviceGetMemoryInfo(dev)
     gpu_devices.append({"index":i,"name":pynvml.nvmlDeviceGetName(dev).decode(errors="replace"),
      "utilization_pct":util.gpu,"memory_used_mb":round(mem.used/1048576),"memory_total_mb":round(mem.total/1048576)})
   except Exception:pass
   duration=max(.001,time.monotonic()-self.started)
   metrics={"cpu_pct":psutil.cpu_percent(interval=None),"ram_used_mb":round(vm.used/1048576),"ram_total_mb":round(vm.total/1048576),
    "gpus":gpu_devices,"encoder_capability_probe":self.nvenc,
    "capture_fps":round(sum(v.frames/duration for v in self.video_tracks.values()),1),
    "capture_ms":round(max((v.last_capture_ms for v in self.video_tracks.values()),default=0),2),
    "audio_loopback_active":any(t.available for t in self.audio_tracks.values()),
    "active_peers":len(self.peers),"uptime_s":round(duration)}
   try:await self.send({"type":"telemetry","metrics":metrics})
   except Exception:pass
   await asyncio.sleep(2)
 async def serve(self):
  tasks=[asyncio.create_task(self.run()),asyncio.create_task(self.telemetry()),asyncio.create_task(self._input_worker())]
  try:await asyncio.gather(*tasks)
  finally:
   for task in tasks:task.cancel()
   await self.close_all()
async def main_async(control_plane,session_id,token,config):
 await HostAgent(control_plane,session_id,token,config).serve()
