# Security Policy

## Reporting a vulnerability

Report vulnerabilities privately to the maintainers. Do not open a
public issue for a suspected vulnerability.

## Posture

- **Read-only harvesters**: the extractors read a local cargo registry and
  the local Rust compiler, then write plain text datasets; they ship no
  network surface.
- **Local artifacts stay local**: extracted corpora and generated seed YAML
  are output artifacts, never committed.
- **No credentials**: no script here stores, forwards, or prints secrets.
