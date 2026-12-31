# Security posture and scope

This is a local educational sample using only fictional records. It is not production ready or asserted to be invulnerable. Never expose its loopback listener through a public proxy or use it for confidential real data.

## Threat model and controls

- Unauthorized local clients: require separately generated high-entropy reader/editor bearer tokens; no default credentials, no auth bypass; fixed-length digest comparisons; no token in responses or logs.
- Unauthorized mutation: reader cannot create or update; routes are exact and validated using the original request-line target, rejecting encoded SKU tricks, query strings, absolute-form and double-slash targets. Exactly one Host header must match the bound IPv4 loopback address and actual port; this rejects foreign, absent and duplicate Host values and reduces DNS-rebinding exposure. This is single inventory, not tenant isolation.
- Injection or unexpected data: exact schemas, integer-not-boolean checks, restricted SKU alphabet, printable bounded strings, duplicate-key and nonfinite JSON rejection, SQL binding. Names are returned as JSON, not HTML.
- Ambiguous framing and excessive input: reject transfer encoding, duplicate length, unsupported media type, unexpected bodies; one request per connection, socket inactivity timeout, body and storage bounds. Standard library header limits still apply. Slow clients can block the single server, and this is not a rate limiter or overall deadline.
- Race/lost update: transaction plus optimistic version comparison; schema constraints; repeatable migration; startup migration assumes one operator.
- Information leaks: uniform errors, non-caching JSON responses, no raw request logging. Files created with restrictive umask; an existing path must already be private and trusted. No encrypted SQLite or OS-level key management.

## Required before production

Use a supported web server/framework behind TLS, real identity and unique users with scoped roles, credential rotation/revocation, object-level authorization when needed, scoped CSRF controls if browser cookies are added, strict request and rate limits, concurrency and load tests, structured redacted audit logging, monitoring, encrypted storage and tested recovery. Review package/runtime advisories continuously and independently test the deployed configuration. Without those changes and an independent assessment, no production claim is appropriate.

## Checks

Run unit and real loopback HTTP integration tests. No third-party runtime dependencies, but Python, SQLite, OS and GitHub Actions are dependencies and must remain patched. Review pinned CI actions regularly. No live credentials, databases, private business code or customer data belong in a published repository. Do not report secrets by opening a public issue.
