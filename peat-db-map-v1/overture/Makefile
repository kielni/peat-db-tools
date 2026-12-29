# Overture features: download, select and map buildings, roads, railways and
# water (lint/test live in ../Makefile). Settings come from local.env (see
# local.env.example).
include local.env

export AWS_DEFAULT_REGION = $(AWS_REGION)

# Pre-built clusters cover zooms CLUSTER_FIRST_ZOOM up to SWITCH_ZOOM - 1; from
# SWITCH_ZOOM up, the map reads points from points.fgb and clusters them
# itself. Both kinds of cluster use the same radius, so they look alike on
# either side of the switch. map.js gets these values from `make render`.
CLUSTER_FIRST_ZOOM = 7
SWITCH_ZOOM = 11
CLUSTER_RADIUS_PIXELS = 50

.PHONY: download features points geojson map-points clusters csv render deploy

## Data

# Download each Overture type inside BOUNDING_BOX as GeoParquet; the
# overturemaps tool reads the latest release.
download:
	mkdir -p data
	uv run overturemaps download --bbox=$(BOUNDING_BOX) -f geoparquet \
		--type=building -o data/building.parquet
	uv run overturemaps download --bbox=$(BOUNDING_BOX) -f geoparquet \
		--type=segment -o data/segment.parquet
	uv run overturemaps download --bbox=$(BOUNDING_BOX) -f geoparquet \
		--type=water -o data/water.parquet

# Select buildings, roads, railways and water from the downloads and combine
# them into data/features.parquet.
features:
	uv run python scripts/features.py data

# One or more points per feature, inside BOUNDING_BOX, in data/points.parquet.
points:
	uv run python scripts/points.py data --bounding-box $(BOUNDING_BOX)

# All points as GeoJSON for the map, in data/points.geojson.
geojson:
	uv run python scripts/points_geojson.py data

# Points with the map's properties as FlatGeobuf, in data/points.fgb.
map-points:
	uv run python scripts/map_points.py data

# Clusters for each category below SWITCH_ZOOM, in data/clusters.json.
# prebuilt_clusters.py imports the cluster code from ../shared/clustering.py.
clusters:
	PYTHONPATH=../shared uv run python scripts/prebuilt_clusters.py data \
		--first-zoom $(CLUSTER_FIRST_ZOOM) --switch-zoom $(SWITCH_ZOOM) \
		--radius-pixels $(CLUSTER_RADIUS_PIXELS)

# Every point as a CSV row, in data/points.csv.
csv:
	uv run python scripts/points_csv.py data

## Site

# Assemble site/ for local review: the page, its style, map.js with the
# MapTiler key, bounding box and cluster settings filled in, points.fgb and
# clusters.json.
# View it: from site, run `npx http-server -p 8080 -c-1`
render:
	mkdir -p site
	cp web/index.html web/style.css site/
	sed -e 's|__MAPTILER_API_KEY__|$(MAPTILER_API_KEY)|' \
		-e 's|__BOUNDING_BOX__|$(BOUNDING_BOX)|' \
		-e 's|__CLUSTER_FIRST_ZOOM__|$(CLUSTER_FIRST_ZOOM)|' \
		-e 's|__SWITCH_ZOOM__|$(SWITCH_ZOOM)|' \
		-e 's|__CLUSTER_RADIUS_PIXELS__|$(CLUSTER_RADIUS_PIXELS)|' \
		web/map.js > site/map.js
	cp data/points.fgb data/clusters.json site/

# Upload site/ to the overture/ folder of SITE_BUCKET.
# S3 does not compress on the fly, so upload/ holds site/ with clusters.json
# gzipped under the same name, served with Content-Encoding: gzip.
# points.fgb stays uncompressed so range requests work.
# --delete removes overture files a rebuild no longer makes; it reaches only
# files under overture/, never peat-db-map-v1's.
deploy: render
	rm -rf upload && mkdir -p upload
	rsync -a site/ upload/
	gzip -9 -n -c site/clusters.json > upload/clusters.json
	aws s3 sync upload s3://$(SITE_BUCKET)/overture --delete \
		--exclude '*' --include '*.json' \
		--content-type application/json --content-encoding gzip
	aws s3 sync upload s3://$(SITE_BUCKET)/overture --delete \
		--exclude '*' --include '*.fgb' \
		--content-type application/octet-stream
	aws s3 cp upload/index.html s3://$(SITE_BUCKET)/overture/index.html \
		--content-type text/html --cache-control no-cache
	aws s3 cp upload/map.js s3://$(SITE_BUCKET)/overture/map.js \
		--content-type text/javascript --cache-control no-cache
	aws s3 cp upload/style.css s3://$(SITE_BUCKET)/overture/style.css \
		--content-type text/css --cache-control no-cache
	@echo "Deployed to $(SITE_URL)/overture/index.html"
