# Everyday commands. `make help` lists them.
SHELL := /bin/bash
export CDK_DISABLE_CLI_TELEMETRY := 1
SYNTH_ACCOUNT ?= 123456789012

# The local API: STAGE=local turns on mock sign-in (POST /local/login) and DynamoDB Local.
LOCAL_API_ENV := STAGE=local LOCAL_JWT_SECRET=local-dev-only USERS_TABLE=users \
	SETTINGS_TABLE=settings FILES_TABLE=files FILES_BUCKET=local-files MOVIES_TABLE=movies RESTAURANTS_TABLE=restaurants NOTES_TABLE=notes DYNAMODB_ENDPOINT=http://127.0.0.1:8001 AWS_REGION=eu-south-2 \
	AWS_ACCESS_KEY_ID=local AWS_SECRET_ACCESS_KEY=local

.PHONY: help install dev app openapi db db-stop api make-admin tokens build fmt lint typecheck test e2e lighthouse synth check audit diff deploy publish bootstrap api-status cost

help: ## Show this help
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

install: ## Install Python (uv) and Node (pnpm) dependencies from the lockfiles
	uv sync --frozen
	pnpm install --frozen-lockfile

dev: ## Run the landing page locally on http://localhost:4321
	pnpm --filter @tiagosr/landing dev

app: ## Run the dashboard locally on http://localhost:5173 (with `make db api` for data)
	pnpm --filter @tiagosr/dashboard dev

openapi: ## Regenerate the API client types after changing backend routes
	cd backend && uv run --frozen python -m portal.openapi > ../frontend/packages/api-client/openapi.json
	pnpm --filter @tiagosr/api-client generate

db: ## Start DynamoDB Local in Docker (port 8001), for `make api`
	docker compose -f local/docker-compose.yml up -d --wait

db-stop: ## Stop DynamoDB Local (its data is in memory and goes with it)
	docker compose -f local/docker-compose.yml down

api: ## Run the API locally on http://localhost:8000 (docs at /docs); needs `make db`
	cd backend && $(LOCAL_API_ENV) uv run --frozen python -m portal.local_seed
	cd backend && $(LOCAL_API_ENV) uv run --frozen uvicorn portal.local:app --reload --port 8000

make-admin: ## Make the person with EMAIL an admin in AWS, e.g. make make-admin EMAIL=me@example.com
	scripts/make-admin.sh "$(EMAIL)"

tokens: ## Regenerate the design tokens after editing design-tokens/src/source.ts
	pnpm tokens

build: ## Build the landing page and the dashboard (dist/ in each)
	pnpm --filter @tiagosr/landing --filter @tiagosr/dashboard build

fmt: ## Format and auto-fix
	uv run --frozen ruff format .
	uv run --frozen ruff check --fix .
	pnpm format

lint: ## Lint (ruff, shellcheck, prettier, eslint)
	uv run --frozen ruff format --check .
	uv run --frozen ruff check .
	uvx --from shellcheck-py shellcheck -x -P scripts scripts/*.sh
	pnpm --filter @tiagosr/design-tokens build
	pnpm lint

typecheck: ## Type check (mypy strict, tsc, astro check)
	uv run --frozen mypy
	pnpm typecheck

test: ## Unit tests: CDK assertions, tokens and contrast, headers
	uv run --frozen pytest
	pnpm test

e2e: build ## Playwright against the built site (CSP, axe, theme). Set CHROME_PATH to use a local Chrome
	pnpm e2e

lighthouse: build ## Lighthouse CI against the built site
	pnpm --filter @tiagosr/landing lighthouse

synth: ## Synthesize all stacks offline with a fake account, running cdk-nag
	cd infra && pnpm exec cdk synth --quiet -c account=$(SYNTH_ACCOUNT)

check: lint typecheck test synth ## Lint, types, unit tests and synth (CI also runs e2e and audits)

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

publish: build ## Upload the landing page and dashboard, refresh CloudFront (needs AWS credentials)
	scripts/publish-site.sh landing
	scripts/publish-site.sh app

api-status: ## Show the API kill switch state
	scripts/api-switch.sh status

cost: ## Month-to-date cost per service
	scripts/cost-report.sh
