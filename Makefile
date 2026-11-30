.PHONY: install install-backend install-frontend build run run-mock test test-frontend eval package clean

PYTHON ?= python
NPM ?= npm

install: install-backend install-frontend

install-backend:
	$(PYTHON) -m pip install -r requirements.txt

install-frontend:
	cd frontend && $(NPM) install

build: install-frontend
	cd frontend && $(NPM) run build

run: install-backend build
	$(PYTHON) -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000

run-mock: install-backend build
	MOCK_LLM=1 $(PYTHON) -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000

test: install-backend
	$(PYTHON) -m pytest backend/tests -q

test-frontend: install-frontend
	cd frontend && $(NPM) test

eval: install-backend
	$(PYTHON) eval/run_eval.py

package: install build test test-frontend eval
	$(PYTHON) scripts/make_zip.py

clean:
	$(PYTHON) -c "import shutil, pathlib; [shutil.rmtree(p, ignore_errors=True) for p in [pathlib.Path('frontend/dist'), pathlib.Path('.pytest_cache')]]"
