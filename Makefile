PY = .runtime/bin/python
.PHONY: setup verify import-kit ingest quality prepare init-key approve demo stage freeze build test browser linux audit preview live score history smoke
setup:
	uv venv --allow-existing --python 3.12 .runtime
	uv pip install --python $(PY) -r requirements.txt pytest==9.0.2 ruff tiktoken==0.14.0 pypdf==7.4.1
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

.PHONY: v3-import v3-index v3-verify v3-offline v3-estimate v3-score v3-replay v3-browser v3-preview
v3-import:
	$(PY) -m scripts.cricket import "$(if $(ZIP),$(ZIP),$(HOME)/Downloads/VERITY-Cricket-4PDFs.zip)"
v3-index:
	$(PY) -m scripts.cricket index
v3-verify:
	$(PY) -m scripts.cricket verify
v3-offline: v3-verify
	$(PY) -m scripts.v3_run offline
	$(PY) -m scripts.v3_audit
v3-estimate:
	$(PY) -m scripts.v3_run estimate
v3-score:
	$(PY) -m scripts.v3_score
v3-replay:
	$(PY) -m scripts.v3_run replay
v3-browser:
	$(PY) -m scripts.v3_samples
	cd frontend && node tests/v3.mjs
v3-preview:
	$(PY) -m scripts.dev --v3
.PHONY: v3-stage v3-linux
v3-stage:
	$(PY) -m scripts.v3_stage
v3-linux: v3-stage
	sh scripts/v3_linux.sh

.PHONY: jury-verify jury-browser
jury-verify:
	$(PY) -m scripts.jury_verify
jury-browser:
	cd frontend && V3_COMPLETE=1 node tests/v3-saved.mjs && node tests/jury.mjs

.PHONY: studio-browser
studio-browser:
	cd frontend && node tests/studio.mjs

.PHONY: motion-browser
motion-browser:
	cd frontend && node tests/motion.mjs
