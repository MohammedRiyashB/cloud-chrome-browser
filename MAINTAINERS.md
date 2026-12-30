# Maintainers

This file identifies the people who currently have project-maintenance responsibility. It is intentionally separate from `CONTRIBUTORS.md`, which acknowledges tools, services, and technologies and is not a list of GitHub commit contributors.

## Current maintainership

| Role | GitHub account | Responsibilities |
|---|---|---|
| Primary maintainer and repository owner | [@MohammedRiyashB](https://github.com/MohammedRiyashB) | Project direction, repository administration, review and merge decisions, releases, security triage, and maintenance of the official deployment configuration. |

No additional maintainer accounts or teams are currently designated.

## Responsibilities

The primary maintainer is responsible for:

- Reviewing proposed changes for scope, correctness, security, and compatibility.
- Managing release tags, release notes, downloadable assets, and container publication.
- Handling private vulnerability reports and coordinating fixes.
- Keeping the documented architecture, threat model, and roadmap reasonably aligned with the code.
- Managing repository access, CI permissions, and GitHub security settings.

## Contributors

Contributors can propose changes through issues and pull requests. A contribution does not automatically grant maintainer permissions or authority to publish releases. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Security reports

Do not report exploitable vulnerabilities in public issues or pull requests. Follow [SECURITY.md](SECURITY.md) and use GitHub Private Vulnerability Reporting when it is enabled.

## Release authority

Only the primary maintainer or a person explicitly granted release permissions should create official version tags or publish release artifacts. Automated workflows may build and upload assets, but they do not grant a contributor additional repository permissions.

## Maintenance expectations

Cloud Chrome is maintained on a best-effort basis. There is no guaranteed review, support, or security-response SLA. The project does not currently promise 24/7 service availability.
