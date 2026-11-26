# Point d’entrée unique ; les commandes utilisent toujours le Python du dépôt.
PYTHON := .venv/bin/python
.PHONY: help install doctor lint format format-check types types-all test coverage security audit validate handoff
help:
	@printf '%s\n' 'install | doctor | lint | format | format-check | types | types-all | test | coverage | security | audit | validate | handoff | up | up-opcua | down | status | demo | validate-delivery | benchmark | diagnostic-demo | portal | serve | validate-portal | validate-release'
install:
	bash scripts/bootstrap.sh
doctor:
	bash scripts/doctor.sh
lint:
	$(PYTHON) -m ruff check src tests scripts/validate_quality.py scripts/validate_agentic.py scripts/lab_compose.py scripts/validate_delivery.py scripts/validate_portal.py scripts/validate_release.py scripts/export_handoff.py
format:
	$(PYTHON) -m ruff format src tests scripts/validate_quality.py scripts/validate_agentic.py scripts/lab_compose.py scripts/validate_delivery.py scripts/validate_portal.py scripts/validate_release.py scripts/export_handoff.py
format-check:
	$(PYTHON) -m ruff format --check src tests scripts/validate_quality.py scripts/validate_agentic.py scripts/lab_compose.py scripts/validate_delivery.py scripts/validate_portal.py scripts/validate_release.py scripts/export_handoff.py
types:
	$(PYTHON) -m mypy src/industrial_edge_lab/common/config.py src/industrial_edge_lab/common/logging_setup.py
types-all:
	$(PYTHON) -m mypy src
test:
	LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false $(PYTHON) -m pytest
coverage:
	LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false $(PYTHON) -m pytest --cov=industrial_edge_lab --cov-report=term-missing --cov-report=json:reports/R02/coverage.json
security:
	$(PYTHON) -m bandit -r src -ll -ii
audit:
	$(PYTHON) -m pip_audit
validate:
	$(PYTHON) scripts/validate_quality.py
handoff:
	$(PYTHON) scripts/export_handoff.py

.PHONY: benchmark diagnostic-demo validate-agentic
benchmark:
	LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false $(PYTHON) -m industrial_edge_lab.agentic.demo --benchmark
diagnostic-demo:
	LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false $(PYTHON) -m industrial_edge_lab.agentic.demo
validate-agentic:
	$(PYTHON) scripts/validate_agentic.py

# Pilotage de la plateforme et recette isolée.
.PHONY: up up-opcua down status demo validate-delivery
up:
	$(PYTHON) scripts/lab_compose.py up --profile mqtt
up-opcua:
	$(PYTHON) scripts/lab_compose.py up --profile opcua
down:
	$(PYTHON) scripts/lab_compose.py down
status:
	$(PYTHON) scripts/lab_compose.py status
demo:
	$(PYTHON) scripts/lab_compose.py demo
validate-delivery:
	$(PYTHON) scripts/validate_delivery.py

# Le serveur local n’expose que les fichiers statiques publics.
.PHONY: portal serve validate-portal
portal:
	$(PYTHON) scripts/validate_portal.py --static-only
serve:
	$(PYTHON) -m http.server 8080 --bind 127.0.0.1 --directory portal
validate-portal:
	$(PYTHON) scripts/validate_portal.py

.PHONY: validate-release
validate-release:
	$(PYTHON) scripts/validate_release.py
