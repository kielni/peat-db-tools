// Filled in by `make render` from local.env and the release README.
const MAPTILER_KEY = "__MAPTILER_API_KEY__";
const PEAT_DBASE_VERSION = "__PEAT_DBASE_VERSION__";
const CHUNK_SIZE = __CHUNK_SIZE__;
const CLUSTER_MAX_ZOOM = __CLUSTER_MAX_ZOOM__;
const CLUSTER_RADIUS_PX = __CLUSTER_RADIUS_PX__;

// The personal link ends in #key=…; browsers never send the fragment to a
// server, so the page sends the key in an Authorization header.
const KEY = new URLSearchParams(window.location.hash.slice(1)).get("key");
// Client-side clusters stay on up to the map's maximum zoom, so cores at
// identical coordinates remain one cluster.
const MAX_ZOOM = 18;

// Okabe–Ito colors, distinguishable with common color vision deficiencies.
const LOCATION_COLOR = "#CC79A7"; // several cores at the same coordinates
const PEAT_COLOR = "#14B8A6"; // teal
const NON_PEAT_COLOR = "#E0A100"; // mustard; depth_cm 0: the survey found no peat
const ERROR_COLOR = "#E41A1C"; // flagged_from_investigation
const CROSS_COLOR = "#D7191C"; // card cross before a false flag

// Legend rows, in display order: [marker color, description].
const LEGEND = [
  [PEAT_COLOR, "Peat"],
  [NON_PEAT_COLOR, "No peat"],
  [ERROR_COLOR, "Flagged from Investigation"],
  [LOCATION_COLOR, "Several cores at one location"],
];

// Card fields after the coordinates, in display order: [row key, label].
const CARD_FIELDS = [
  ["depth_cm", "Peat depth (cm)"],
  ["sample_date", "Sample date"],
  ["site_condition_class", "Site condition"],
  ["site_condition_disturbance_type", "Disturbance type"],
  ["notes_for_coordinates", "Coordinate notes"],
];
// sample_duplication_flag meanings, verbatim from the release's
// DATA_DICTIONARY.md.
const SAMPLE_DUPLICATION_FLAGS = {
  1: "Sample obtained from a primary field study confirmed in/by the original publication/owner. No further duplicate assessment performed.",
  2: "Sample not obtained from a confirmed primary field study and not detected as a possible duplicate.",
  3: "Sample found to be the first instance of an exact duplicate.",
  4: "Sample found to be the first instance of a rounded duplicate.",
  5: "Sample found to be a redundant instance of a rounded duplicate, but we have low confidence that this is a true duplicate.",
  6: "Sample found to be a redundant instance of an exact duplicate.",
  7: "Sample found to be a redundant instance of a rounded duplicate and we have high confidence that this is a true duplicate.",
  8: "Sample not obtained from a confirmed primary field study and found to potentially be the duplicate of another measurement within the same source dataset.",
  9: "Sample found to be a redundant instance of an exact or highly confident duplicate, but contains additional information not present in the corresponding duplicate record (e.g., complementary measurements, metadata, or site attributes). Users should review both records before removing duplicates, as deleting either record may result in the loss of unique information.",
};
// investigation_notes codes: "Short description: Long description",
// verbatim from the release's DATA_DICTIONARY.md.
const INVESTIGATION_NOTES = {
  1: "Evergreen Needleleaf Forests: Dominated by evergreen conifer trees (canopy >2 m). Tree cover >60%.",
  2: "Evergreen Broadleaf Forests: Dominated by evergreen broadleaf/palmate trees (canopy >2 m). Tree cover >60%.",
  3: "Deciduous Needleleaf Forests: Dominated by deciduous needleleaf (larch) trees (canopy >2 m). Tree cover >60%.",
  4: "Deciduous Broadleaf Forests: Dominated by deciduous broadleaf trees (canopy >2 m). Tree cover >60%.",
  5: "Mixed Forests: No single type dominates (40–60% each of deciduous and evergreen). Tree cover >60%.",
  6: "Closed Shrublands: Woody perennials (1–2 m) >60% cover.",
  7: "Open Shrublands: Woody perennials (1–2 m) 10–60% cover.",
  8: "Woody Savannas: Tree cover 30–60% (canopy >2 m).",
  9: "Savannas: Tree cover 10–30% (canopy >2 m).",
  10: "Grasslands: Dominated by herbaceous annuals (<2 m).",
  11: "Permanent Wetlands: Permanently inundated lands with 30–60% water cover and >10% vegetated cover.",
  12: "Croplands: ≥60% of area is cultivated cropland.",
  13: "Urban and Built-up Lands: ≥30% impervious surface (buildings, asphalt, vehicles).",
  14: "Cropland/Natural Vegetation Mosaics: Mosaics of small-scale cultivation (40–60%) with natural vegetation.",
  15: "Permanent Snow and Ice: ≥60% of area covered by snow/ice for ≥10 months/year.",
  16: "Barren: ≥60% non-vegetated (sand, rock, soil) with <10% vegetation.",
  17: "Water Bodies: ≥60% of area covered by permanent water bodies.",
  "17_0": "Water (unspecified): In water; no approximate distance to shore given.",
  "17_1": "Water 0–0.5 km: Distance to shore: 0–0.5 km.",
  "17_2": "Water 0.5–1 km: Distance to shore: 0.5–1 km.",
  "17_3": "Water 1–3 km: Distance to shore: 1–3 km.",
  "17_4": "Water 3–5 km: Distance to shore: 3–5 km.",
  "17_5": "Water 5–10 km: Distance to shore: 5–10 km.",
  "17_6": "Water 10–20 km: Distance to shore: 10–20 km.",
  "17_7": "Water 20–50 km: Distance to shore: 20–50 km.",
  "17_8": "Water 50–100 km: Distance to shore: 50–100 km.",
  "17_9": "Water 100–500 km: Distance to shore: 100–500 km.",
  "17_10": "Water >500 km: Distance to shore: >500 km.",
  "18_1":
    "Confirmed saline environment – unspecified habitat: The original data source (e.g., publication, metadata, or author communication) explicitly indicates that the core was collected from a saline environment, but the specific habitat is unknown or unspecified.",
  "18_1_1":
    "Confirmed saline environment – mangrove: The original data source explicitly indicates that the core was collected from a mangrove environment.",
  "18_1_2":
    "Confirmed saline environment – salt marsh: The original data source explicitly indicates that the core was collected from a salt marsh environment.",
  "18_1_3":
    "Confirmed saline environment – brackish marsh: The original data source explicitly indicates that the core was collected from a brackish marsh environment.",
  "18_1_4":
    "Confirmed saline environment – other habitat: The original data source explicitly indicates that the core was collected from a saline environment other than the habitats listed above.",
  "18_2":
    "Suspected saline environment – unspecified habitat: The core is located in close proximity to a site from the Coastal Carbon Atlas database or another known saline/coastal sampling effort, suggesting that the core may originate from a saline environment, but the specific habitat is unknown or unspecified.",
  "18_2_1":
    "Suspected saline environment – mangrove: The core is located in close proximity to a known mangrove sampling site, suggesting that the core may originate from a mangrove environment.",
  "18_2_2":
    "Suspected saline environment – salt marsh: The core is located in close proximity to a known salt marsh sampling site, suggesting that the core may originate from a salt marsh environment.",
  "18_2_3":
    "Suspected saline environment – brackish marsh: The core is located in close proximity to a known brackish marsh sampling site, suggesting that the core may originate from a brackish marsh environment.",
  "18_2_4":
    "Suspected saline environment – other habitat: The core is located in close proximity to a known saline sampling site associated with a habitat other than those listed above.",
};
const keyMessage = document.getElementById("key-message");
const card = document.getElementById("card");
const cardTitle = document.getElementById("card-title");
const cardFields = document.getElementById("card-fields");
const cardFlags = document.getElementById("card-flags");
const cardLoading = document.getElementById("card-loading");
const pager = document.getElementById("card-pager");
const pagerLabel = document.getElementById("pager-label");
const pagerPrev = document.getElementById("pager-prev");
const pagerNext = document.getElementById("pager-next");

const chunks = new Map(); // chunk number -> Promise of card rows
const clusterZooms = new Map(); // zoom -> Promise of prebuilt clusters
let datasets = null; // Promise of the original_dataset names, fetched on first click
let viewRequest = 0; // id of the latest API request for the view
let clustersZoom = null; // zoom of the prebuilt clusters on the map
let cardRequest = 0; // id of the latest card shown
// Group of cores the pager steps through: their core_ids, the page shown
// (0 is the summary, 1 to coreIds.length are the cores), and a function that
// shows the summary. A group is a location, or a cluster too dense to split.
let group = null;
// Donut markers by source and cluster, and those on the map now.
const donuts = new Map();
let donutsOnScreen = new Map();

function collection(features) {
  return { type: "FeatureCollection", features };
}

// Fetch an API path on the page's own origin, with the key. Without a key,
// or when the API refuses it, show the message asking for the personal link.
async function fetchJson(path) {
  if (!KEY) {
    keyMessage.hidden = false;
    throw new Error("The link has no key");
  }
  const response = await fetch(path, {
    headers: { Authorization: `Bearer ${KEY}` },
  });
  if (response.status === 403) keyMessage.hidden = false;
  if (!response.ok) throw new Error(`${path}: HTTP ${response.status}`);
  return response.json();
}

// Count label that matches the client-side clusters' point_count_abbreviated:
// 1234 -> "1.2k", 12345 -> "12k".
function countLabel(count) {
  if (count >= 10000) return `${Math.round(count / 1000)}k`;
  if (count >= 1000) return `${Math.round(count / 100) / 10}k`;
  return String(count);
}

// The largest donut, about 48 px across, fits within CLUSTER_RADIUS_PX.
// clusterRadiusPx and clusterRadius give the same sizes.
function clusterRadiusPx(count) {
  if (count >= 1000) return 22;
  if (count >= 100) return 19;
  if (count >= 10) return 16;
  return 13;
}

function clusterRadius(count) {
  return ["step", count, 13, 10, 16, 100, 19, 1000, 22];
}

// A donut whose ring shows the peat (teal) and non-peat (mustard) shares of
// a cluster, around a white center with the core count, following
// MapLibre's HTML clusters example.
function donutElement(count, peatCount) {
  const r = clusterRadiusPx(count);
  const ring = 4;
  const ringRadius = r - ring / 2;
  const circumference = 2 * Math.PI * ringRadius;
  const peatLength = (peatCount / count) * circumference;
  const size = 2 * (r + 2);
  const element = document.createElement("div");
  element.className = "donut";
  element.innerHTML = `
    <svg width="${size}" height="${size}" viewBox="${-r - 2} ${-r - 2} ${size} ${size}">
      <circle r="${r + 2}" fill="#ffffff" />
      <circle r="${ringRadius}" fill="none" stroke="${NON_PEAT_COLOR}"
        stroke-width="${ring}" />
      <circle r="${ringRadius}" fill="none" stroke="${PEAT_COLOR}"
        stroke-width="${ring}" transform="rotate(-90)"
        stroke-dasharray="${peatLength} ${circumference}" />
      <circle r="${r - ring}" fill="#ffffff" />
      <text dominant-baseline="central" text-anchor="middle" fill="#000000"
        font-family="system-ui, sans-serif" font-size="13">
        ${countLabel(count)}
      </text>
    </svg>`;
  return element;
}

// Show a donut for each cluster drawn from `source`, reusing markers by key.
// `counts` returns a feature's key, core count and peat count, or null for
// a feature that is not a cluster.
function showDonuts(source, counts, shown) {
  for (const feature of map.querySourceFeatures(source)) {
    const cluster = counts(feature.properties);
    if (!cluster) continue;
    const key = `${source}:${cluster.key}`;
    let marker = donuts.get(key);
    if (!marker) {
      marker = new maptilersdk.Marker({
        element: donutElement(cluster.count, cluster.peat),
      }).setLngLat(feature.geometry.coordinates);
      donuts.set(key, marker);
    }
    shown.set(key, marker);
  }
}

// Keep the donut markers in step with the clusters on screen: prebuilt
// clusters below CLUSTER_MAX_ZOOM, client-side clusters from it.
function updateDonuts() {
  const shown = new Map();
  if (map.getZoom() < CLUSTER_MAX_ZOOM) {
    if (map.getSource("clusters") && map.isSourceLoaded("clusters")) {
      showDonuts(
        "clusters",
        (p) => ({
          key: `${p.count}:${p.west},${p.south},${p.east},${p.north}`,
          count: p.count,
          peat: p.peat_count,
        }),
        shown,
      );
    }
  } else if (map.getSource("cores") && map.isSourceLoaded("cores")) {
    showDonuts(
      "cores",
      (p) =>
        p.cluster ? { key: p.cluster_id, count: p.cores, peat: p.peat_cores } : null,
      shown,
    );
  }
  for (const [key, marker] of shown) {
    if (!donutsOnScreen.has(key)) marker.addTo(map);
  }
  for (const [key, marker] of donutsOnScreen) {
    if (!shown.has(key)) marker.remove();
  }
  donutsOnScreen = shown;
}

// Replace a source's data and forget its donut markers, whose keys (cluster
// ids) the new data reuses for other clusters.
function setSourceData(source, features) {
  for (const [key, marker] of donuts) {
    if (key.startsWith(`${source}:`)) {
      marker.remove();
      donuts.delete(key);
      donutsOnScreen.delete(key);
    }
  }
  map.getSource(source).setData(collection(features));
}

// Invisible circle layer under the donuts, which clicks hit.
function addClusterHitLayer(id, source, count, extra) {
  map.addLayer({
    id,
    type: "circle",
    source,
    ...extra,
    paint: {
      "circle-radius": clusterRadius(count),
      "circle-opacity": 0,
    },
  });
}

function addCountLayers(id, source, count, extra, color) {
  map.addLayer({
    id: `${id}-circle`,
    type: "circle",
    source,
    ...extra,
    paint: {
      "circle-color": color,
      "circle-radius": clusterRadius(count),
      "circle-stroke-color": "#ffffff",
      "circle-stroke-width": 2,
    },
  });
  map.addLayer({
    id: `${id}-count`,
    type: "symbol",
    source,
    ...extra,
    layout: {
      "text-field": ["to-string", count],
      "text-font": ["Noto Sans Bold"], // a font the MapTiler style serves
      "text-size": 12,
      "text-allow-overlap": true,
      "text-ignore-placement": true,
    },
    paint: { "text-color": "#ffffff" },
  });
}

for (const [color, description] of LEGEND) {
  const swatch = document.createElement("span");
  swatch.className = "swatch";
  swatch.style.background = color;
  const item = document.createElement("li");
  item.append(swatch, description);
  document.getElementById("legend").append(item);
}

maptilersdk.config.apiKey = MAPTILER_KEY;

// Optional ?lat=y&lng=x&zoom=z in the page URL opens the map on that point, at
// zoom 15 when the zoom is missing or out of range; otherwise it opens on the
// world view.
function startView() {
  const params = new URLSearchParams(window.location.search);
  const lat = parseFloat(params.get("lat"));
  const lng = parseFloat(params.get("lng"));
  const zoom = parseFloat(params.get("zoom"));
  if (Math.abs(lat) <= 90 && Math.abs(lng) <= 180) {
    const inRange = zoom >= 0 && zoom <= MAX_ZOOM;
    return { center: [lng, lat], zoom: inRange ? zoom : 15 };
  }
  return { center: [0, 20], zoom: 1.5 };
}

// The SDK adds a navigation control at top right by default.
const map = new maptilersdk.Map({
  container: "map",
  style: maptilersdk.MapStyle.HYBRID,
  // Preprocess clusters in Web Mercator; keep the map in it too.
  projection: "mercator",
  ...startView(),
  maxZoom: MAX_ZOOM,
  // Name the data release in the attribution line at the bottom of the map.
  customAttribution: `<a href="https://gitlab.com/jormelton/peat-dbase/-/tree/v${PEAT_DBASE_VERSION}" target="_blank">Peat-DBase version ${PEAT_DBASE_VERSION}</a>`,
});

map.on("load", () => {
  // Prebuilt clusters for the current zoom, from the API.
  map.addSource("clusters", { type: "geojson", data: collection([]) });
  addClusterHitLayer("clusters-hit", "clusters", ["get", "count"], {
    maxzoom: CLUSTER_MAX_ZOOM,
  });

  // Each point is one location: a core, or several cores at the same
  // coordinates with their count. Clusters sum the counts into `cores` and
  // the peat counts into `peat_cores`.
  map.addSource("cores", {
    type: "geojson",
    data: collection([]),
    cluster: true,
    clusterRadius: CLUSTER_RADIUS_PX,
    // Cluster only where 10 or more locations fall within the radius, so
    // sparse areas show single cores and dense clumps still cluster.
    clusterMinPoints: 10,
    clusterMaxZoom: MAX_ZOOM,
    clusterProperties: {
      cores: ["+", ["get", "count"]],
      peat_cores: ["+", ["get", "peat_count"]],
    },
  });
  addClusterHitLayer("cores-cluster-hit", "cores", ["get", "cores"], {
    filter: ["has", "point_count"],
    minzoom: CLUSTER_MAX_ZOOM,
  });
  addCountLayers(
    "cores-location",
    "cores",
    ["get", "count"],
    {
      filter: ["all", ["!", ["has", "point_count"]], [">", ["get", "count"], 1]],
      minzoom: CLUSTER_MAX_ZOOM,
    },
    LOCATION_COLOR,
  );
  map.addLayer({
    id: "cores-point",
    type: "circle",
    source: "cores",
    filter: ["all", ["!", ["has", "point_count"]], ["==", ["get", "count"], 1]],
    minzoom: CLUSTER_MAX_ZOOM,
    // Peat cores draw on top of non-peat cores.
    layout: { "circle-sort-key": ["case", ["get", "peat"], 1, 0] },
    paint: {
      "circle-color": [
        "case",
        ["get", "flagged_from_investigation"],
        ERROR_COLOR,
        ["get", "peat"],
        PEAT_COLOR,
        NON_PEAT_COLOR,
      ],
      "circle-radius": 6,
      "circle-stroke-color": "#ffffff",
      "circle-stroke-width": 2,
    },
  });

  loadView();
});

map.on("moveend", loadView);
// Keep ?lat=y&lng=x&zoom=z in the page URL at the map's center and zoom, so a
// copied link opens on the same view. replaceState leaves the browser history
// alone, and wrap() keeps lng within ±180 after panning across the antimeridian.
map.on("moveend", () => {
  const { lat, lng } = map.getCenter().wrap();
  const url = new URL(window.location.href);
  url.searchParams.set("lat", lat.toFixed(5));
  url.searchParams.set("lng", lng.toFixed(5));
  // Number() drops trailing zeros, so a whole zoom reads zoom=11.
  url.searchParams.set("zoom", Number(map.getZoom().toFixed(2)));
  history.replaceState(null, "", url);
});
map.on("render", updateDonuts);
map.on("click", handleClick);
document.getElementById("card-close").addEventListener("click", closeCard);
pagerPrev.addEventListener("click", () => showGroupPage(group.page - 1));
pagerNext.addEventListener("click", () => showGroupPage(group.page + 1));

// Merge cores at identical coordinates into one point per location, with
// the location's core count, peat count and lowest core_id. Preprocess
// numbers a location's cores consecutively, so that is the group's first core.
function locations(features) {
  const byCoordinates = new Map();
  for (const feature of features) {
    const key = feature.geometry.coordinates.join(",");
    const peat = feature.properties.peat ? 1 : 0;
    const location = byCoordinates.get(key);
    if (location) {
      location.properties.count += 1;
      location.properties.peat_count += peat;
      location.properties.core_id = Math.min(
        location.properties.core_id,
        feature.properties.core_id,
      );
    } else {
      feature.properties.count = 1;
      feature.properties.peat_count = peat;
      byCoordinates.set(key, feature);
    }
  }
  return [...byCoordinates.values()];
}

// "west,south,east,north" of the view, within the world's longitudes.
function viewBbox() {
  const bounds = map.getBounds();
  return [
    Math.max(bounds.getWest(), -180),
    bounds.getSouth(),
    Math.min(bounds.getEast(), 180),
    bounds.getNorth(),
  ].join(",");
}

function clustersFor(zoom) {
  if (!clusterZooms.has(zoom)) {
    const request = fetchJson(`/clusters?zoom=${zoom}&bbox=${viewBbox()}`);
    // Forget failed requests so a later move can retry.
    request.catch(() => clusterZooms.delete(zoom));
    clusterZooms.set(zoom, request);
  }
  return clusterZooms.get(zoom);
}

// Load the prebuilt clusters for the current zoom below CLUSTER_MAX_ZOOM, or
// the cores in view from it.
async function loadView() {
  const request = ++viewRequest;
  const zoom = Math.floor(map.getZoom());
  try {
    if (zoom < CLUSTER_MAX_ZOOM) {
      // Each zoom's clusters cover the world, so panning needs no new data.
      if (zoom === clustersZoom) return;
      const clusters = await clustersFor(zoom);
      if (request === viewRequest) {
        setSourceData("clusters", clusters.features);
        clustersZoom = zoom;
      }
    } else {
      const cores = await fetchJson(`/cores?bbox=${viewBbox()}`);
      if (request === viewRequest) setSourceData("cores", locations(cores.features));
    }
  } catch (error) {
    console.error("Could not load the map data", error);
  }
}

function handleClick(event) {
  const { lat, lng } = event.lngLat;
  console.log(`click at ${lat}, ${lng}, zoom ${map.getZoom().toFixed(2)}`);
  // Search 6 px around the click, so a click just off a small marker still
  // hits it.
  const { x, y } = event.point;
  const nearClick = [
    [x - 6, y - 6],
    [x + 6, y + 6],
  ];
  const [core] = map.queryRenderedFeatures(nearClick, {
    layers: ["cores-point"],
  });
  if (core) {
    group = null;
    showCoreCard(core.properties.core_id);
    return;
  }
  const [location] = map.queryRenderedFeatures(nearClick, {
    layers: ["cores-location-circle"],
  });
  if (location) {
    const { core_id, count } = location.properties;
    openGroup(coreRange(core_id, count), () => showLocationSummary(core_id, count));
    return;
  }
  const [cluster] = map.queryRenderedFeatures(event.point, {
    layers: ["cores-cluster-hit"],
  });
  if (cluster) {
    expandCluster(cluster);
    return;
  }
  const [prebuilt] = map.queryRenderedFeatures(event.point, {
    layers: ["clusters-hit"],
  });
  if (prebuilt) {
    const { count, west, south, east, north } = prebuilt.properties;
    if (count > 1) {
      // Bounds of the cluster's cores, recorded by preprocess
      fitCores([
        [west, south],
        [east, north],
      ]);
    } else {
      // A single core becomes clickable at the cluster max zoom.
      map.easeTo({
        center: prebuilt.geometry.coordinates,
        zoom: CLUSTER_MAX_ZOOM,
      });
    }
    return;
  }
  closeCard();
}

// Zoom the map to fit the bounds of a cluster's cores, leaving room for the
// circles at the edges. The zoom rounds down to a whole number, which still
// fits the bounds.
function fitCores(bounds) {
  const { center, zoom } = map.cameraForBounds(bounds, {
    padding: CLUSTER_RADIUS_PX,
    maxZoom: MAX_ZOOM,
  });
  map.easeTo({ center, zoom: Math.floor(zoom) });
}

// Zoom in to split a cluster. A cluster that only splits past the map's
// maximum zoom (locations a few meters apart) opens in the pager instead.
async function expandCluster(cluster) {
  const { cluster_id, point_count, cores } = cluster.properties;
  const source = map.getSource("cores");
  // Ask for every location in the cluster (the default limit is 10).
  const [leaves, expansionZoom] = await Promise.all([
    source.getClusterLeaves(cluster_id, point_count),
    source.getClusterExpansionZoom(cluster_id),
  ]);
  if (expansionZoom > MAX_ZOOM) {
    const coreIds = leaves
      .flatMap((leaf) => coreRange(leaf.properties.core_id, leaf.properties.count))
      .sort((a, b) => a - b);
    const [lng, lat] = cluster.geometry.coordinates;
    openGroup(coreIds, () => showClusterSummary(cores, leaves.length, lat, lng));
    return;
  }
  const bounds = new maptilersdk.LngLatBounds();
  for (const leaf of leaves) bounds.extend(leaf.geometry.coordinates);
  fitCores(bounds);
}

// core_ids first to first + count - 1: a location's cores, numbered
// consecutively by preprocess.
function coreRange(first, count) {
  return Array.from({ length: count }, (_, i) => first + i);
}

function chunkFor(coreId) {
  const n = Math.floor(coreId / CHUNK_SIZE);
  if (!chunks.has(n)) {
    const request = fetchJson(`/cards?n=${n}`);
    // Forget failed requests so a later click can retry.
    request.catch(() => chunks.delete(n));
    chunks.set(n, request);
  }
  return chunks.get(n);
}

function datasetList() {
  if (!datasets) {
    datasets = fetchJson("/datasets");
    datasets.catch(() => {
      datasets = null;
    });
  }
  return datasets;
}

// Return the card row for a core and the dataset list.
async function cardData(coreId) {
  const [rows, allDatasets] = await Promise.all([chunkFor(coreId), datasetList()]);
  return [rows[coreId % CHUNK_SIZE], allDatasets];
}

// Show "Loading…" in the card and return an id that later steps check, so
// a slow load cannot overwrite a card the reader opened after it.
function startCard() {
  cardTitle.textContent = "Loading…";
  cardFields.replaceChildren();
  cardFlags.replaceChildren();
  cardLoading.hidden = false;
  card.classList.toggle("summary", group?.page === 0);
  card.hidden = false;
  updatePager();
  return ++cardRequest;
}

// A flag line with a colored mark, such as a red cross for a property the
// core lacks.
function markFlag(symbol, color, label) {
  const mark = document.createElement("span");
  mark.className = "flag-mark";
  mark.textContent = symbol;
  mark.style.color = color;
  const item = document.createElement("li");
  item.append(mark, ` ${label}`);
  return item;
}

// Fields are [label, value] pairs, skipped when the value is empty; flags are
// list items from markFlag, listed above the fields.
function renderCard(title, fields, flags = []) {
  cardLoading.hidden = true;
  cardTitle.textContent = title;
  cardFlags.append(...flags);
  for (const [label, value] of fields) {
    if (value === "" || value == null) continue;
    const term = document.createElement("dt");
    term.textContent = label;
    const detail = document.createElement("dd");
    detail.textContent = String(value);
    cardFields.append(term, detail);
  }
}

function renderError(error) {
  console.error("Could not load card", error);
  cardLoading.hidden = true;
  cardTitle.textContent = "";
  const detail = document.createElement("dd");
  detail.textContent = "Could not load these details.";
  cardFields.append(detail);
}

function coordinates(row) {
  return `${row.lat}, ${row.lon}`;
}

// "a – b", or one value when both ends match.
function rangeText([low, high]) {
  return low === high ? String(low) : `${low} – ${high}`;
}

async function showCoreCard(coreId) {
  const request = startCard();
  try {
    const [row, allDatasets] = await cardData(coreId);
    if (request !== cardRequest) return;
    // The core's own dataset, then those of its merged duplicates.
    const datasets = [row.dataset, ...(row.other_datasets ?? [])];
    const fields = [
      ["Coordinates", coordinates(row)],
      ...CARD_FIELDS.map(([key, label]) => [label, row[key]]),
      ["Dataset", datasets.map((i) => allDatasets[i]).join("; ")],
      // The core's own citation, then those of its merged duplicates.
      [
        "Source citation",
        [row.original_dataset_source_citation, ...(row.other_citations ?? [])]
          .filter(Boolean)
          .join("; "),
      ],
      ["Carbon data", row.carbon_data ? "Yes" : "No"],
      ["Bulk density data", row.bulk_density_data ? "Yes" : "No"],
    ];
    // The release's sample_duplication_flag holds the strings "1" to "9".
    if (row.sample_duplication_flag !== "1") {
      fields.push([
        `Duplication status ${row.sample_duplication_flag}`,
        SAMPLE_DUPLICATION_FLAGS[row.sample_duplication_flag],
      ]);
    }
    if (row.investigation_notes) {
      fields.push([
        `Investigation flag ${row.investigation_notes}`,
        INVESTIGATION_NOTES[row.investigation_notes],
      ]);
    }
    const flags = [];
    if (!row.peat) flags.push(markFlag("✗", CROSS_COLOR, "No peat measured"));
    renderCard(`Sample ID ${row.sample_id}`, fields, flags);
  } catch (error) {
    if (request === cardRequest) renderError(error);
  }
}

// Summary of a location group, stored on the card of its first core.
async function showLocationSummary(first, count) {
  const request = startCard();
  try {
    const [row, allDatasets] = await cardData(first);
    if (request !== cardRequest) return;
    const summary = row.location_summary;
    renderCard(`${count.toLocaleString()} cores at one location`, [
      ["Coordinates", coordinates(row)],
      ["Dataset", summary.datasets.map((i) => allDatasets[i]).join("; ")],
      ["Peat depth range (cm)", summary.depth_cm && rangeText(summary.depth_cm)],
      ["Sample date", summary.sample_date && rangeText(summary.sample_date)],
    ]);
  } catch (error) {
    if (request === cardRequest) renderError(error);
  }
}

// Summary of a cluster whose locations are too close to split on the map.
function showClusterSummary(coreCount, locationCount, lat, lng) {
  startCard();
  renderCard(`${coreCount.toLocaleString()} cores within a few meters`, [
    ["Center", `${lat}, ${lng}`],
    ["Locations", locationCount.toLocaleString()],
    ["Note", "These cores sit too close together to show separately on the map."],
  ]);
}

function openGroup(coreIds, showSummary) {
  group = { coreIds, page: 0, showSummary };
  showGroupPage(0);
}

// Page 0 of a group is its summary; pages 1 to coreIds.length are its cores.
function showGroupPage(page) {
  group.page = page;
  if (page === 0) group.showSummary();
  else showCoreCard(group.coreIds[page - 1]);
}

function updatePager() {
  pager.hidden = !group;
  if (!group) return;
  const { page } = group;
  const count = group.coreIds.length;
  pagerLabel.textContent =
    page === 0 ? "Summary" : `${page.toLocaleString()} of ${count.toLocaleString()}`;
  pagerPrev.disabled = page === 0;
  pagerNext.disabled = page === count;
}

function closeCard() {
  card.hidden = true;
  group = null;
}
