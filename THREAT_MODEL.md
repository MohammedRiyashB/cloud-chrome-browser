# Cloud Chrome Threat Model

## 1. Purpose and status

This document records the main assets, trust boundaries, threats, and residual risks for the current experimental Cloud Chrome architecture. It is a design aid, not a penetration-test report, security certification, or guarantee that every listed control has been independently verified.

The model should be updated when authentication, session isolation, deployment topology, or data handling changes.

## 2. Assets to protect

| Asset | Why it matters |
|---|---|
| `BROWSER_PASSWORD` | Protects access to the TV browser session. |
| `RELAY_SECRET` | Authenticates the notebook agent to the relay. |
| Pairing PIN | Controls which phone may send input to the active session. |
| Browser session and cookies | May contain accounts, authentication state, and private page content. |
| Captured frames and audio | Can expose content visible or audible in the remote browser. |
| Controller/input channel | Can cause actions in the authenticated browser session. |
| GitHub and deployment credentials | Can modify source, publish images/releases, or change the running service. |
| Release artifacts and container image | Must correspond to the reviewed source version. |

## 3. Trust boundaries

1. **Public internet ↔ Render relay:** all inbound TV, phone, and agent traffic crosses this boundary.
2. **TV browser ↔ relay:** the viewer receives page content and sends browser input.
3. **Phone ↔ relay:** the phone requests pairing and then sends controller events.
4. **Relay ↔ notebook agent:** an authenticated WebSocket carries control and media data.
5. **Notebook agent ↔ websites:** Chromium loads arbitrary remote web content inside the notebook runtime.
6. **GitHub Actions ↔ repository/package registry:** workflows can read source and, for designated jobs, publish releases or container images.
7. **Maintainer account ↔ repository settings:** account compromise or an unsafe setting change can affect code, releases, secrets, and workflows.

## 4. Threat actors

- An unauthorised internet user attempting to reach the relay.
- Someone who obtains a browser password, relay secret, or pairing PIN.
- A malicious or compromised website loaded inside Chromium.
- A compromised notebook runtime, Render service, GitHub account, dependency, or GitHub Action.
- A malicious contributor or an accidental change that weakens authentication or exposes secrets.

## 5. Threats and current mitigations

| Threat | Potential impact | Current or intended mitigation | Residual risk |
|---|---|---|---|
| Guess or bypass TV authentication | Unauthorised viewing/control | TV password protection and login-attempt rate limiting | Weak/reused passwords, configuration mistakes, or an authentication defect can still expose the session. |
| Guess or steal phone pairing PIN | Unauthorised input | Six-digit pairing and rate limiting | A PIN is not a strong long-term identity credential; protect it and rotate/re-pair after suspected exposure. |
| Steal the agent secret | Impersonate an agent or connect to the relay | Separate `RELAY_SECRET`, stored in deployment/notebook secret settings | A leaked secret remains valid until rotated; keep logs and notebook outputs redacted. |
| Malicious website attacks the browser runtime | Abuse browser capabilities or access browser-held state | Separate notebook runtime and browser process | Arbitrary web content is part of the intended workload; the notebook runtime and active browser profile must be treated as sensitive. |
| Intercept network traffic | Observe or alter credentials, frames, or input | HTTPS/WSS on public deployment | Incorrect TLS termination, unsafe proxies, or a direct unencrypted exposure can defeat this boundary. |
| Denial of service or resource exhaustion | Interrupt streaming or consume relay/agent resources | Bounded relay buffering, rate limiting, and connection handling | No production multi-tenant quotas or public availability SLA are claimed. |
| Secret accidentally committed | Credential abuse and account/session compromise | Gitleaks workflow scans repository history and incoming changes | Scanner results require triage; a clean scan does not prove that credentials were never exposed elsewhere. Rotate any exposed credential immediately. |
| Compromised dependency or GitHub Action | Malicious code during CI/build/release | Dependabot configuration, least-privilege workflow permissions, full-SHA Action pins, SBOMs, and provenance attestations | A pinned Action can still contain a vulnerability; review upstream changes and allow Dependabot to update the pins. |
| Release artifact substitution | Users download an altered build | SHA-256 checksums and GitHub artifact attestations for newly generated releases | Users must verify the checksum and provenance; checksums alone do not prove who produced an artifact. |
| Notebook/Render restart or compromise | Session loss or exposure | Independent deployment boundaries and explicit restart procedure | Current prototype does not promise durable sessions, automatic recovery, or hardened multi-tenant isolation. |

## 6. Security controls implemented in the repository

- TV access password and separate notebook-agent shared secret.
- Six-digit phone pairing with rate limiting.
- WebSocket connection and stale-agent handling.
- Gitleaks workflow on pushes, pull requests, and manual runs.
- Dependabot configuration for Python dependencies, GitHub Actions, and Docker base-image updates.
- Release SBOM, checksum, and artifact-attestation workflows.
- Least-privilege permissions declared per publishing/scanning workflow.
- External GitHub Actions pinned to verified full commit SHAs, with version comments for Dependabot updates.
- Release source manifests validated against the trigger revision, `VERSION`, and any existing immutable tag before release artifacts are generated.

These are repository-level controls. A workflow file being committed does not prove that its first run passed, that a credential has never leaked, or that the live Render deployment is configured correctly.

## 7. Important residual risks

- Do not use the current prototype for banking, medical, highly confidential, or other sensitive sessions.
- Do not share the browser password, relay secret, or pairing PIN.
- The browser is expected to visit arbitrary sites; a site can display deceptive content or attempt browser-based attacks.
- The current design is not certified for multiple unrelated users sharing one service.
- Render Free and notebook runtimes do not provide a 24/7 availability guarantee.
- GeForce NOW, Samsung TV, DRM, and physical controller recognition are not security or compatibility certifications.
- Chromium's sandbox is disabled only when the notebook process runs as root. Root-run notebook runtimes therefore still lack Chromium's normal renderer sandbox; do not use the prototype for sensitive browser sessions.
- The current Render relay stores session and rate-limit state in process memory and runs one Uvicorn worker. Multiple workers/instances would not share pairing, agent, or rate-limit state; scaling requires shared coordination and session routing.
- Legacy `auth_server.py` rate-limits failed logins per client address, and legacy `control_server.py` validates input and bounds child processes. These controls do not protect the current relay; the legacy components are not part of its deployment.

## 8. Incident response checklist

If a secret or session credential may have leaked:

1. Revoke or rotate the affected credential immediately. Do not wait for a scanner alert.
2. Replace the value in Render/notebook secret settings and restart the affected service/runtime.
3. Check relevant provider audit logs and GitHub workflow/repository activity.
4. Remove the secret from the working tree and, where appropriate, coordinate a history rewrite. Removing a value in a later commit does not make the old value safe.
5. Preserve only redacted evidence and report security issues privately using [SECURITY.md](SECURITY.md).

## 9. Out of scope

This document does not promise protection against a compromised host provider, a compromised maintainer device/account, unknown browser/OS vulnerabilities, malicious websites that exploit an unpatched browser, or volumetric attacks against public infrastructure. Those risks require host-level controls, patching, monitoring, and operational response beyond this repository alone.
