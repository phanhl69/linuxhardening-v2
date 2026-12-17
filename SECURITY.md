# Security Policy

## Scope and Operational Boundaries

The CIS Benchmark Master Rule Catalog is a **read-only data catalog and validation framework**.
By design, this repository:

- Does **not** execute arbitrary shell commands, `eval()`, or `exec()` on rule content.
- Does **not** modify operating system configurations, require root privileges, or connect to remote hosts during validation or testing.
- Uses a hardened YAML parser (`StrictSafeLoader` subclassing `yaml.SafeLoader`) that rejects custom Python tags (`!!python/...`), duplicate mapping keys, oversized inputs, and excessive nesting depth.
- Enforces path traversal protection (`resolve_safe_path`) on all catalog file loading, importing, and exporting operations to prevent `..` or symlink escapes outside configured root directories.
- Prohibits storing credentials, passwords, private keys, tokens, or sensitive host data in fixtures or rule files.

## Supported Versions

| Component | Version | Security Support |
| --- | --- | --- |
| `cis-catalog` | `0.1.x` | Active development |

## Reporting a Vulnerability

If you discover a security issue in the catalog loader, validator, schema handling, or CI pipeline (for example, a YAML parser bypass, path traversal vulnerability, or accidental inclusion of restricted/sensitive material):

1. **Do not** open a public issue with exploit details or sensitive fixtures.
2. Document the affected file path, reproduction steps, and potential impact.
3. Contact the repository maintainers privately or via your organization's security disclosure channel.
4. Include `cis-catalog` version and Python version details so the issue can be reproduced in an isolated environment.
