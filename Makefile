# Everyday commands. `make help` lists them.
SHELL := /bin/bash
export CDK_DISABLE_CLI_TELEMETRY := 1
SYNTH_ACCOUNT ?= 123456789012

.PHONY: help install fmt lint typecheck test synth check audit diff deploy bootstrap api-status cost

help: ## Show this help
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

install: ## Install Python (uv) and Node (pnpm) dependencies from the lockfiles
	uv sync --frozen
	pnpm install --frozen-lockfile

fmt: ## Format and auto-fix
	uv run --frozen ruff format .
	uv run --frozen ruff check --fix .

lint: ## Lint (ruff, shellcheck)
	uv run --frozen ruff format --check .
	uv run --frozen ruff check .
	uvx --from shellcheck-py shellcheck -x -P scripts scripts/*.sh

typecheck: ## Type check (mypy strict)
	uv run --frozen mypy

test: ## Unit and CDK assertion tests
	uv run --frozen pytest

synth: ## Synthesize all stacks offline with a fake account, running cdk-nag
	cd infra && pnpm exec cdk synth --quiet -c account=$(SYNTH_ACCOUNT)

check: lint typecheck test synth ## Everything CI runs, except the audits

audit: ## Known-vulnerability scan of the locked dependencies
	uv export --frozen --no-emit-workspace --no-hashes --format requirements-txt > .audit-requirements.txt
	uvx pip-audit --strict --disable-pip --no-deps -r .audit-requirements.txt; rc=$$?; rm -f .audit-requirements.txt; exit $$rc
	pnpm audit --prod=false

diff: ## Compare with what is deployed (needs AWS credentials)
	cd infra && pnpm exec cdk diff --all

bootstrap: ## One-time AWS setup and first ops deploy (docs/runbooks/first-deploy.md)
	scripts/bootstrap.sh

deploy: ## Deploy from this machine (asks for confirmation)
	scripts/deploy.sh

api-status: ## Show the API kill switch state
	scripts/api-switch.sh status

cost: ## Month-to-date cost per service
	scripts/cost-report.sh
