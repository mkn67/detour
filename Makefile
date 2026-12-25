PYTHON ?= .venv/bin/python

.PHONY: help test verify verify-artifact verify-alt wp-as4 wp-as2 wp-ae2 wp-ae1-ae3 wp-as1 market-all clean

help:
	@echo "DETOUR Market & Academic Verification Targets:"
	@echo "  make test                - Run all unit tests (stable_topk, analytics, market_layer, Ch.3, Alt Paper V9)"
	@echo "  make verify              - Run full repository verification (scripts/verify_all.py)"
	@echo "  make verify-artifact     - Run artifact-evaluation verification (scripts/verify_all.py --artifact)"
	@echo "  make verify-alt          - Run Alt Paper V9 theory audits (B1-B3) and manuscript verification"
	@echo "  make wp-as4       - Run stable_topk SLA latency & timeout-fallback benchmark"
	@echo "  make wp-as2       - Run matched-churn Economic Sensitivity analysis (HVFHV + Yellow)"
	@echo "  make wp-ae2       - Run DuckDB vs Spark cost-aware benchmark comparison"
	@echo "  make wp-ae1-ae3   - Build Star Schema marts, data quality checks, and 9-month CRZ analytics"
	@echo "  make wp-as1       - Run R0 intraday ML offline replay vs R8 comparison"
	@echo "  make market-all   - Run all market-layer experiments and checks"

test:
	$(PYTHON) -m unittest discover -s stable_topk/tests -p 'test_*.py' -v
	$(PYTHON) -m unittest discover -s analytics/tests -p 'test_*.py' -v
	$(PYTHON) -m unittest discover -s scripts/market_layer -p 'test_*.py' -v
	$(PYTHON) -m unittest discover -s scripts/chapter_03 -p 'test_*.py' -v
	OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 $(PYTHON) -m unittest discover -s scripts/chapter_05/alternative_paper/verification -p 'test_*.py' -v

verify:
	OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 $(PYTHON) scripts/verify_all.py

verify-artifact:
	OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 $(PYTHON) scripts/verify_all.py --artifact

verify-alt:
	OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 $(PYTHON) scripts/chapter_05/alternative_paper/verification/verify_b1_exact_matching.py
	OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 $(PYTHON) scripts/chapter_05/alternative_paper/verification/verify_b2_subdeterminants.py
	OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 $(PYTHON) scripts/chapter_05/alternative_paper/verification/verify_b3_tightness.py
	OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 $(PYTHON) scripts/chapter_05/alternative_paper/verification/verify_manuscript.py

wp-as4:
	PYTHONPATH=. $(PYTHON) -m stable_topk.benchmark_sla --output data/market_layer/wp_as4_serving_sla

wp-as2:
	PYTHONPATH=. $(PYTHON) scripts/market_layer/run_wp_as2_economic_sensitivity.py --output data/market_layer/wp_as2_economic_sensitivity

wp-ae2:
	PYTHONPATH=. $(PYTHON) scripts/market_layer/run_wp_ae2_duckdb_vs_spark.py --output data/market_layer/wp_ae2_duckdb_vs_spark

wp-ae1-ae3:
	PYTHONPATH=. $(PYTHON) -m analytics.run_pipeline --output data/market_layer/wp_ae1_ae3_analytics

wp-as1:
	PYTHONPATH=. $(PYTHON) scripts/market_layer/run_wp_as1_intraday_r0_replay.py --output data/market_layer/wp_as1_intraday_r0_replay

market-all: wp-as4 wp-as2 wp-ae2 wp-ae1-ae3 wp-as1

clean:
	find . -type d -name '__pycache__' -exec rm -rf {} +
