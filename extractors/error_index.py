#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright Logically Magic Inc. <hello@logicallymagic.com>
# SPDX-FileCopyrightText: Copyright Hamid Jahanzad <Hamid@Jahanzad.com>
# SPDX-FileCopyrightText: Copyright Contributors to the LLM8:Corpus
# SPDX-License-Identifier: Apache-2.0

"""Extractor: rustc error codes -> kb seed YAML, using the LOCAL compiler.

`rustc --explain <CODE>` is the canonical, version-matched explanation for
every error code and works offline. This is far more robust than scraping
the rust repo (whose paths move).

Usage:
  python3 extractors/error_index.py [--out seeds/error_codes.yaml]
                                    [--rustc rustc] [--codes E0308,E0382]

By default it walks a curated priority list (the errors small models and
beginners hit most) plus an auto-scan of E0001..E0799 that actually exist.

Each emitted node:
  type: pitfall
  title: "<CODE> <first sentence>"
  body:  <full explanation, code fences stripped to plain text, truncated>
  tags:  [errors, e0308]
  source: rustc-explain
  edges: { to: pit-<lowercase code>, kind: self } (no-op, keeps schema uniform)
"""
import argparse
import subprocess
import sys
from pathlib import Path

# Highest-frequency / highest-value codes for a Rust assistant, in order.
PRIORITY = [
    "E0308", "E0382", "E0502", "E0597", "E0277", "E0599", "E0304", "E0271",
    "E0499", "E0507", "E0106", "E0433", "E0432", "E0515", "E0596", "E0658",
    "E0603", "E0616", "E0624", "E0707", "E0716", "E0505", "E0506", "E0133",
    "E0503", "E0509", "E0061", "E0063", "E0609", "E0601",
]


def rustc_explain(rustc: str, code: str) -> str:
    """Return the explanation text, or '' if the code does not exist."""
    try:
        p = subprocess.run(
            [rustc, "--explain", code],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (subprocess.TimeoutExpired, OSError):
        return ""
    if p.returncode != 0:
        return ""
    text = p.stdout.strip()
    # rustc exits 0 for unknown codes too; detect its message explicitly.
    if "is not a valid error code" in text or "no extended information" in text:
        return ""
    if not text:
        return ""
    return text


def discover_codes(rustc: str, limit: int = 800) -> list[str]:
    """Scan E0001..E0<limit> and keep the ones rustc knows."""
    found = []
    for n in range(1, limit + 1):
        code = f"E{n:04d}"
        if rustc_explain(rustc, code):
            found.append(code)
    return found


def to_plain(text: str) -> str:
    """Strip code fences; keep the code itself as indented text."""
    out = []
    for line in text.splitlines():
        if line.strip().startswith("```"):
            continue
        out.append(line)
    return "\n".join(out)


def first_sentence(text: str) -> str:
    flat = " ".join(text.split())
    for sep in (". ", ".\n"):
        i = flat.find(sep)
        if 0 <= i < 200:
            return flat[: i + 1].strip()
    return flat[:120].strip()


def yaml_str(s: str) -> str:
    """Emit a safe double-quoted YAML scalar."""
    s = s.replace("\\", "\\\\").replace('"', '\\"')
    s = s.replace("\n", "\\n").replace("\t", " ")
    return f'"{s}"'


def emit(code: str, text: str) -> str:
    body = to_plain(text).strip()
    if len(body) > 1800:
        body = body[:1800].rsplit(" ", 1)[0] + " …"
    title = f"{code} {first_sentence(body)}"
    node_id = f"pit-{code.lower()}"
    return (
        f"- id: {node_id}\n"
        f"  type: pitfall\n"
        f"  title: {yaml_str(title)}\n"
        f"  body: {yaml_str(body)}\n"
        f"  confidence: 0.5\n"
        f"  tags: [errors, {code.lower()}]\n"
        f"  source: rustc-explain\n"
        f"  valid_for: rustc\n"
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="seeds/error_codes.yaml")
    ap.add_argument("--rustc", default="rustc")
    ap.add_argument("--codes", default="", help="comma list; overrides priority")
    ap.add_argument("--scan", action="store_true",
                    help="auto-discover ALL codes (slow, ~2-5 min)")
    args = ap.parse_args()

    if args.codes:
        codes = [c.strip().upper() for c in args.codes.split(",") if c.strip()]
    elif args.scan:
        print("scanning rustc for known error codes…", file=sys.stderr)
        codes = discover_codes(args.rustc)
    else:
        codes = PRIORITY

    emitted, skipped = 0, 0
    chunks = []
    for code in codes:
        text = rustc_explain(args.rustc, code)
        if not text:
            skipped += 1
            print(f"  skip {code} (unknown)", file=sys.stderr)
            continue
        chunks.append(emit(code, text))
        emitted += 1
        print(f"  ok   {code}", file=sys.stderr)

    if not chunks:
        print("nothing emitted", file=sys.stderr)
        sys.exit(1)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    spdx = (
        "# SPDX-FileCopyrightText: Copyright Logically Magic Inc. "
        "<hello@logicallymagic.com>\n"
        "# SPDX-FileCopyrightText: Copyright Hamid Jahanzad "
        "<Hamid@Jahanzad.com>\n"
        "# SPDX-FileCopyrightText: Copyright Contributors to the LLM8:KB\n"
        "# SPDX-License-Identifier: Apache-2.0\n\n"
    )
    out_path.write_text(spdx + "".join(chunks))
    print(f"wrote {emitted} nodes to {out_path} (skipped {skipped})",
          file=sys.stderr)


if __name__ == "__main__":
    main()
