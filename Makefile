# SPDX-FileCopyrightText: Copyright Logically Magic Inc. <hello@logicallymagic.com>
# SPDX-FileCopyrightText: Copyright Hamid Jahanzad <Hamid@Jahanzad.com>
# SPDX-FileCopyrightText: Copyright Contributors to the LLM8:Corpus
# SPDX-License-Identifier: Apache-2.0

# Makefile - llm8-corpus
#
# Corpus extractors for the llm8 trainer and knowledge graph. The scripts take
# explicit input/output paths; the group Makefile points kb seeds and trainer
# data directories here, while this repo stays standalone.

SHELL := /bin/bash
PYTHON ?= python3

.PHONY: help check clean

help: ## Show this help
	@echo "llm8-corpus"
	@grep -E '^[a-z-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

check: ## Syntax-check every extractor script
	@$(PYTHON) -m py_compile extractors/*.py
	@echo "extractors: syntax ok"

clean: ## Remove generated caches
	@rm -rf extractors/__pycache__
