PYTHON ?= python3
.DEFAULT_GOAL := help

.PHONY: help pipeline p2 p3a p3b p4 p5 p6 p7 dashboard web-dashboard test

pipeline:
	$(PYTHON) scripts/run_pipeline.py

help:
	@echo "Vietnamese News Burst Detection"
	@echo "  make pipeline - Run Phase 2 through 7 with Phase 3 gold evaluation"
	@echo "  make p2    - Phase 2: Raw data audit, periodic filter, coverage mask"
	@echo "  make p3a   - Phase 3 Branch A: Entity & lexical stream extraction"
	@echo "  make p3b   - Phase 3 Branch B: Score existing event clusters"
	@echo "  make p4    - Phase 4: Canonical 3-level time series panels"
	@echo "  make p5    - Phase 5: Unsupervised burst detection & trend catalog"
	@echo "  make p6    - Phase 6: Trend lifecycle shape clustering"
	@echo "  make p7    - Phase 7: Trend evaluation & human sample export"
	@echo "  make dashboard - Open the dashboard from existing pipeline artifacts"
	@echo "  make web-dashboard - Open the custom web dashboard on http://127.0.0.1:8501"
	@echo "  make test      - Run unit and integration tests"

p2:
	PYTHONPATH=src $(PYTHON) scripts/02_build_mask_and_filter.py

p3a:
	PYTHONPATH=src $(PYTHON) scripts/03_build_branch_a_terms.py

p3b:
	PYTHONPATH=src $(PYTHON) scripts/03_eval_branch_b.py

p4:
	PYTHONPATH=src $(PYTHON) scripts/04_build_timeseries_panels.py

p5:
	PYTHONPATH=src $(PYTHON) scripts/05_detect_unsupervised_trends.py

p6:
	PYTHONPATH=src $(PYTHON) scripts/06_cluster_trend_lifecycles.py

p7:
	PYTHONPATH=src $(PYTHON) scripts/07_run_unsupervised_evaluation.py

dashboard:
	PYTHONPATH=src $(PYTHON) -m streamlit run dashboard/app.py

web-dashboard:
	PYTHONPATH=src $(PYTHON) -m uvicorn dashboard.web_server:app --host 127.0.0.1 --port 8501

test:
	PYTHONPATH=src $(PYTHON) -m unittest discover -s tests -v
