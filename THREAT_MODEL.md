# Cloud Chrome threat model

## 1. Scope and deployment

The active deployment has four trust domains:

1. **Firebase Hosting:** public static TV, phone controller, and gamepad test pages.
2. **Public network edge:** a Cloudflare Quick Tunnel exposing the Colab relay over HTTPS/WSS.
3. **Google Colab T4 runtime:** existing FastAPI relay, browser agent, Chromium, Xvfb, FFmpeg/NVENC, and audio/gamepad components.
4. **GitHub:** source code, generated Firebase pages, build scripts, CI workflows, and release artifacts.

Firebase does not host or execute the Python backend. The Firebase frontend build does not modify the existing Colab backend source.

## 2. Assets to protect

- TV access password (\`BROWSER_PASSWORD\`).
- Agent-to-relay authentication secret (\`RELAY_SECRET\`).
- Optional TURN username and credential.
- Active browser session, authenticated websites, cookies, and user-entered content.
- Phone pairing PIN and connected controller session.
- GitHub account, Firebase project, and Firebase CLI credentials.

## 3. Trust boundaries

| Boundary | Data crossing it | Main risks |
|---|---|---|
| User device → Firebase Hosting | Static HTML, JavaScript, public backend origin | Frontend tampering, malicious links, stale config |
| User device → Cloudflare Tunnel → Colab relay | TV password, video bytes, browser input, PIN pairing, diagnostics | Credential guessing, public endpoint abuse, interception without TLS |
| Colab agent → local relay | Agent secret, commands, encoded frames, readiness state | Secret exposure, unauthorized agent session |
| Colab Chromium → websites | Cookies, page content, downloads, browser input | Malicious websites, phishing, browser exploit |
| Developer device → GitHub/Firebase CLI | Source changes, deploy operations, project credentials | Account compromise, accidental secret commits |

## 4. Existing controls

- Firebase publishes only \`firebase/public\`; backend Python source is not part of the Hosting directory.
- \`backend-config.js\` contains only the public Colab HTTPS origin. It must not contain passwords, relay secrets, TURN credentials, or service-account keys.
- Firebase clients use HTTPS-hosted pages and connect to the backend using WSS.
- The TV viewer authenticates with \`BROWSER_PASSWORD\`.
- The Colab agent authenticates to \`/agent\` with \`RELAY_SECRET\`.
- Phone pairing uses a six-digit PIN with backend-side rate limiting.
- TV password attempts are rate-limited by the existing relay.
- The relay uses bounded frame queues and rejects unsupported stream modes.
- The current backend keeps a single active viewer/controller/agent session.

## 5. Known gaps and residual risk

- The Quick Tunnel is public and temporary. Anyone can reach the relay's public network address, even though authenticated control routes require credentials.
- The current WebSocket routes do not establish Firebase Origin allowlisting as a security boundary. Do not rely on the frontend hostname to protect backend access.
- \`/healthz\` exposes operational status metadata publicly through the tunnel.
- The gamepad diagnostics WebSocket is a public diagnostics endpoint with rate limiting; it should not be used to transmit credentials or private content.
- The backend stores pairing, active connections, and rate-limit counters in process memory. It is not a multi-tenant session platform.
- Colab may run the agent as root. Chromium's sandbox is disabled in that mode, so a compromised page may have a larger impact on the notebook runtime.
- The phone WebRTC data channel may fail on restrictive networks. The WebSocket fallback is functional but may have higher latency.
- A public TV access password is still exposed to the user entering it and should be strong and unique.

## 6. Operator requirements

- Keep \`BROWSER_PASSWORD\`, \`RELAY_SECRET\`, TURN credentials, Firebase CLI credentials, and service-account keys out of GitHub and Firebase public assets.
- Use separate values for the TV password and agent secret.
- Use a strong TV password; rotate it after suspected exposure.
- Keep the Colab notebook private and do not share runtime secrets in screenshots or logs.
- Stop the Colab runtime when not using the service.
- Update the Firebase backend origin whenever the Quick Tunnel hostname changes.
- Review GitHub Actions changes before merging, pin third-party actions to verified commit SHAs, and keep repository secret scanning enabled.

## 7. Recommended future hardening

1. Add backend-side WebSocket Origin allowlisting for the expected Firebase Hosting domains.
2. Replace Quick Tunnel with a named tunnel and stable custom hostname.
3. Add session-scoped tokens for TV and controller connections, with short lifetimes and explicit revocation.
4. Restrict or authenticate the diagnostics endpoint.
5. Introduce shared state and session routing before any multi-worker or multi-user deployment.
6. Evaluate a non-root notebook runtime to restore Chromium sandboxing where the GPU environment permits it.

## 8. Incident response

If a password, agent secret, Firebase credential, or TURN credential is suspected to be exposed:

1. Stop the affected Colab runtime.
2. Generate new \`BROWSER_PASSWORD\` and \`RELAY_SECRET\` values and replace optional TURN credentials if applicable.
3. Remove any committed credential from the repository and rotate the credential at its source; deleting a Git file alone does not revoke a secret.
4. Review GitHub Actions, Firebase Hosting deployments, and runtime logs for unexpected access.
5. Restart Colab and verify the current tunnel origin before redeploying the Firebase frontend.
