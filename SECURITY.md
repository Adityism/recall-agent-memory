# Security and privacy

Recall is a single-host reference implementation for fictional data. Use a dedicated private workspace. Keep access keys, the entire `.demo/` directory, databases, WAL files, raw logs and backups private. Browser screenshots must exclude sign-in credentials. Third-party model endpoints receive selected application context only when live inference is explicitly enabled.

The server resolves identity and restricts records by workspace and user. It checks ownership again for a resumed run. The model receives no policy or memory write tool. User preferences can change formatting. They cannot grant access or override an authoritative record. Treat retrieved text as untrusted content.

The local launcher uses a loopback HTTP cookie. For deployment enable secure cookies, place the app behind TLS, enforce request and rate limits, and protect the single local volume. Rotate compromised keys and assess retained copies. A historical backup can contain material subsequently deleted from the active database. See the [operating guide](docs/deploy.md).

If you find a security issue, contact the repository owner privately. If a private advisory channel is available, include a minimal synthetic reproduction, software version, expected boundary and observed outcome. Keep secrets and private records out of public issues. The supplied tests cover explicit scenarios and do not constitute an independent audit.
