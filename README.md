# llm8-corpus

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)

Corpus extractors for the llm8 trainer and knowledge graph. The trainer
accepts any plain-text corpus; the bundled extractors target Rust source
code as the concrete demonstration.

## 1. Scripts

| Script | Output | Purpose |
|---|---|---|
| `extractors/rust_corpus.py` | `data/*.txt` | Curated Rust samples plus optional local cargo-registry harvest |
| `extractors/smoke_corpus.py` | `data/smoke.txt` | Smoke corpus from `llm8-kb` seed YAML bodies |
| `extractors/error_index.py` | `seeds/error_codes.yaml` | rustc error-code pitfalls from the local compiler |
| `extractors/image_corpus.py` | `data/vision.dat` | Vision demo: six synthetic shapes or PGM/PPM pairs with captions |

## 2. Commands

All scripts take explicit paths, so the repo is standalone and the group
Makefile can point outputs at the consumer repos.

```sh
make check                                    # syntax-check extractors
python3 extractors/rust_corpus.py --out /tmp/rust.txt --reps 40
python3 extractors/rust_corpus.py --out /tmp/rust.txt --crates \
        --max-bytes 200000000 --tiny
python3 extractors/smoke_corpus.py ../llm8-kb/seeds/nodes.yaml /tmp/smoke.txt 30
python3 extractors/error_index.py --out ../llm8-kb/seeds/error_codes.yaml
python3 extractors/image_corpus.py --out /tmp/vision.dat
python3 extractors/image_corpus.py --out /tmp/vision.dat --images ./my_images
```

`image_corpus.py` writes length-delimited records (magic `LLM8VIS1`, geometry,
caption bytes, little-endian f32 pixels) so binary pixels never pass through a
UTF-8 text path; the format is `design/llm8-vision-design.md` §4.4. With no
`--images` it emits the deterministic six-shape demo; with `--images` it
pairs each `.pgm`/`.ppm` with a `.txt` caption of the same stem.

`--workspace` adds `.rs` files from this repository to the output.
The crates harvest keeps one version per crate, content-hash deduplicates,
and filters out auto-generated binding crates by name and by path.

---

**Architecture & Design:** llm8 and its underlying concepts were designed by
[Hamid Jahanzad](https://www.linkedin.com/in/hamidjahanzad/).
