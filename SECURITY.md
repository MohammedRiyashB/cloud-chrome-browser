<div align="center">

<img src="https://img.shields.io/badge/Cloud_Chrome-Security_Policy-172554?style=for-the-badge&logo=github&logoColor=white" alt="Cloud Chrome security policy">
<a href="https://github.com/MohammedRiyashB/cloud-chrome-browser/releases"><img src="https://img.shields.io/github/v/release/MohammedRiyashB/cloud-chrome-browser?style=flat-square" alt="Latest release"></a>
<a href="https://github.com/MohammedRiyashB/cloud-chrome-browser/security"><img src="https://img.shields.io/badge/Security-Private_disclosure-0f766e?style=flat-square" alt="Security disclosure"></a>

# 🔐 Security Policy

**Responsible disclosure helps keep Cloud Chrome and its users safer.**

</div>

> Cloud Chrome is an experimental remote-browser project. The relay, notebook agent, browser session, and TV/phone clients run across separate environments. Do not assume that an experimental deployment is suitable for sensitive workloads or public multi-user hosting.

## 🧭 Security boundaries

```mermaid
flowchart LR
  TV["TV viewer<br/>Password-protected"] <-->|"HTTPS / WSS"| RELAY["Colab relay<br/>Session + pairing"]
  PHONE["Phone controller<br/>PIN pairing"] <-->|"WSS"| RELAY
  RELAY <-->|"Agent secret / WSS"| AGENT["Notebook agent<br/>Colab / Kaggle"]
  AGENT --> BROWSER["Chromium session<br/>Remote pages"]
```

These are the intended connection boundaries, not a security certification. Report vulnerabilities that cross an authentication boundary, expose credentials or sessions, or let an unauthorised party control or disrupt another user's browser session.

## ✅ Supported versions

| Version | Security support |
|---|---|
| Latest published release | Best-effort security fixes; check the [Releases page](https://github.com/MohammedRiyashB/cloud-chrome-browser/releases) for the current version. |
| `main` branch | Development branch; fixes may land here before a release. No release-level stability guarantee. |
| Older releases | Not guaranteed to receive fixes. Update to the latest release before reporting an issue that may already be fixed. |

Cloud Chrome is maintained on a best-effort basis. There is no paid security-response SLA or bug-bounty programme unless the repository explicitly announces one.

## 🚨 Report a vulnerability privately

**Please do not publish exploitable details in a public GitHub issue, discussion, pull request, screenshot, or social post.**

1. Open the repository's [Security tab](https://github.com/MohammedRiyashB/cloud-chrome-browser/security).
2. Use **Report a vulnerability** / GitHub Private Vulnerability Reporting if that option is enabled for the repository.
3. If private reporting is unavailable, contact the maintainer through the [GitHub profile](https://github.com/MohammedRiyashB) and request a private disclosure route. Do not include exploit details in the public contact request.
4. Wait for a private channel before sending proof-of-concept material, logs, or sensitive technical details.

Include the following when a private channel is available:

- A concise description and the potential security impact.
- The affected release, commit, component, endpoint, and configuration (where known).
- Clear reproduction steps and a minimal, non-destructive proof of concept.
- Any prerequisites, permissions, or user interaction needed.
- Redacted logs or screenshots that do not expose secrets, tokens, pairing PINs, session cookies, personal data, or private URLs.
- Your preferred acknowledgement name or whether you prefer to remain uncredited.

## 🧪 What is in scope

| Area | Examples of security-relevant findings |
|---|---|
| Relay authentication | TV password bypass, notebook-agent secret bypass, or access to another user's session. |
| Phone pairing | PIN bypass, practical PIN brute-force bypass, or unauthorised controller attachment. |
| WebSocket/session handling | Missing or bypassable access checks, session confusion, or unauthorised control messages. |
| Secrets and configuration | Secret leakage through logs, errors, repository files, or exposed configuration. |
| Browser-agent boundary | Unauthorised commands or control of the notebook-hosted Chromium session. |
| Availability and resource handling | A remotely exploitable weakness that can materially exhaust relay or agent resources. |
| Dependencies and build pipeline | A demonstrable vulnerability in a dependency or workflow that affects this project. |

## 🛑 Safe research rules

- Test only systems you own or have explicit permission to assess. Do not probe a public Firebase deployment or Colab Cloudflare Tunnel without written permission.
- Do not access, modify, download, or disclose other users' data or sessions.
- Do not perform destructive actions, persistent access, denial-of-service tests, credential harvesting, or social engineering.
- Do not use real passwords, active pairing PINs, relay secrets, access tokens, or personal data in a proof of concept.
- Stop testing and report privately as soon as you confirm a plausible vulnerability.

## 🔄 What happens after a report

```mermaid
flowchart TD
  A["Private report received"] --> B["Triage and acknowledge"]
  B --> C["Reproduce safely and assess impact"]
  C --> D{ "Valid and in scope?" }
  D -->|Yes| E["Prepare and verify a fix"]
  D -->|Needs detail| F["Ask reporter for clarification"]
  D -->|No| G["Explain assessment and close"]
  F --> C
  E --> H["Coordinate disclosure and release"]
```

The maintainer will make a reasonable effort to acknowledge and assess a report, keep the reporter informed when practical, and coordinate public disclosure after a fix or mitigation is available. Response times depend on maintainer availability and issue severity; no fixed deadline is promised.

## 🛡️ Deployment hygiene

- Set strong, unique values for `BROWSER_PASSWORD` and `RELAY_SECRET`; never reuse the same value.
- Keep runtime secrets in the Colab runtime or private secret input facility. Firebase Hosting files are public and must never contain secrets. Never commit them.
- Rotate credentials immediately if they may have been exposed. Restart the agent after rotating `RELAY_SECRET` so both sides use the same new value.
- Keep notebook sessions and logs private. Redact secrets, pairing PINs, tokens, cookies, and personal data before sharing diagnostics.
- Stop notebook agents that are no longer in use and avoid exposing development instances to untrusted networks.
- Remember that the project is designed for an experimental single-viewer setup, not a hardened multi-tenant production fleet.

## 📎 Related project pages

- [Contribution guide](CONTRIBUTING.md)
- [Tools and technology acknowledgements](CONTRIBUTORS.md)
- [Release notes](https://github.com/MohammedRiyashB/cloud-chrome-browser/releases)
- [Open a non-sensitive bug report](https://github.com/MohammedRiyashB/cloud-chrome-browser/issues/new/choose)

<div align="center">

*Thank you for helping improve Cloud Chrome responsibly.*

</div>

## Automated repository secret scanning

The repository includes a Gitleaks workflow at `.github/workflows/secret-scan.yml`. It scans the Git history on pushes to `main` and `release/**`, on pull requests targeting `main`, and when manually dispatched. The workflow fetches full history so that a secret removed in a later commit is not silently treated as never exposed.

A scanner result is a detection signal, not a credential revocation mechanism. If a real credential is found:

1. Revoke or rotate it immediately with the issuing provider.
2. Replace it in deployment/notebook secret settings and restart affected services.
3. Review access logs and relevant account activity.
4. Remove the credential from the working tree and assess whether history cleanup is needed.
5. Do not paste the live value into a public issue, PR, discussion, or log.

This Gitleaks workflow is separate from GitHub-native secret scanning and push protection. Review **Settings → Code security and analysis** to confirm which native controls are available and enabled for this repository. A workflow being present does not prove that native push protection is enabled.
