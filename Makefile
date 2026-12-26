PYTHON ?= python3
TLA_DIR := $(HOME)/.local/share/tla
TLA_JAR := $(TLA_DIR)/tla2tools.jar
TLA_URL := https://github.com/tlaplus/tlaplus/releases/download/v1.8.0/tla2tools.jar
TLA_SHA256 := 9b36e67cd0e1200c7c9cb7cb33ee3b23ace9df55d15e90a9a939f04a5a771ea1

.PHONY: setup-tla verify sla test all

setup-tla:
	mkdir -p "$(TLA_DIR)"
	if [ ! -f "$(TLA_JAR)" ]; then curl -fsSL -o "$(TLA_JAR)" "$(TLA_URL)"; fi
	echo "$(TLA_SHA256)  $(TLA_JAR)" | sha256sum -c -
	chmod +x scripts/tla-check

verify:
	$(PYTHON) run_portfolio_verify.py

sla:
	$(PYTHON) sla_gate.py

test:
	$(PYTHON) -m unittest discover -s tests -v

all: verify sla test
