include local.env
# preprocess.py reads these settings from the environment
export CHUNK_SIZE CLUSTER_MAX_ZOOM CLUSTER_RADIUS_PX

DBASE = peat-dbase

# The release's README names its version
VERSION = $(shell sed -n 's/^Current version of the database: Version //p' \
	$(DBASE)/README.md)

.PHONY: preprocess render api lint test

## Data

# Remove old card chunks first so none from a larger run remain
preprocess:
	rm -rf build/cards
	uv run python scripts/preprocess.py $(DBASE) build

## Site

# Write index.html and map.js (with the MapTiler key, the release version
# and settings filled in) into build/, beside the card chunks and
# datasets.json. Serve the page with `npx http-server build -p 8080 -c-1`.
render:
	cp web/index.html build/index.html
	sed -e 's|__MAPTILER_API_KEY__|$(MAPTILER_API_KEY)|' \
		-e 's|__PEAT_DBASE_VERSION__|$(VERSION)|' \
		-e 's|__CHUNK_SIZE__|$(CHUNK_SIZE)|' \
		-e 's|__CLUSTER_MAX_ZOOM__|$(CLUSTER_MAX_ZOOM)|' \
		-e 's|__CLUSTER_RADIUS_PX__|$(CLUSTER_RADIUS_PX)|' \
		web/map.js > build/map.js

# Development API on port 8000, reloaded on save
api:
	uv run fastapi dev dev_api.py

## Checks

lint:
	uv run ruff format .
	uv run ruff check .
	npx prettier --write --log-level warn "**/*.{html,css,js}"

test:
	uv run pytest
