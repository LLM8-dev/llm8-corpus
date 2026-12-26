#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright Logically Magic Inc. <hello@logicallymagic.com>
# SPDX-FileCopyrightText: Copyright Hamid Jahanzad <Hamid@Jahanzad.com>
# SPDX-FileCopyrightText: Copyright Contributors to the LLM8:Corpus
# SPDX-License-Identifier: Apache-2.0

"""Build a Rust *code* corpus for training the writer.

Sources, in priority order:
  1. A curated set of small, self-contained, idiomatic Rust programs (below).
  2. Every `.rs` file in this workspace (excluding generated/target code).

The model is tiny, so what matters is *pattern density*: short functions,
structs with derives, iterators, match arms, Result/`?` flows. Each program is
emitted as a single line (the trainer treats lines as documents) with a
`// task: <name>` header so the model can learn to continue from a prompt.

Usage: python3 extractors/rust_corpus.py [--out data/rust.txt] [--reps 40]
"""
import argparse
import sys
from pathlib import Path

# Curated idiomatic Rust. Keep each block small and self-contained.
SAMPLES = [
    # functions + arithmetic
    ("fn add(a: i32, b: i32) -> i32 { a + b }", "add"),
    ("fn sub(a: i32, b: i32) -> i32 { a - b }", "sub"),
    ("fn mul(a: i32, b: i32) -> i32 { a * b }", "mul"),
    ("fn div(a: f64, b: f64) -> f64 { a / b }", "div"),
    ("fn abs(x: i32) -> i32 { if x < 0 { -x } else { x } }", "abs"),
    ("fn max_of(a: i32, b: i32) -> i32 { if a > b { a } else { b } }", "max_of"),
    ("fn square(x: i32) -> i32 { x * x }", "square"),
    ("fn is_even(n: i32) -> bool { n % 2 == 0 }", "is_even"),
    ("fn sum_slice(xs: &[i32]) -> i32 { xs.iter().sum() }", "sum_slice"),
    ("fn double_all(xs: &[i32]) -> Vec<i32> { xs.iter().map(|x| x * 2).collect() }", "double_all"),
    ("fn evens(xs: &[i32]) -> Vec<i32> { xs.iter().copied().filter(|x| x % 2 == 0).collect() }", "evens"),
    ("fn first_word(s: &str) -> &str { s.split_whitespace().next().unwrap_or(\"\") }", "first_word"),
    ("fn count_chars(s: &str) -> usize { s.chars().count() }", "count_chars"),
    ("fn reverse(s: &str) -> String { s.chars().rev().collect() }", "reverse"),
    ("fn upper(s: &str) -> String { s.to_uppercase() }", "upper"),
    ("fn join_words(words: &[&str]) -> String { words.join(\" \") }", "join_words"),
    # ownership / borrowing
    ("fn longest<'a>(a: &'a str, b: &'a str) -> &'a str { if a.len() >= b.len() { a } else { b } }", "longest"),
    ("fn take(v: Vec<i32>) -> usize { v.len() }", "take"),
    ("fn borrow(v: &Vec<i32>) -> usize { v.len() }", "borrow"),
    ("fn mutate(v: &mut Vec<i32>) { v.push(1); }", "mutate"),
    # structs / impl
    ("#[derive(Debug, Clone, Copy, PartialEq)]\nstruct Point { x: i32, y: i32 }", "point"),
    ("impl Point {\n    fn new(x: i32, y: i32) -> Self { Point { x, y } }\n    fn dist2(&self) -> i32 { self.x * self.x + self.y * self.y }\n}", "point_impl"),
    ("#[derive(Debug, Default)]\nstruct Counter { count: u32 }", "counter"),
    ("impl Counter {\n    fn inc(&mut self) { self.count += 1; }\n    fn get(&self) -> u32 { self.count }\n}", "counter_impl"),
    # enums / match
    ("#[derive(Debug)]\nenum Shape { Circle(f64), Square(f64) }", "shape"),
    ("fn area(s: &Shape) -> f64 {\n    match s {\n        Shape::Circle(r) => 3.14 * r * r,\n        Shape::Square(a) => a * a,\n    }\n}", "area"),
    ("fn describe(n: i32) -> &'static str {\n    match n {\n        0 => \"zero\",\n        x if x > 0 => \"positive\",\n        _ => \"negative\",\n    }\n}", "describe"),
    # Option / Result
    ("fn checked_div(a: i32, b: i32) -> Option<i32> { if b == 0 { None } else { Some(a / b) } }", "checked_div"),
    ("fn parse_num(s: &str) -> Result<i32, std::num::ParseIntError> { s.parse() }", "parse_num"),
    ("fn read_len(s: &str) -> Result<usize, String> {\n    let n: usize = s.parse().map_err(|_| \"bad number\".to_string())?;\n    Ok(n)\n}", "read_len"),
    ("fn first_char(s: &str) -> Option<char> { s.chars().next() }", "first_char"),
    # iterators
    ("fn factorial(n: u64) -> u64 { (1..=n).product() }", "factorial"),
    ("fn fib(n: u32) -> u64 {\n    let (mut a, mut b) = (0u64, 1u64);\n    for _ in 0..n { let t = a + b; a = b; b = t; }\n    a\n}", "fib"),
    ("fn word_count(s: &str) -> usize { s.split_whitespace().count() }", "word_count"),
    ("fn max_elem(xs: &[i32]) -> Option<i32> { xs.iter().copied().max() }", "max_elem"),
    ("fn chunks_sum(xs: &[i32], n: usize) -> Vec<i32> { xs.chunks(n).map(|c| c.iter().sum()).collect() }", "chunks_sum"),
    # tests
    ("#[cfg(test)]\nmod tests {\n    use super::*;\n    #[test]\n    fn adds() { assert_eq!(add(2, 3), 5); }\n}", "tests_add"),
    ("#[test]\nfn is_even_works() { assert!(is_even(4)); assert!(!is_even(3)); }", "test_even"),
    # main / io
    ("fn main() {\n    let args: Vec<String> = std::env::args().collect();\n    println!(\"{:?}\", args);\n}", "main_args"),
    ("use std::fs;\nfn read_file(p: &str) -> std::io::Result<String> { fs::read_to_string(p) }", "read_file"),
    # collections
    ("use std::collections::HashMap;\nfn counts(words: &[&str]) -> HashMap<String, usize> {\n    let mut m = HashMap::new();\n    for &w in words { *m.entry(w.to_string()).or_insert(0) += 1; }\n    m\n}", "counts"),
]


def workspace_rs_files(root: Path):
    for p in root.glob("crates/**/*.rs"):
        if "target" in p.parts:
            continue
        yield p


def _version_key(dirname: str) -> tuple:
    """Sort key for a crate directory name like "serde-1.0.200"."""
    # split name-version at the last '-<digit>'
    parts = dirname.rsplit("-", 1)
    if len(parts) != 2:
        return (0, 0, 0)
    nums = []
    for tok in parts[1].split("."):
        try:
            nums.append(int(tok))
        except ValueError:
            nums.append(0)
    while len(nums) < 3:
        nums.append(0)
    return tuple(nums[:3])


def cargo_registry_rs_files():
    """Every .rs file in the local cargo registry, one version per crate.

    The registry often keeps several versions of the same crate (1158 dirs for
    721 unique names in our cache). Training on duplicates weights those crates
    repeatedly and inflates the dataset, so keep only the highest version of
    each crate name.
    """
    home = Path.home()
    for reg in (home / ".cargo/registry/src",):
        if not reg.exists():
            continue
        by_name: dict[str, list[Path]] = {}
        for crate_dir in reg.glob("*/*"):
            if not crate_dir.is_dir():
                continue
            name = crate_dir.name.rsplit("-", 1)[0]
            by_name.setdefault(name, []).append(crate_dir)
        # Auto-generated FFI/binding crates dominate by byte count (windows-sys,
        # linux-raw-sys, aws-lc-sys, web-sys, ...) and are ~38% of the local
        # registry. Training on them teaches struct-field and const-table
        # patterns, not how to write Rust — the 34.6M model emitted
        # `struct CUpti_ActivityKernel13 { pub kind: ..., pub kind: ... }`
        # straight from these. Skip them.
        GENERATED_PREFIXES = (
            "windows-sys", "windows-targets", "windows_", "windows-", "winapi",
            "linux-raw-sys", "web-sys", "js-sys", "aws-lc-sys", "aws-sdk-",
            "aws-smithy-", "wasm-bindgen", "wasi", "libc-sys",
        )
        GENERATED_SUFFIXES = ("-sys", "-bindings", "-types")

        def is_generated_crate(name: str) -> bool:
            return name.startswith(GENERATED_PREFIXES) or name.endswith(GENERATED_SUFFIXES)

        for name, dirs in by_name.items():
            if is_generated_crate(name):
                continue
            dirs.sort(key=lambda d: _version_key(d.name), reverse=True)
            chosen = dirs[0]  # highest version
            for p in chosen.glob("**/*.rs"):
                # Skip binding subdirectories that are generated even when the
                # crate itself is hand-written (cudarc's cusolver/sys/mod.rs,
                # etc.). `sys` modules are FFI wrappers by convention.
                parts = p.parts
                if "sys" in parts or "ffi" in parts or "bindings" in parts:
                    continue
                yield p


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/rust.txt")
    ap.add_argument("--reps", type=int, default=40)
    ap.add_argument("--workspace", action="store_true",
                    help="also include this repo's .rs files")
    ap.add_argument("--tiny", action="store_true",
                    help="also emit a small memorizable set to data/tiny.txt")
    ap.add_argument("--crates", action="store_true",
                    help="include .rs files from the local cargo registry (real crates)")
    ap.add_argument("--max-bytes", type=int, default=300_000_000,
                    help="cap output size when using --crates")
    args = ap.parse_args()

    lines = []
    for _ in range(args.reps):
        for code, name in SAMPLES:
            # collapse to one line so the trainer sees it as one document
            flat = " ".join(code.split())
            lines.append(f"// task: {name} {flat}")

    if args.workspace:
        root = Path(__file__).resolve().parent.parent
        for p in workspace_rs_files(root):
            try:
                text = p.read_text()
            except OSError:
                continue
            for line in text.splitlines():
                line = line.strip()
                # skip empty/very short lines and comments-only noise
                if len(line) < 12 or line.startswith("//"):
                    continue
                lines.append(line)

    if args.crates:
        # Real idiomatic Rust from downloaded crates. Filter for signal:
        # skip tests/benches/examples-heavy and generated code; keep source.
        import hashlib

        budget = args.max_bytes
        used = sum(len(x) + 1 for x in lines)
        kept_files = 0
        seen_hashes: set[str] = set()
        for p in cargo_registry_rs_files():
            if used >= budget:
                break
            # Skip non-src paths and obvious test/bench dirs.
            parts = p.parts
            if "tests" in parts or "benches" in parts or "examples" in parts:
                continue
            if p.name in ("build.rs", "lib.rs") and len(str(p)) > 200:
                continue
            try:
                text = p.read_text()
            except (OSError, UnicodeDecodeError):
                continue
            # crude quality filter: prefer files with real fn/impl/struct code
            if text.count("fn ") < 2:
                continue
            if "#![no_std]" in text and text.count("unsafe") > 5:
                continue
            kept_files += 1
            # Skip generated code and vendored/third-party dumps embedded in
            # crates — those are large and unrepresentative of idiomatic source.
            first = text[:500]
            if "automatically generated" in first or "DO NOT EDIT" in first:
                continue
            # Content-hash dedup: repeated files across crates inflate training.
            h = hashlib.sha1(text.encode("utf-8", "ignore")).hexdigest()
            if h in seen_hashes:
                continue
            seen_hashes.add(h)

            for line in text.splitlines():
                line = line.strip()
                if len(line) < 12 or line.startswith("//"):
                    continue
                lines.append(line)
                used += len(line) + 1
                if used >= budget:
                    break
        print(f"crates: kept {kept_files} files, {used} bytes, "
              f"{len(seen_hashes)} unique file hashes", file=sys.stderr)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n")
    print(f"wrote {len(lines)} lines to {out} ({out.stat().st_size} bytes)",
          file=sys.stderr)

    if args.tiny:
        # A handful of one-line functions, repeated, so a tiny model can
        # memorize them and prove generation + cargo check end to end.
        tiny_funcs = [
            ("add", "fn add(a: i32, b: i32) -> i32 { a + b }"),
            ("sub", "fn sub(a: i32, b: i32) -> i32 { a - b }"),
            ("mul", "fn mul(a: i32, b: i32) -> i32 { a * b }"),
            ("square", "fn square(x: i32) -> i32 { x * x }"),
            ("abs", "fn abs(x: i32) -> i32 { if x < 0 { -x } else { x } }"),
            ("is_even", "fn is_even(n: i32) -> bool { n % 2 == 0 }"),
            ("max_of", "fn max_of(a: i32, b: i32) -> i32 { if a > b { a } else { b } }"),
            ("first_char", "fn first_char(s: &str) -> Option<char> { s.chars().next() }"),
        ]
        tlines = []
        for _ in range(200):
            for name, code in tiny_funcs:
                tlines.append(f"// task: {name} {code}")
        tiny_path = out.parent / "tiny.txt"
        tiny_path.write_text("\n".join(tlines) + "\n")
        print(f"wrote {len(tlines)} lines to {tiny_path}", file=sys.stderr)


if __name__ == "__main__":
    main()
