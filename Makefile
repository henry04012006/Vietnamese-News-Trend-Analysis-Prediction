PYTHON ?= /usr/local/bin/python3.13
PYTHONPATH := src:$(PYTHONPATH)

.PHONY: help p2 p3a p4 p5 p6 p7 test

help:
	@echo "Vietnamese News Trend Analysis (Unsupervised + Time Series)"
	@echo "  make p2    - Phase 2: Raw data audit, periodic filter, coverage mask"
	@echo "  make p3a   - Phase 3 Branch A: Entity & lexical stream extraction"
	@echo "  make p4    - Phase 4: Canonical 3-level time series panels"
	@echo "  make p5    - Phase 5: Unsupervised burst detection & trend catalog"
	@echo "  make p6    - Phase 6: Trend lifecycle shape clustering"
	@echo "  make p7    - Phase 7: Unsupervised evaluation & stability backtest"
	@echo "  make test  - Run all unit and integration tests"

p2:
	PYTHONPATH=src $(PYTHON) scripts/02_build_mask_and_filter.py

p3a:
	PYTHONPATH=src $(PYTHON) scripts/03_build_branch_a_terms.py

p4:
	PYTHONPATH=src $(PYTHON) scripts/04_build_timeseries_panels.py

p5:
	PYTHONPATH=src $(PYTHON) scripts/05_detect_unsupervised_trends.py

p6:
	PYTHONPATH=src $(PYTHON) scripts/06_cluster_trend_lifecycles.py

p7:
	PYTHONPATH=src $(PYTHON) scripts/07_run_unsupervised_evaluation.py

test:
	PYTHONPATH=src $(PYTHON) -m unittest discover -s tests -v
