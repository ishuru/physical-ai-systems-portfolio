.PHONY: verify sla test all

verify:
	python3 run_portfolio_verify.py

sla:
	python3 sla_gate.py

test:
	python3 -m unittest discover -s tests -v

all: verify sla test
