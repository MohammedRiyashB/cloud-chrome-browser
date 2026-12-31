# Windows Cloud PC host

This is a self-hosted Windows 11 VM system. It is not supported on Kaggle notebooks or other managed notebook services that prohibit remote desktop / general-purpose VM workloads.

## Linux host prerequisites

- x86_64 Linux with writable `/dev/kvm`
- QEMU system x86, qemu-img, Secure-Boot OVMF and swtpm
- Xvfb, xdotool, PulseAudio and PulseAudio utilities
- Python 3.11+ with `requirements-cloudpc.txt` and `requirements-host.txt`
- Persistent block storage for the qcow2 system disk, OVMF variables and TPM state

Install packages with `sudo bash scripts/install_host_deps.sh`, then run `python -m cloudpc.vm_host.cli doctor`.

## Runtime and phone pairing

Create a session using:

```bash
python -m cloudpc.session_cli --control-plane https://cloud-chrome-browser.onrender.com
```

The command prints the session ID and host/TV credentials. Open the TV page and enter the TV access password. The TV login automatically generates a fresh six-digit phone PIN and displays it in the top-left pairing badge. Open `/controller` on your phone and enter only that PIN; the phone does not need the session ID. Pairing PINs expire after six hours. When no phone is linked, the TV automatically rotates an expired PIN; the TV three-dot menu can also generate a fresh one manually. PIN lookup is rate-limited and exchanges the code over HTTPS for a high-entropy phone token. The phone tab keeps that token in session storage, so a refresh and temporary network disconnect reconnect automatically. The TV three-dot menu contains on-screen keyboard, sound, fullscreen, reconnect and generate-new-PIN actions. Re-entering the TV access password replaces the previous TV viewer, generates a fresh PIN and invalidates the prior phone pairing.

Set the host token and paths, then run:

```bash
python -m cloudpc.host_runtime --control-plane https://cloud-chrome-browser.onrender.com --session-id SESSION
```

Supply `--iso /path/to/Windows11.iso` only for first install; subsequent boots use the existing qcow2 disk.

## Phone keyboard

- The phone page uses a custom full-size QWERTY keyboard based on the supplied Logitech K120 reference layout: function row, number row, alphanumeric block, modifier row, navigation cluster, inverted-T arrows and numeric keypad.
- The six-digit PIN screen is shown before the keyboard. The Enter action requests browser fullscreen, then attempts Android landscape orientation lock and a screen wake lock. Browser/OS support is required; if orientation lock is unavailable, rotate the phone manually.
- No Google/Gboard keyboard is used for the remote key layout. Every touch key sends a key down/up event over the authenticated WebRTC data channel.
- Key sounds are short locally synthesized membrane-style clicks with an on/off control. They are generated on the phone and are not streamed to Windows.
- The six-digit PIN is a session pairing code, not the keyboard data-channel token. The control plane exchanges it for a random phone token and rate-limits incorrect PIN attempts.

## Stream and input

- TV gets a WebRTC H.264 video track and 48 kHz stereo Opus audio track.
- TV mouse movement uses a separate unordered, no-retransmit data channel. Stale pointer positions are coalesced on the host.
- TV input is restricted to mouse movement, buttons and wheel; the phone role is restricted to keyboard keys and text insertion. The host checks the peer role before queueing each event.
- The QEMU map covers every visible K120 phone key, including punctuation, modifiers, function/navigation keys, PrintScreen/ScrollLock/Pause, ContextMenu and all numeric-keypad keys. Unsupported key codes are explicitly rejected.
- Held phone keys/modifiers and TV mouse buttons are tracked per peer and released through QMP before the peer is closed.
- Mouse buttons, wheel and phone keyboard use a reliable channel and a serialized input worker.
- Render is signaling-only; video and audio do not pass through Render.
- NVENC is probed, but live aiortc H.264 hardware encoding is not integrated yet. Current live sender is software encoded.
- 0 ms end-to-end latency is impossible. Measure RTT, decode FPS, jitter and packet loss on the actual network.

## Persistence

Use a real persistent block volume mounted outside the ephemeral working directory. Checkpoints include the qcow2 disk, UEFI variables and TPM state after a confirmed clean Windows shutdown. Notebook output storage is not a suitable Windows system disk.
