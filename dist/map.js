"use strict";

const byId = (id) => document.getElementById(id);
const search = byId("route-search");
const region = byId("region-filter");
const category = byId("category-filter");
const difficulty = byId("difficulty-filter");
const list = byId("route-list");
const detail = byId("route-detail");
const streetButton = byId("street-map");
const imageryButton = byId("imagery-map");
const mapMessage = byId("map-message");
const routeCount = byId("results-status");
const listMessage = byId("list-message");
const clearButton = byId("clear-filters");
const narrow = window.matchMedia("(max-width: 660px)");

const number = new Intl.NumberFormat("zh-HK", { maximumFractionDigits: 2 });
const seriesColors = {
  "麥理浩徑": "#a74320",
  "衞奕信徑": "#663c8e",
  "港島徑": "#1e5f9c",
  "鳳凰徑": "#c57c09",
};
const osmAttribution = '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>';
const vectorAttribution = '<a href="https://openfreemap.org/">OpenFreeMap</a> · ' +
  '<a href="https://www.openmaptiles.org/">OpenMapTiles</a> · ' + osmAttribution;
const imageryAttribution = '<a href="https://tools.csdi.gov.hk/csdi-webpage/apidoc/ImageryMapAPI">' +
  '<img src="./vendor/landsd-logo.jpg" alt="地政總署">航空照片由地政總署提供</a> · NASA/USGS';
const csdiAttribution = '<a href="https://portal.csdi.gov.hk/csdi-webpage/dataset/afcd_rcd_1665568199103_4360">' +
  '路線 © 香港特別行政區政府漁護署及 CSDI</a>';

const state = {
  routes: [],
  records: new Map(),
  paths: new Map(),
  visible: [],
  selected: null,
  map: null,
  routeLayer: null,
  base: null,
  baseMode: "street",
  vectorAvailable: false,
  vectorTimer: null,
};

async function readJson(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error(path + " returned HTTP " + response.status);
  return response.json();
}

function formatDistance(distance) {
  return distance == null ? "查閱官網" : number.format(distance) + " 公里";
}

function searchText(value) {
  return value.normalize("NFKC").toLowerCase();
}

function routeColor(route) {
  return seriesColors[route.series] || "#267367";
}

function fillFilter(element, field, order) {
  const present = new Set(state.routes.map((route) => route[field]).filter(Boolean));
  const values = order ? order.filter((value) => present.has(value)) : [...present].sort((a, b) => a.localeCompare(b, "zh-HK"));
  for (const value of values) element.add(new Option(value, value));
  if (state.routes.some((route) => !route[field])) element.add(new Option("未提供", "__missing__"));
  element.disabled = false;
}

function matchesFilter(value, selected) {
  return !selected || (selected === "__missing__" ? !value : selected === value);
}

function updateFilters() {
  const terms = searchText(search.value.trim()).split(/\s+/).filter(Boolean);
  state.visible = state.routes.filter((route) => (
    terms.every((term) => route.searchIndex.includes(term)) &&
    matchesFilter(route.region, region.value) &&
    matchesFilter(route.category, category.value) &&
    matchesFilter(route.difficulty, difficulty.value)
  ));
  if (state.selected && !state.visible.some((route) => route.route_id === state.selected)) {
    state.selected = null;
  }
  const count = state.visible.length;
  const drawn = state.visible.filter((route) => route.has_geometry).length;
  routeCount.textContent = count + " 條路線 · " + drawn + " 條入圖";
  listMessage.hidden = count > 0;
  listMessage.textContent = "沒有符合條件的路線。";
  clearButton.hidden = !terms.length && !region.value && !category.value && !difficulty.value;
  list.replaceChildren(...state.visible.map(routeRow));
  list.scrollTop = 0;
  updateSelection();
}

function routeRow(route) {
  const item = document.createElement("li");
  const button = document.createElement("button");
  button.type = "button";
  button.className = "route-row";
  button.dataset.routeId = route.route_id;
  button.setAttribute("aria-pressed", String(state.selected === route.route_id));
  button.style.setProperty("--route-color", routeColor(route));

  const label = document.createElement("span");
  const title = document.createElement("span");
  title.className = "route-title";
  title.textContent = route.name;
  const subtitle = document.createElement("span");
  subtitle.className = "route-subtitle";
  subtitle.textContent = [route.route_id, route.region, route.has_geometry ? route.difficulty : "地圖暫未收錄"]
    .filter(Boolean).join(" · ");
  label.append(title, subtitle);

  const distance = document.createElement("span");
  distance.className = "route-distance";
  distance.textContent = route.distance_km == null ? "" : formatDistance(route.distance_km);
  button.append(label, distance);
  item.append(button);
  return item;
}

function setMapMessage(message) {
  mapMessage.textContent = message;
  mapMessage.hidden = !message;
}

function useBasemap(mode) {
  window.clearTimeout(state.vectorTimer);
  if (state.base) state.map.removeLayer(state.base);
  state.baseMode = mode;
  streetButton.setAttribute("aria-pressed", String(mode === "street"));
  imageryButton.setAttribute("aria-pressed", String(mode === "imagery"));
  setMapMessage("");

  const L = window.L;
  if (mode === "imagery") {
    const imagery = L.tileLayer("https://mapapi.hkmapservice.gov.hk/gs/api/v1.0.0/xyz/imagery/WGS84/{z}/{x}/{y}.png", {
      maxNativeZoom: 20,
      maxZoom: 20,
      attribution: imageryAttribution,
    });
    imagery.on("tileerror", () => {
      if (state.base === imagery) setMapMessage("部分航空影像暫未載入。");
    });
    state.base = imagery.addTo(state.map);
    return;
  }
  if (!state.vectorAvailable) {
    useRasterFallback();
    return;
  }

  const vector = L.maplibreGL({
    style: "https://tiles.openfreemap.org/styles/liberty",
    attributionControl: { customAttribution: vectorAttribution },
    interactive: false,
  });
  state.base = vector.addTo(state.map);
  const gl = vector.getMaplibreMap();
  state.vectorTimer = window.setTimeout(() => {
    if (state.base === vector) {
      state.map.removeLayer(vector);
      useRasterFallback();
    }
  }, 12000);
  gl.once("load", () => {
    if (state.base === vector) window.clearTimeout(state.vectorTimer);
  });
}

function useRasterFallback() {
  state.base = window.L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution: osmAttribution,
    maxNativeZoom: 19,
    maxZoom: 20,
  }).addTo(state.map);
  setMapMessage("矢量底圖暫未載入，現使用 OpenStreetMap 底圖。");
}

function initializeMap(geojson) {
  const L = window.L;
  state.map = L.map("map", {
    zoomControl: false,
    attributionControl: false,
    minZoom: 8,
    maxZoom: 20,
    zoomSnap: 0.5,
  }).setView([22.36, 114.16], 10);
  L.control.zoom({ position: "topright", zoomInTitle: "放大", zoomOutTitle: "縮小" }).addTo(state.map);
  L.control.scale({ position: "bottomleft", metric: true, imperial: false }).addTo(state.map);
  L.control.attribution({ position: "bottomright", prefix: false }).addTo(state.map).addAttribution(csdiAttribution);

  const renderer = L.canvas({ padding: 0.2, tolerance: 5 });
  state.routeLayer = L.geoJSON(geojson, {
    renderer,
    smoothFactor: 1,
    onEachFeature(feature, layer) {
      const id = feature.id;
      state.paths.set(id, layer);
      layer.on("click", () => selectRoute(id, "map"));
    },
  }).addTo(state.map);

  const canvas = document.createElement("canvas");
  const gl = typeof L.maplibreGL === "function" && canvas.getContext("webgl2");
  state.vectorAvailable = Boolean(gl);
  if (gl) gl.getExtension("WEBGL_lose_context")?.loseContext();
  useBasemap("street");
  for (const button of [streetButton, imageryButton, byId("fit-map")]) button.disabled = false;
}

function updateMap() {
  if (!state.routeLayer) return;
  const visibleIds = new Set(state.visible.map((route) => route.route_id));
  for (const [id, layer] of state.paths) {
    if (!visibleIds.has(id)) {
      if (state.routeLayer.hasLayer(layer)) state.routeLayer.removeLayer(layer);
      continue;
    }
    if (!state.routeLayer.hasLayer(layer)) state.routeLayer.addLayer(layer);
    const selected = id === state.selected;
    layer.setStyle({
      color: routeColor(state.records.get(id)),
      weight: selected ? 6 : 3,
      opacity: !state.selected || selected ? 0.9 : 0.43,
    });
  }
  if (state.selected) state.paths.get(state.selected)?.bringToFront();
}

function fitMap(layer = state.routeLayer) {
  if (!layer) return;
  const bounds = layer.getBounds();
  if (!bounds.isValid()) return;
  const detailOffset = !narrow.matches && layer !== state.routeLayer ? 94 : 43;
  state.map.fitBounds(bounds, {
    paddingTopLeft: [31, 58],
    paddingBottomRight: [31, detailOffset],
    maxZoom: 16,
    animate: false,
  });
}

function updateSelection() {
  for (const button of list.querySelectorAll("button[data-route-id]")) {
    button.setAttribute("aria-pressed", String(button.dataset.routeId === state.selected));
  }
  updateMap();

  const route = state.records.get(state.selected);
  detail.hidden = !route;
  if (!route) return;
  byId("detail-category").textContent = [route.route_id, route.region, route.category].filter(Boolean).join(" · ");
  byId("detail-name").textContent = route.name;
  byId("detail-distance").textContent = formatDistance(route.distance_km);
  byId("detail-difficulty").textContent = route.difficulty || "CSDI 未提供";
  byId("detail-start").textContent = route.start || "查閱官網";
  byId("detail-end").textContent = route.end || "查閱官網";
  byId("detail-map-note").hidden = route.has_geometry;
  byId("official-route-link").href = route.official_url;
}

function selectRoute(id, source) {
  state.selected = id;
  updateSelection();
  if (state.paths.has(id)) fitMap(state.paths.get(id));
  if (source === "list" && narrow.matches) {
    document.querySelector(".map-panel").scrollIntoView({ block: "start" });
  }
  if (source === "map" && !narrow.matches) {
    list.querySelector('[aria-pressed="true"]')?.scrollIntoView({ block: "nearest" });
  }
}

async function initialize() {
  const [catalogue, geojson] = await Promise.all([
    readJson("./data/catalogue.json"),
    readJson("./trails.geojson"),
  ]);
  state.routes = catalogue.routes.map((route) => ({
    ...route,
    searchIndex: searchText([
      route.route_id, route.name, route.name_en, route.start, route.end, route.region, route.category,
    ].filter(Boolean).join(" ")),
  }));
  state.records = new Map(state.routes.map((route) => [route.route_id, route]));
  byId("atlas-summary").textContent =
    catalogue.route_count + " 條目錄 · " + catalogue.mapped_count + " 條已入圖 · " + catalogue.snapshot_date;
  fillFilter(region, "region");
  fillFilter(category, "category");
  fillFilter(difficulty, "difficulty", ["易行", "普通", "費力", "難行", "非常難行"]);
  search.disabled = false;
  try {
    initializeMap(geojson);
  } catch (error) {
    setMapMessage("地圖暫未能啟動，仍可在目錄中查看路線。");
    console.warn(error);
  }
  updateFilters();
  fitMap();
}

search.addEventListener("input", updateFilters);
search.addEventListener("keydown", (event) => {
  if (event.key === "Enter") fitMap();
});
for (const filter of [region, category, difficulty]) {
  filter.addEventListener("change", () => {
    updateFilters();
    fitMap();
  });
}
clearButton.addEventListener("click", () => {
  for (const field of [search, region, category, difficulty]) field.value = "";
  state.selected = null;
  updateFilters();
  fitMap();
  search.focus();
});
list.addEventListener("click", (event) => {
  const button = event.target.closest("button[data-route-id]");
  if (button) selectRoute(button.dataset.routeId, "list");
});
byId("close-detail").addEventListener("click", () => {
  const current = list.querySelector('[aria-pressed="true"]');
  state.selected = null;
  updateSelection();
  if (narrow.matches) byId("fit-map").focus({ preventScroll: true });
  else current?.focus();
});
byId("fit-map").addEventListener("click", () => {
  state.selected = null;
  updateSelection();
  fitMap();
});
streetButton.addEventListener("click", () => useBasemap("street"));
imageryButton.addEventListener("click", () => {
  if (state.baseMode !== "imagery") useBasemap("imagery");
});

initialize().catch((error) => {
  console.error(error);
  byId("atlas-summary").textContent = "路線資料暫未載入";
  routeCount.textContent = "載入失敗";
  listMessage.textContent = "請重新整理頁面後再試。";
  listMessage.hidden = false;
});
