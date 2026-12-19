// Filled in by `make render` from local.env and the Makefile.
const MAPTILER_KEY = "__MAPTILER_API_KEY__";
const BOUNDING_BOX = [__BOUNDING_BOX__]; // west, south, east, north
// Pre-built clusters (clusters.json) cover CLUSTER_FIRST_ZOOM up to
// SWITCH_ZOOM - 1. From SWITCH_ZOOM up, the map reads the points in view from
// points.fgb and clusters them itself, with the same radius.
const CLUSTER_FIRST_ZOOM = __CLUSTER_FIRST_ZOOM__;
const SWITCH_ZOOM = __SWITCH_ZOOM__;
const CLUSTER_RADIUS_PIXELS = __CLUSTER_RADIUS_PIXELS__;

// Okabe–Ito colors, distinguishable with common color vision deficiencies.
const CATEGORY_COLORS = {
  building: "#E69F00",
  road: "#F0E442",
  rail: "#CC79A7",
  water: "#56B4E9",
};
const CATEGORIES = Object.keys(CATEGORY_COLORS);

// Layer ids for each category, so the legend can turn a category off.
const categoryLayers = Object.fromEntries(CATEGORIES.map((category) => [category, []]));
let pointsRequest = 0; // id of the latest points.fgb query

maptilersdk.config.apiKey = MAPTILER_KEY;

// Optional ?lat=y&lng=x in the page URL opens the map zoomed in on that point;
// otherwise it opens on the bounding box.
function startView() {
  const params = new URLSearchParams(window.location.search);
  const lat = parseFloat(params.get("lat"));
  const lng = parseFloat(params.get("lng"));
  if (Math.abs(lat) <= 90 && Math.abs(lng) <= 180) {
    return { center: [lng, lat], zoom: 18 }; // the zoom peat-db-map-v1 opens at
  }
  const [west, south, east, north] = BOUNDING_BOX;
  return {
    bounds: [
      [west, south],
      [east, north],
    ],
  };
}

const map = new maptilersdk.Map({
  container: "map",
  style: maptilersdk.MapStyle.SATELLITE,
  // The pre-built clusters are built in Web Mercator; keep the map in it too.
  projection: "mercator",
  ...startView(),
});

function collection(features) {
  return { type: "FeatureCollection", features };
}

// Count label that matches the browser clusters' point_count_abbreviated:
// 1234 -> "1.2k", 12345 -> "12k".
function countLabel(count) {
  return [
    "case",
    [">=", count, 10000],
    ["concat", ["to-string", ["round", ["/", count, 1000]]], "k"],
    [">=", count, 1000],
    ["concat", ["to-string", ["/", ["round", ["/", count, 100]], 10]], "k"],
    ["to-string", count],
  ];
}

// Cluster circles, count labels and single points for one category from one
// source. `count` reads a cluster's point count; `clusterFilter` and
// `pointFilter` pick out clusters and single points; `zoomRange` sets the
// zooms the layers show at. Returns the cluster layer's id.
function addCategoryLayers({
  id,
  source,
  category,
  count,
  clusterFilter,
  pointFilter,
  zoomRange,
}) {
  const color = CATEGORY_COLORS[category];
  map.addLayer({
    id: `${id}-cluster`,
    type: "circle",
    source,
    filter: clusterFilter,
    ...zoomRange,
    paint: {
      "circle-color": color,
      "circle-radius": ["step", count, 10, 100, 14, 1000, 18],
      "circle-stroke-color": "#ffffff",
      "circle-stroke-width": 2,
    },
  });
  map.addLayer({
    id: `${id}-count`,
    type: "symbol",
    source,
    filter: clusterFilter,
    ...zoomRange,
    layout: {
      "text-field": countLabel(count),
      "text-font": ["Noto Sans Bold"], // a font the MapTiler style serves
      "text-size": 12,
      "text-allow-overlap": true,
    },
    paint: { "text-color": "#000000" },
  });
  map.addLayer({
    id: `${id}-point`,
    type: "circle",
    source,
    filter: pointFilter,
    ...zoomRange,
    paint: {
      "circle-color": color,
      "circle-radius": 5,
      "circle-stroke-color": "#ffffff",
      "circle-stroke-width": 1,
    },
  });
  categoryLayers[category].push(`${id}-cluster`, `${id}-count`, `${id}-point`);
  return `${id}-cluster`;
}

// One layer set per category and pre-built zoom, each shown only at its zoom.
function addPrebuiltLayers(category) {
  for (let zoom = CLUSTER_FIRST_ZOOM; zoom < SWITCH_ZOOM; zoom++) {
    const atZoom = [
      "all",
      ["==", ["get", "category"], category],
      ["==", ["get", "zoom"], zoom],
    ];
    const clusterLayer = addCategoryLayers({
      id: `prebuilt-${category}-${zoom}`,
      source: "prebuilt",
      category,
      count: ["get", "count"],
      clusterFilter: ["all", atZoom, [">", ["get", "count"], 1]],
      pointFilter: ["all", atZoom, ["==", ["get", "count"], 1]],
      zoomRange: { minzoom: zoom, maxzoom: zoom + 1 },
    });
    map.on("click", clusterLayer, (event) => zoomToPrebuilt(event.features[0]));
  }
}

// One clustered source per category, so turning a category off removes it
// from the clusters too, not only from the single points.
function addBrowserLayers(category) {
  const source = `points-${category}`;
  map.addSource(source, {
    type: "geojson",
    data: collection([]),
    cluster: true,
    clusterRadius: CLUSTER_RADIUS_PIXELS,
  });
  const clusterLayer = addCategoryLayers({
    id: source,
    source,
    category,
    count: ["get", "point_count"],
    clusterFilter: ["has", "point_count"],
    pointFilter: ["!", ["has", "point_count"]],
    zoomRange: { minzoom: SWITCH_ZOOM },
  });
  map.on("click", clusterLayer, (event) => zoomToCluster(source, event.features[0]));
}

// Load the points in view from points.fgb at the switch zoom and above. Given
// a rectangle, flatgeobuf reads only its part of the file, with range requests.
async function loadPointsInView() {
  if (map.getZoom() < SWITCH_ZOOM) return;
  const request = ++pointsRequest;
  const bounds = map.getBounds();
  const rect = {
    minX: bounds.getWest(),
    minY: bounds.getSouth(),
    maxX: bounds.getEast(),
    maxY: bounds.getNorth(),
  };
  const byCategory = Object.fromEntries(CATEGORIES.map((category) => [category, []]));
  try {
    for await (const feature of flatgeobuf.deserialize("points.fgb", rect)) {
      if (request !== pointsRequest) return; // a later move replaced this one
      byCategory[feature.properties.category].push(feature);
    }
  } catch (error) {
    console.error("Could not load points", error);
    return;
  }
  for (const category of CATEGORIES) {
    map.getSource(`points-${category}`).setData(collection(byCategory[category]));
  }
}

// Fit the map to the bounds a pre-built cluster stores for its points.
function zoomToPrebuilt(cluster) {
  const { west, south, east, north } = cluster.properties;
  map.fitBounds(
    [
      [west, south],
      [east, north],
    ],
    { padding: CLUSTER_RADIUS_PIXELS },
  );
}

// Fit the map to the bounds of every point in a browser cluster.
async function zoomToCluster(source, cluster) {
  const { cluster_id, point_count } = cluster.properties;
  // Ask for every point in the cluster (the default limit is 10).
  const leaves = await map.getSource(source).getClusterLeaves(cluster_id, point_count);
  const bounds = new maptilersdk.LngLatBounds();
  for (const leaf of leaves) bounds.extend(leaf.geometry.coordinates);
  map.fitBounds(bounds, { padding: CLUSTER_RADIUS_PIXELS });
}

function setCategoryVisible(category, visible) {
  for (const layer of categoryLayers[category]) {
    map.setLayoutProperty(layer, "visibility", visible ? "visible" : "none");
  }
}

// The legend doubles as the filter: one checkbox per category.
function buildLegend() {
  const legend = document.getElementById("legend");
  legend.replaceChildren();
  for (const category of CATEGORIES) {
    const label = document.createElement("label");
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.checked = true;
    checkbox.addEventListener("change", () =>
      setCategoryVisible(category, checkbox.checked),
    );
    const swatch = document.createElement("span");
    swatch.className = "swatch";
    swatch.style.background = CATEGORY_COLORS[category];
    label.append(checkbox, swatch, category);
    legend.append(label);
  }
}

map.on("load", () => {
  map.addSource("prebuilt", { type: "geojson", data: "clusters.json" });
  for (const category of CATEGORIES) {
    addPrebuiltLayers(category);
    addBrowserLayers(category);
  }
  buildLegend();
  loadPointsInView();
});

map.on("moveend", loadPointsInView);
