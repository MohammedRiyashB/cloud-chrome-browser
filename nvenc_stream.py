import asyncio
import os
import shutil
import subprocess


CAPTURE_WIDTH = max(1280, min(1920, int(os.getenv("BROWSER_RENDER_WIDTH", "1920"))))
CAPTURE_HEIGHT = max(720, min(1080, int(os.getenv("BROWSER_RENDER_HEIGHT", "1080"))))


def _has_h264_nvenc():
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg or not os.path.exists("/dev/nvidia0"):
        return False
    try:
        result = subprocess.run(
            [ffmpeg,"-hide_banner","-encoders"],
            capture_output=True,text=True,timeout=8,check=False,
        )
        return result.returncode == 0 and "h264_nvenc" in result.stdout
    except Exception:
        return False


async def nvenc_available():
    """Run a real H.264 NVENC encode; encoder listing alone is not sufficient."""
    if not _has_h264_nvenc():
        print("[nvenc] NVIDIA device or FFmpeg h264_nvenc encoder is missing.", flush=True)
        return False
    ffmpeg = shutil.which("ffmpeg")
    command = [
        ffmpeg,"-hide_banner","-loglevel","error",
        "-f","lavfi","-i","testsrc2=size=320x180:rate=30",
        "-frames:v","2","-pix_fmt","yuv420p",
        "-c:v","h264_nvenc","-preset","p2","-tune","ull",
        "-f","null","-",
    ]
    process = None
    try:
        process = await asyncio.create_subprocess_exec(
            *command,stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await asyncio.wait_for(process.communicate(),timeout=15)
        if process.returncode == 0:
            print("[nvenc] real NVIDIA H.264 encode probe passed.", flush=True)
            return True
        detail = (stderr or b"").decode(errors="replace").strip()
        print("[nvenc] H.264 hardware encode probe failed: " + (detail[-320:] or "FFmpeg exit " + str(process.returncode)), flush=True)
        return False
    except Exception as exc:
        if process and process.returncode is None:
            process.kill()
            await process.wait()
        print("[nvenc] H.264 hardware encode probe error: " + str(exc)[:240], flush=True)
        return False


async def x11grab_available(display,width,height):
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg or not display:
        return False
    env = os.environ.copy()
    env["DISPLAY"] = display
    command = [
        ffmpeg,"-hide_banner","-loglevel","error",
        "-f","x11grab","-draw_mouse","0","-video_size",str(width)+"x"+str(height),
        "-framerate","1","-i",display+".0",
        "-frames:v","1","-f","null","-",
    ]
    process = None
    try:
        process = await asyncio.create_subprocess_exec(
            *command,stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,env=env,
        )
        await asyncio.wait_for(process.wait(),timeout=8)
        return process.returncode == 0
    except Exception:
        if process and process.returncode is None:
            process.kill()
            await process.wait()
        return False


class NvencEncoder:
    def __init__(self,process,mime,audio_enabled,bitrate,capture_mode):
        self.process = process
        self.mime = mime
        self.audio_enabled = audio_enabled
        self.bitrate = bitrate
        self.capture_mode = capture_mode

    @classmethod
    async def start(cls,width,height,fps,audio_enabled=False,display=None):
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            raise RuntimeError("FFmpeg is not installed")
        if width <= 1280:
            bitrate = 4_500_000 if fps >= 50 else 3_200_000
        else:
            bitrate = 10_000_000 if fps >= 50 else 6_000_000
        codec = "avc1.4D002A"
        mime = 'video/mp4; codecs="' + codec + (",mp4a.40.2" if audio_enabled else "") + '"'
        capture_preference = os.getenv("CAPTURE_MODE", "x11grab").strip().lower()
        if capture_preference not in ("display", "x11", "x11grab"):
            raise RuntimeError("H.264-only mode requires direct X11 capture; legacy image capture is disabled.")
        if not display:
            raise RuntimeError("H.264-only mode requires an Xvfb display; set BROWSER_HEADLESS=0 or allow the agent to force Xvfb.")
        if not await x11grab_available(display,CAPTURE_WIDTH,CAPTURE_HEIGHT):
            raise RuntimeError("FFmpeg x11grab cannot capture the Xvfb display; legacy image capture is disabled.")
        capture_mode = "x11grab"
        input_args = [
            "-thread_queue_size","4","-f","x11grab","-draw_mouse","0",
            "-framerate",str(fps),"-video_size",str(CAPTURE_WIDTH)+"x"+str(CAPTURE_HEIGHT),
            "-i",display+".0",
        ]
        command = [
            ffmpeg,"-hide_banner","-loglevel","error","-nostats",
            "-threads","1","-filter_threads","1",
        ] + input_args
        if audio_enabled:
            command += ["-thread_queue_size","32","-f","pulse","-i","cloudsink.monitor"]
        video_filter = (
            "format=yuv420p"
            if (width, height) == (CAPTURE_WIDTH, CAPTURE_HEIGHT)
            else f"scale={width}:{height}:flags=fast_bilinear,format=yuv420p"
        )
        command += [
            "-map","0:v:0","-vf",video_filter,
            "-c:v","h264_nvenc","-preset","p2","-tune","ull",
            "-rc","cbr","-b:v",str(bitrate),"-maxrate",str(bitrate),
            "-bufsize",str(bitrate),"-profile:v","main","-level:v","4.2",
            "-g",str(max(1,fps)),"-bf","0","-rc-lookahead","0","-pix_fmt","yuv420p",
        ]
        if audio_enabled:
            command += ["-map","1:a:0","-c:a","aac","-b:a","128k","-ar","48000","-ac","2"]
        command += [
            "-movflags","+empty_moov+default_base_moof+frag_keyframe",
            "-frag_duration","50000","-flush_packets","1","-f","mp4","pipe:1",
        ]
        env = os.environ.copy()
        env["PULSE_ALLOW_RUNNING_AS_ROOT"] = "1"
        env["PULSE_SERVER"] = "unix:/run/pulse/native"
        if display:
            env["DISPLAY"] = display
        process = await asyncio.create_subprocess_exec(
            *command,
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,env=env,limit=256*1024,
        )
        if process.stdout is None:
            raise RuntimeError("FFmpeg H.264 output pipe was not created")
        print("[nvenc] capture mode:",capture_mode,flush=True)
        return cls(process,mime,audio_enabled,bitrate,capture_mode)

    async def read_chunks(self):
        if self.process.stdout is None:
            raise RuntimeError("FFmpeg output pipe is unavailable")
        while True:
            chunk = await self.process.stdout.read(16384)
            if not chunk:
                break
            yield chunk
        await self.process.wait()
        if self.process.returncode:
            raise RuntimeError("FFmpeg NVENC exited with code " + str(self.process.returncode))

    async def close(self):
        if self.process.returncode is None:
            self.process.terminate()
            try:
                await asyncio.wait_for(self.process.wait(),timeout=3)
            except asyncio.TimeoutError:
                self.process.kill()
                await self.process.wait()
