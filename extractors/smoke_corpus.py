#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright Logically Magic Inc. <hello@logicallymagic.com>
# SPDX-FileCopyrightText: Copyright Hamid Jahanzad <Hamid@Jahanzad.com>
# SPDX-FileCopyrightText: Copyright Contributors to the LLM8:Corpus
# SPDX-License-Identifier: Apache-2.0

"""Build a smoke-training corpus from kb seed YAML bodies + titles.

Usage: python3 extractors/smoke_corpus.py seeds/nodes.yaml data/smoke.txt [reps]

Produces plain text lines (the trainer treats each line as a document).
"""
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    yaml = None


def load(path: str) -> list[dict]:
    text = Path(path).read_text()
    if yaml is not None:
        return yaml.safe_load(text)
    # minimal fallback parser for our seed format
    nodes = []
    cur = None
    in_body = False
    for line in text.splitlines():
        if line.startswith("- id:"):
            if cur:
                nodes.append(cur)
            cur = {"id": line.split(":", 1)[1].strip(), "body": "", "title": ""}
            in_body = False
        elif cur is not None:
            if line.startswith("  title:"):
                cur["title"] = line.split(":", 1)[1].strip().strip('"')
            elif line.startswith("  body:"):
                cur["body"] = line.split(":", 1)[1].strip().strip('"')
                in_body = True
            elif in_body and line.startswith("    "):
                cur["body"] += " " + line.strip()
            elif line.startswith("  ") and ":" in line and not line.startswith("    "):
                in_body = False
    if cur:
        nodes.append(cur)
    return nodes


def main() -> None:
    src = sys.argv[1] if len(sys.argv) > 1 else "seeds/nodes.yaml"
    dst = sys.argv[2] if len(sys.argv) > 2 else "data/smoke.txt"
    reps = int(sys.argv[3]) if len(sys.argv) > 3 else 20

    nodes = load(src)
    lines = []
    for _ in range(reps):
        for n in nodes:
            title = n.get("title", "")
            body = (n.get("body") or "").replace("\n", " ")
            if title and body:
                lines.append(f"{title}: {body}")
            elif title:
                lines.append(title)
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    Path(dst).write_text("\n".join(lines) + "\n")
    print(f"wrote {len(lines)} lines to {dst}")


if __name__ == "__main__":
    main()