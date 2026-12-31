# Security Policy

- Session creation/revocation requires `CLOUDPC_API_KEY`.
- Each session has independent high-entropy host, TV and phone tokens; only SHA-256 token hashes are retained.
- Browser tokens are sent in the first WSS auth message, not in URL query strings.
- Sessions expire; messages are size/rate limited; TV and phone browser origins must be explicitly allowlisted.
- WebRTC media and data channels use DTLS-SRTP/DTLS protection.
- QMP is a local Unix socket. Never expose QMP, raw VNC or the host display publicly.
- Keep secrets, license keys and session tokens out of Git and notebook output.
- Session state is currently process-local; Render restart clears active sessions.
- This experimental project has not undergone an independent security audit. Report vulnerabilities privately through GitHub Security Advisories.
