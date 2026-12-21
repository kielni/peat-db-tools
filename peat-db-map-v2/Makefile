include local.env
export CHUNK_SIZE CLUSTER_MAX_ZOOM CLUSTER_RADIUS_PX

DBASE = peat-dbase

# Get version from peat-dbase
VERSION = $(shell sed -n 's/^Current version of the database: Version //p' \
	$(DBASE)/README.md)

# Get the stack name and region from samconfig.toml
stack_output = sam list stack-outputs --output json \
	| jq -r '.[] | select(.OutputKey == "$(1)") | .OutputValue'

.PHONY: preprocess data render api deploy local logs show-url lint test

## Data

preprocess:
	rm -rf build/cards
	uv run python -m preprocess.main $(DBASE) build

data:
	bucket=$$($(call stack_output,DataBucket)) && \
	aws s3 cp build/cores.parquet s3://$$bucket/cores.parquet && \
	aws s3 cp build/clusters.parquet s3://$$bucket/clusters.parquet && \
	aws s3 cp build/datasets.json s3://$$bucket/datasets.json && \
	aws s3 sync build/cards s3://$$bucket/cards --delete

## API

# Fill build/api/ with the page and key hashes
render:
	rm -rf build/api
	mkdir -p build/api
	cp web/index.html build/api/
	sed -e 's|__MAPTILER_API_KEY__|$(MAPTILER_API_KEY)|' \
		-e 's|__PEAT_DBASE_VERSION__|$(VERSION)|' \
		-e 's|__CHUNK_SIZE__|$(CHUNK_SIZE)|' \
		-e 's|__CLUSTER_MAX_ZOOM__|$(CLUSTER_MAX_ZOOM)|' \
		-e 's|__CLUSTER_RADIUS_PX__|$(CLUSTER_RADIUS_PX)|' \
		web/map.js > build/api/map.js
	@KEY_SECRET='$(KEY_SECRET)' uv run python -m keys.main $(DBASE)/Peat_DBase.csv build/api/key_hashes.json \
		build/keys.csv

# Build the image
api: render
	cp api/app.py api/queries.py api/Dockerfile build/api/
	uv export --frozen --only-group api --no-emit-project \
		-o build/api/requirements.txt > /dev/null
	sam build

# Create or update the stack (settings in samconfig.toml)
deploy: api
	sam deploy --image-repository \
		$(AWS_ACCOUNT_ID).dkr.ecr.$(AWS_REGION).amazonaws.com/$(ECR_REPO)

# Run at http://127.0.0.1:3000/#key=<admin key> ; read the data from build/.
# On each change in web/ or api/, watchfiles fills build/api/ again and restarts
# the server; exec makes the server the process that watchfiles stops.
local:
	DATA_URI=$(CURDIR)/build uv run watchfiles \
		"sh -c 'make render && cd build/api && exec python $(CURDIR)/api/local.py'" \
		web api

# Print the admin link: the stack's URL and the admin key from build/keys.csv
show-url:
	@echo "$$($(call stack_output,ApiUrl))#key=$$(grep '^admin,' build/keys.csv | cut -d, -f3)"

logs:
	sam logs --tail

## Checks

lint:
	uv run ruff format .
	uv run ruff check .
	npx prettier --write --log-level warn "**/*.{html,css,js}"

test:
	uv run pytest
