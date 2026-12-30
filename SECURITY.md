# Security Policy

## Reporting a vulnerability

Please report suspected vulnerabilities privately through GitHub: open the
repository's **Security** tab and choose **Report a vulnerability** (private
vulnerability reporting). Do not open a public issue with exploit details, and do
not include secrets, credentials, or private user content in a report. A minimal
reproduction with synthetic data is enough.

If private vulnerability reporting is unavailable to you, open a public issue that
only states that you have a security report to share, without any technical details,
and wait for a private channel to be arranged.

## Scope

Reports are most useful when they concern the installer and its trust boundaries:
path handling, symlink and race conditions, the managed block, backup and recovery,
bundle verification, and the resume and work-item contracts. The documented trust
boundaries and residual risks are described in
[docs/installer-threat-model.md](docs/installer-threat-model.md); behavior that is
explicitly documented there as out of scope is not treated as a vulnerability, but
reports that show the documentation itself is wrong are welcome.

## Supported versions

Security fixes are made for the latest published release line. Please check whether
the issue still exists in the current version before reporting.
