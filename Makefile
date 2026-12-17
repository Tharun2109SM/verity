PY = .runtime/bin/python
.PHONY: setup verify import-kit ingest quality prepare init-key approve demo stage freeze build test browser linux audit preview live score history smoke
setup:
	uv venv --allow-existing --python 3.12 .runtime
	uv pip install --python $(PY) -r requirements.txt pytest==9.0.2 ruff
	npm --prefix frontend ci --no-audit --no-fund
	npm --prefix admin ci --no-audit --no-fund
	sh scripts/model.sh
import-kit:
	$(PY) -m scripts.v2 "$(KIT)"
verify:
	$(PY) -m scripts.verify "$(if $(INPUTS),$(INPUTS),data/sources)"
	sh scripts/model.sh
ingest:
	$(PY) -m backend.ingest
quality:
	$(PY) -m scripts.quality
prepare:
	$(PY) -m scripts.prepare
init-key:
	$(PY) -m scripts.approve init
approve:
	$(PY) -m scripts.approve approve --version "$(VERSION)"
demo:
	$(PY) -m scripts.approve demo
stage:
	$(PY) -m scripts.stage
freeze:
	$(PY) -m scripts.stage --new-run
build:
	npm --prefix frontend run build
test: stage
	.runtime/bin/ruff check backend scripts tests
	$(PY) -m pytest -q
	npm --prefix frontend run check
	node admin/prepare.mjs --check
browser:
	npm --prefix frontend test
linux: stage
	sh scripts/linux.sh
	sh scripts/web-linux.sh
audit:
	$(PY) -m scripts.audit
	$(PY) -m scripts.coverage
preview:
	$(PY) -m scripts.dev
live:
	$(PY) -m scripts.dev --live
score:
	sh scripts/score.sh
history:
	$(PY) -m scripts.check_history
smoke:
	$(PY) -m scripts.cloud_smoke
