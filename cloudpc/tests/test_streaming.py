import asyncio,unittest
from unittest.mock import patch
from cloudpc.streaming.capture import DesktopVideoTrack,PulseAudioTrack,probe_nvenc
class StreamingTests(unittest.TestCase):
 def test_video_track_caps_fps_and_size(self):
  track=DesktopVideoTrack(1920,1080,120)
  self.assertEqual(track.kind,"video");self.assertEqual(track.fps,60)
  self.assertEqual(track.width,1920);self.assertEqual(track.height,1080)
  track.stop()
 def test_audio_track_is_stereo_48khz(self):
  track=PulseAudioTrack()
  self.assertEqual(track.kind,"audio");self.assertEqual(track.sample_rate,48000)
  self.assertEqual(track.channels,2);track.stop()
 def test_nvenc_probe_falls_back_without_ffmpeg(self):
  with patch("cloudpc.streaming.capture.shutil.which",return_value=None):
   self.assertFalse(probe_nvenc()["available"])
 def test_missing_pulse_device_returns_silence_frame(self):
  async def run():
   track=PulseAudioTrack()
   with patch("cloudpc.streaming.capture.shutil.which",return_value=None):
    frame=await track.recv()
   self.assertEqual(frame.samples,960);self.assertEqual(frame.sample_rate,48000)
   track.stop()
  asyncio.run(run())
if __name__=="__main__":unittest.main()
