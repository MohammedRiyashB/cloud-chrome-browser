# GeForce NOW Android Gamepad Static Audit

**Audited package:** com.nvidia.geforcenow  
**XAPK version:** 6.41.39474672  
**Version code:** 567592322  
**Target SDK:** 36 · **Minimum SDK:** 23  
**Archive SHA-256:** e616f326d5699bffe9ea9f29e765d268cf14534075b9c43c53a3f76122a25fa5

This document records what was observed in the user-provided GeForce NOW XAPK. It is a static package audit, not a claim that the proprietary app was run or fully decompiled.

## 1. Package inventory

The XAPK is a 64,535,620-byte ZIP archive containing 22 entries: the base APK, app icon, XAPK manifest, and configuration split APKs. The manifest declares package com.nvidia.geforcenow, version 6.41.39474672, version code 567592322, minimum Android SDK 23 and target SDK 36.

The supplied package includes an ARM64 native-library split (config.arm64_v8a.apk) and locale/density splits. The base APK contains three DEX files (classes.dex, classes2.dex, classes3.dex) and 1,483 inventoried entries.

The ARM64 split contains seven shared libraries, including:
- libgrid.so
- libNetworkTest.so
- libNetworkTestSDK.so
- libNvTelemetry.so
- libGsAudioWebRTC.so
- libmediacodecdecoder.so
- libc++_shared.so

Cloud Chrome does not load or execute these NVIDIA native libraries.

## 2. Native virtual-controller layout

The base APK resource res/layout/controller_flex_layout.xml defines NVIDIA overlay widgets using:
- com.nvidia.uilibrary.gamepad.widget.OSGButton
- com.nvidia.uilibrary.gamepad.widget.OSGJoystick

The decoded layout provides this Android key-code mapping:

| Overlay control | Android key code | Cloud Chrome standard button index |
|---|---:|---:|
| A | 96 | 0 |
| B | 97 | 1 |
| X | 99 | 2 |
| Y | 100 | 3 |
| LB | 102 | 4 |
| RB | 103 | 5 |
| LT | 104 | 6 |
| RT | 105 | 7 |
| BACK / Select | 4 | 8 |
| START | 108 | 9 |
| L3 | 106 | 10 |
| R3 | 107 | 11 |
| D-pad Up | 19 | 12 |
| D-pad Down | 20 | 13 |
| D-pad Left | 21 | 14 |
| D-pad Right | 22 | 15 |
| GUIDE (profile constant) | 600 | 16 |
| MENU (overlay widget) | 82 | 16* |

*The overlay MENU key and DEX GUIDE constant are distinct NVIDIA-side key codes. Cloud Chrome has a 17-button standard layout, so the web test normalizes both into its index-16 slot while retaining the original raw code in its GFN reference log. This is a compatibility mapping for comparison; it does not assert NVIDIA treats the controls as identical internally.

The two OSGJoystick widgets declare:

| Stick | joystick_id | axis_scale | dead_spot | touch_area_extra |
|---|---:|---:|---:|---:|
| Left | 0 | 1.00 | 0.10 | 0.10 |
| Right | 1 | 0.90 | 0.10 | 0.10 |

These values are taken from the decoded XML resource. The test page applies a 0.10 radial deadzone and a 0.90 scale to the GFN-reference right stick. It displays the distinction against the unscaled Cloud Chrome stick.

## 3. DEX gamepad and streaming path

The three DEX files were inventoried and searched for controller-related classes, strings, fields and method references. Relevant classes include:

- com.nvidia.nsk.GamepadProfile
- com.nvidia.nsk.InputDeviceUtil
- com.nvidia.nsk.StreamClientView
- com.nvidia.nsk.dataType.GamepadEvent
- com.nvidia.nsk.dataType.GamepadEvent$GamepadEventBuilder
- com.nvidia.nsk.input.InputEventUtil
- com.nvidia.nsk.input.VirtualInputDevice
- com.nvidia.nsk.input.VirtualGamepadDevice
- com.nvidia.nsk.input.VirtualInputManager
- com.nvidia.uilibrary.gamepad.widget.OSGButton
- com.nvidia.uilibrary.gamepad.widget.OSGJoystick

The method-reference audit shows the following path:

1. OSGButton and OSGJoystick receive native Android touch events and create button or stick state changes.
2. StreamClientView has onTouchEvent, onGenericMotionEvent, onKeyDown and onKeyUp entry points.
3. GamepadProfile interprets motion axes, directional-pad values, stick movement and trigger events. It can inspect InputDevice.getMotionRange(...) to configure the device's available axes and alternate trigger axes.
4. GamepadEventBuilder builds GamepadEvent objects.
5. The stream-client implementation exposes sendGamepadEvent(GamepadEvent).
6. The app also contains VirtualInputDevice, VirtualGamepadDevice and VirtualInputManager classes for app-side virtual input-device handling.

The GamepadEvent API exposes getters for:
- event type and action
- key code
- mapped controller ID and real game-controller ID
- capture timestamp in microseconds
- clear-event information
- D-pad X/Y
- left-stick X/Y and right-stick X/Y
- left and right trigger values

GamepadProfile contains a 17-slot gamepad event buffer, a default stick threshold of 0.15, a trigger threshold close to 0.90, and a KEYCODE_GUIDE constant of 600. NVIDIA's input-device utility code includes gamepad, mouse and keyboard identification paths, along with DualSense and DualShock 4 checks.

The DEX audit also surfaced diagnostic strings for dropped or failed gamepad events when the stream client cannot send them or a touch event cannot be converted. A button lighting up in a local UI is not proof that the streaming session accepted the event.

## 4. Other gamepad-related configuration found

The supplied XAPK also contains configuration values outside the native overlay layout:

- The Mall gamepad-navigation configuration declares implementationType geronimo, a 250 ms continuous-navigation interval, an 800 ms long-press duration, joystick movement threshold 0.8, 150 ms cooloff duration, and joystick-triggered tolerance 0.06. These are treated as Mall navigation settings, not assumed to be the native streaming overlay's stick calibration.
- The IGO configuration contains gamepadLongStartPressDefaultDuration 1800 ms and longPressShortcutEnabled true. The GFN reference test therefore marks an 1.8-second START hold separately in the test log.
- The client configuration contains synthesizeEventsForGamepadInput true and forwardGamepadNavigationEventsToIframe true.
- The Mall feature-enablement snapshot contains virtualController false and osc false. These flags describe that embedded Mall configuration snapshot; they do not erase the native controller layout resource or prove the feature is disabled in every streaming session or server-side rollout.

## 5. What the upgraded test page implements

The /gamepad-test page provides three selections from the central gamepad icon:

1. **Our Virtual Gamepad** — the original Cloud Chrome Standard Gamepad mapping (17 buttons and four axes).
2. **GeForce NOW Virtual Gamepad** — a GFN native-layout reference simulation using the Android key codes and stick parameters above.
3. **Dual Test** — one touchscreen interaction updates two independent state models and two separate logs, one for Cloud Chrome and one for the GFN reference.

It includes the GFN BACK / MENU / START key codes, Guide mapping, left/right stick scaling and deadzone, trigger values, button duration, the 1.8-second START hold marker, per-source event logs, combined JSON export, and a separate Render diagnostics WebSocket. The GFN event log records the simulated event type, Android key code, normalized standard index and motion state. Render receives bounded event batches and writes sanitized [gamepad-lab] records to service runtime logs.

When linked to the active TV PIN, the selected source is normalized to Cloud Chrome's 17-button/four-axis packet and forwarded through the existing /controller/ws relay. GFN mode therefore tests the GFN mapping against Cloud Chrome's bridge; it does not inject proprietary NVIDIA JNI events.

## 6. Boundaries and verification status

The following distinctions are intentional:

- The GFN mode is a **native-layout reference simulator**, not NVIDIA's actual Android OSGButton / OSGJoystick runtime.
- The web page cannot load GeForce NOW's private Android process or its ARM64 .so libraries, cannot call NVIDIA JNI methods, and cannot guarantee a GFN game will recognize the browser Gamepad API bridge as an Android virtual controller.
- The current known Colab runtime reported that the uinput kernel module was not present. In that case Cloud Chrome uses its browser Gamepad API compatibility bridge rather than a native Linux uinput device.
- Render runtime logs are operational logs, not a persistent event database. They may be subject to the service plan's log retention and access controls.
- The APK was statically inspected. JADX/apktool were not available in the audit environment, so this record does not claim a complete human-readable Java/Kotlin decompilation of all DEX methods or a dynamic execution trace of the NVIDIA app. The targeted DEX reference audit, manifest, decoded controller XML, resource and native-library inventory are the evidence base for the mappings above.

## 7. Source materials examined

- XAPK manifest and archive entry inventory.
- Base APK file inventory and all three DEX files.
- res/layout/controller_flex_layout.xml (decoded from Android binary XML).
- Gamepad-related DEX class/method-reference inventory.
- config.arm64_v8a.apk shared-library inventory.
- Relevant app configuration JSON files.

No access tokens or account credentials are reproduced in this audit document.
