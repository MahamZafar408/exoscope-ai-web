PY ?= python

.PHONY: install demo-data run web web-dev frontend-build test lint format docker-build docker-run

install:
	$(PY) -m pip install -r requirements-dev.txt && $(PY) -m pip install -e .

demo-data:
	$(PY) scripts/make_demo_data.py

run:
	streamlit run app/streamlit_app.py

web:
	$(PY) run_web.py

web-dev:
	$(PY) -m uvicorn api.main:app --reload --port 8000

frontend-build:
	cd frontend && npm install && npm run build

stub:
	EXOSCOPE_MODEL_MODE=stub streamlit run app/streamlit_app.py

test:
	pytest -q

lint:
	ruff check . && ruff format --check .

format:
	ruff format . && ruff check . --fix

docker-build:
	docker build -t exoscope-ai .

docker-run:
	docker run --rm -p 7860:7860 exoscope-ai
