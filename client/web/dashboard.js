"use strict";

const get = (id) => document.getElementById(id);
const filters = get("map-filters");
const graph = get("graph");
const originField = filters.elements.mac;
const depthField = filters.elements.hops;
const destinationField = filters.elements.db;
const svgNS = "http://www.w3.org/2000/svg";
const origins = { cassandra: "Cassandra", mongo: "MongoDB", dgraph: "Dgraph" };
const nodeTypes = { Device: "Equipo", Server: "Servidor", Database: "Base de datos" };
const icons = {
  Device: '<rect x="3" y="4" width="18" height="13" rx="2"/><path d="M8 21h8m-4-4v4"/>',
  Server: '<rect x="3" y="3" width="18" height="8" rx="2"/><rect x="3" y="13" width="18" height="8" rx="2"/><path d="M7 7h1m-1 10h1m7-10h2m-2 10h2"/>',
  Database: '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 4 16 4 16 0V5M4 12c0 4 16 4 16 0"/>',
  File: '<path d="M6 3h8l4 4v14H6zM14 3v5h4M9 12h6m-6 4h6"/>',
};
const labels = {
  PORT_SCAN: "Alerta de escaneo", BRUTE_FORCE: "Intentos de acceso fallidos",
  SUSPICIOUS_LOGIN: "Inicio de sesión sospechoso", LATERAL_MOVEMENT: "Alerta de movimiento lateral",
  DATA_EXFILTRATION: "Alerta de exfiltración",
};
let mapData;
let mapRequest;
let selectedNode;
let inspectorRequest;
let visibleView = "map";
let inspectorView = "events";

function icon(type) {
  const svg = document.createElementNS(svgNS, "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  svg.innerHTML = icons[type] || icons.File;
  return svg;
}

function svgElement(tag, attributes) {
  const node = document.createElementNS(svgNS, tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  return node;
}

async function api(url, signal) {
  const response = await fetch(url, { signal });
  const data = await response.json();
  if (!response.ok) {
    const error = new Error(data.description || data.title || `HTTP ${response.status}`);
    error.status = response.status;
    throw error;
  }
  return data;
}

function showView(view) {
  visibleView = view;
  const map = view === "map";
  get("map-view").hidden = !map;
  get("result-view").hidden = map;
  get("show-map").setAttribute("aria-pressed", String(map));
  get("show-results").setAttribute("aria-pressed", String(!map));
  if (map && mapData) renderGraph();
}

function openQuery(index, values = {}, run = false) {
  seleccionar(index);
  const query = CONSULTAS[index];
  get("consulta-id").textContent = `${query.id} · ${origins[query.bd]}`;
  get("query-status").textContent = "";
  get("result-actions").hidden = true;
  for (const [field, value] of Object.entries(values)) {
    if (get("formulario").elements[field]) get("formulario").elements[field].value = value;
  }
  showView("results");
  if (run) runQuery();
}

const preferred = ["RF-C1", "RF-M1", "RF-C3", "RF-D2", "RF-C4", "RF-M3", "RF-D3", "RF-C8"];
const catalog = CONSULTAS.map((query, index) => ({ ...query, index }));
catalog.sort((a, b) => {
  const rank = (id) => preferred.includes(id) ? preferred.indexOf(id) : preferred.length;
  return rank(a.id) - rank(b.id) || a.nombre.localeCompare(b.nombre, "es");
});
const menu = get("menu");
for (const query of catalog) {
  const button = el("button", "menu__opcion");
  button.type = "button";
  button.dataset.indice = query.index;
  button.append(icon("File"), el("span", "", query.id === "RF-D2" ? "Alcance en la red" : query.nombre));
  button.addEventListener("click", () => {
    if (query.id === "RF-D2") {
      openQuery(query.index, { mac: originField.value, hops: depthField.value });
      showView("map");
      return;
    }
    openQuery(query.index, selectedNode?.mac_address ? { mac: selectedNode.mac_address } : {});
  });
  menu.append(button);
}
const emptyMenu = el("p", "empty-menu", "No hay consultas que coincidan.");
emptyMenu.hidden = true;
menu.append(emptyMenu);
function normalize(text) {
  return text.toLowerCase().normalize("NFD").replace(/\p{Diacritic}/gu, "");
}
get("query-search").addEventListener("input", (event) => {
  const search = normalize(event.target.value.trim());
  let matches = 0;
  for (const button of menu.querySelectorAll("button")) {
    const query = CONSULTAS[button.dataset.indice];
    button.hidden = !normalize(`${button.textContent} ${query.id}`).includes(search);
    matches += Number(!button.hidden);
  }
  emptyMenu.hidden = matches > 0;
});

for (const name of BASES_DATOS) {
  const option = el("option", "", name);
  option.value = name;
  destinationField.append(option);
}
destinationField.value = "metrics_db";

function pathTo(graphData, target) {
  const root = graphData.nodes.find((node) => node.hops === 0);
  const queue = [root.id];
  const parent = new Map([[root.id, null]]);
  const outgoing = new Map();
  for (const edge of graphData.edges) {
    if (!outgoing.has(edge.source)) outgoing.set(edge.source, []);
    outgoing.get(edge.source).push(edge.target);
  }
  for (const source of queue) {
    if (source === target) {
      const path = [];
      for (let id = target; id !== null; id = parent.get(id)) path.unshift(id);
      return path;
    }
    for (const child of outgoing.get(source) || []) {
      if (parent.has(child)) continue;
      parent.set(child, source);
      queue.push(child);
    }
  }
  return [];
}

async function loadMap() {
  mapRequest?.abort();
  inspectorRequest?.abort();
  const request = new AbortController();
  mapRequest = request;
  const mac = originField.value.trim().toUpperCase();
  const hops = Number(depthField.value);
  const db = destinationField.value;
  const previousNode = selectedNode;
  const prefix = `/api/dgraph/devices/${encodeURIComponent(mac)}`;
  mapData = null;
  graph.replaceChildren();
  graph.style.removeProperty("width");
  graph.style.removeProperty("height");
  get("route-summary").textContent = "";
  get("map-message").textContent = "Cargando relaciones de Dgraph…";
  get("node-name").textContent = "Equipo seleccionado";
  get("node-type").textContent = "";
  get("node-icon").replaceChildren();
  get("node-details").replaceChildren();
  selectedNode = null;
  try {
    const [reach, route] = await Promise.all([
      api(`${prefix}/reach?hops=${hops}&graph=true`, request.signal),
      api(`${prefix}/path?${new URLSearchParams({ db })}`, request.signal),
    ]);
    if (request.signal.aborted) return;
    const topology = reach.data.graph;
    const routeIds = route.data.found && route.data.hops <= hops
      ? route.data.path.map((step) => topology.nodes.find((node) =>
        node.type === step.type && node.name === step.name
        && (!step.ip_address || node.ip_address === step.ip_address))?.id) : [];
    const selectedRoute = routeIds.every(Boolean) ? routeIds : [];
    const alternative = topology.nodes.find((node) => node.name === "payroll_db" && !selectedRoute.includes(node.id))
      || topology.nodes.find((node) => node.type === "Database" && !selectedRoute.includes(node.id))
      || topology.nodes.find((node) => node.type === "Server" && !selectedRoute.includes(node.id));
    const alternativeRoute = alternative ? pathTo(topology, alternative.id) : [];
    mapData = { topology, selectedRoute, alternativeRoute };
    const root = topology.nodes.find((node) => node.hops === 0);
    get("map-context").textContent = mac === MAC ? "Caso simulado · PC-104 · 1 nov 2026" : `Origen · ${root.name}`;
    get("map-message").textContent = `${reach.data.servers.length} servidores · ${reach.data.databases.length} bases alcanzables`;
    get("route-summary").textContent = selectedRoute.length
      ? `${route.data.hops} saltos hasta ${db}` : `Sin ruta a ${db} dentro del límite`;
    const retainSelection = previousNode && topology.nodes.find((node) =>
      node.id === previousNode.id &&
      (get("all-nodes").checked || selectedRoute.includes(node.id) || alternativeRoute.includes(node.id)));
    selectNode(retainSelection || root);
    if (visibleView === "map") renderGraph();
  } catch (error) {
    if (request.signal.aborted) return;
    get("map-message").textContent = `No se pudo cargar el mapa. ${error.message}`;
    get("node-details").append(el("p", "", "Comprueba los filtros y vuelve a aplicar."));
  }
}

function renderGraph() {
  if (!mapData) return;
  const { topology, selectedRoute, alternativeRoute } = mapData;
  const all = get("all-nodes").checked;
  const root = topology.nodes.find((node) => node.hops === 0);
  const visible = new Set([root.id, ...selectedRoute, ...alternativeRoute]);
  const nodes = topology.nodes.filter((node) => all || visible.has(node.id));
  const primary = new Map(selectedRoute.map((id, index) => [id, index]));
  primary.set(root.id, 0);
  const secondary = new Map(alternativeRoute.map((id, index) => [id, index]));
  const positions = new Map();
  const lanes = new Map();
  const column = (node) => primary.get(node.id) ?? secondary.get(node.id) ?? node.hops;
  const columns = Math.max(...nodes.map(column));
  const viewport = get("graph-scroll");
  const width = Math.max(viewport.clientWidth, 126 + columns * 126);
  const stride = (width - 126) / Math.max(columns, 1);
  const top = all ? 102 : 102 + Math.max(0, (viewport.clientHeight - 355) / 2);
  const ordered = [...nodes].sort((a, b) =>
    Number(primary.has(b.id)) - Number(primary.has(a.id)) ||
    Number(secondary.has(b.id)) - Number(secondary.has(a.id)));
  for (const node of ordered) {
    const col = column(node);
    const lane = primary.has(node.id) ? 0 : Math.max(lanes.get(col) || 1, 1);
    lanes.set(col, Math.max(lanes.get(col) || 0, lane + 1));
    positions.set(node.id, { x: 63 + col * stride, y: top + lane * 126 });
  }
  const height = Math.max(355, ...[...positions.values()].map(({ y }) => y + 84));
  graph.style.width = `${width}px`;
  graph.style.height = `${height}px`;
  const edges = svgElement("svg", { class: "graph-edges", width, height, "aria-hidden": "true" });
  const defs = svgElement("defs", {});
  for (const [id, color] of [["selected-arrow", "var(--dash-accent)"], ["potential-arrow", "oklch(58% .03 279)"]]) {
    const marker = svgElement("marker", { id, markerWidth: 8, markerHeight: 8, refX: 7, refY: 4, orient: "auto", markerUnits: "userSpaceOnUse" });
    marker.append(svgElement("path", { d: "M0 0 L7 4 L0 8", style: `stroke:${color};stroke-width:1.5` }));
    defs.append(marker);
  }
  edges.append(defs);
  const routeEdges = new Set(selectedRoute.slice(1).map((id, i) => `${selectedRoute[i]}:${id}`));
  const alternateEdges = new Set(alternativeRoute.slice(1).map((id, i) => `${alternativeRoute[i]}:${id}`));
  for (const edge of topology.edges) {
    const a = positions.get(edge.source);
    const b = positions.get(edge.target);
    const key = `${edge.source}:${edge.target}`;
    const highlight = routeEdges.has(key);
    if (!a || !b || edge.source === edge.target || (!all && !highlight && !alternateEdges.has(key))) continue;
    const length = Math.hypot(b.x - a.x, b.y - a.y);
    const dx = (b.x - a.x) / length;
    const dy = (b.y - a.y) / length;
    const path = svgElement("path", {
      d: `M ${a.x + dx * 35} ${a.y + dy * 35} L ${b.x - dx * 35} ${b.y - dy * 35}`,
      class: highlight ? "highlight" : "potential",
      "marker-end": highlight ? "url(#selected-arrow)" : "url(#potential-arrow)",
    });
    edges.append(path);
  }
  graph.replaceChildren(edges);
  for (const node of nodes) {
    const position = positions.get(node.id);
    const button = el("button", "graph-node");
    button.type = "button";
    button.dataset.node = node.id;
    button.style.left = `${position.x}px`;
    button.style.top = `${position.y}px`;
    button.setAttribute("aria-label", `${node.name}, ${nodeTypes[node.type] || node.type}`);
    button.setAttribute("aria-pressed", String(node.id === selectedNode?.id));
    const circle = el("span", "graph-node__circle");
    circle.append(icon(node.type));
    button.append(circle, el("span", "", node.name));
    button.addEventListener("click", () => selectNode(node));
    graph.append(button);
  }
}

function selectNode(node) {
  selectedNode = node;
  for (const button of graph.querySelectorAll("button")) {
    button.setAttribute("aria-pressed", String(button.dataset.node === node.id));
  }
  get("node-name").textContent = node.name;
  get("node-type").textContent = nodeTypes[node.type] || node.type;
  get("node-icon").replaceChildren(icon(node.type));
  loadInspector();
}

function fields(details) {
  const result = el("dl", "node-fields");
  for (const [name, value] of Object.entries(details)) {
    if (value === undefined || value === null || value === "") continue;
    const row = el("div");
    row.append(el("dt", "", name), el("dd", "", formatear(value)));
    result.append(row);
  }
  return result;
}

function eventsList(events) {
  const list = el("ul", "node-events");
  for (const event of events) {
    const row = el("li");
    row.append(el("time", "", formatear(event.event_timestamp).slice(11)), el("strong", "", event.label));
    if (event.description) row.append(el("p", "", event.description));
    list.append(row);
  }
  return list;
}

async function loadInspector() {
  inspectorRequest?.abort();
  const node = selectedNode;
  if (!node) return;
  const request = new AbortController();
  inspectorRequest = request;
  const body = get("node-details");
  const metadata = {
    IP: node.ip_address, MAC: node.mac_address, Motor: node.engine,
    Clasificación: node.data_classification, Criticidad: node.criticality,
  };
  body.replaceChildren(fields(metadata), el("p", "", "Cargando…"));
  const mac = node.mac_address && encodeURIComponent(node.mac_address);
  try {
    if (inspectorView === "profile") {
      if (!mac) {
        const scope = node.type === "Database" ? "Base de datos identificada por Dgraph." : "Servidor identificado por Dgraph.";
        body.replaceChildren(fields(metadata), el("p", "", scope));
        return;
      }
      const profile = await api(`/api/mongo/devices/${mac}`, request.signal);
      if (request.signal.aborted) return;
      const system = [profile.os?.name, profile.os?.version].filter(Boolean).join(" ");
      body.replaceChildren(
        el("h3", "", "Ficha de MongoDB"),
        fields({ ...metadata, Usuario: profile.owner_username, Sistema: system, Área: profile.department,
          Software: profile.software?.map((entry) => entry.name).join(", ") }),
      );
      const button = el("button", "dash-control", "Ver ficha completa");
      button.type = "button";
      button.addEventListener("click", () => openQuery(CONSULTAS.findIndex((q) => q.id === "RF-M1"), { mac: node.mac_address }, true));
      body.append(button);
      return;
    }
    const connectionEndpoint = node.ip_address
      ? `/api/cassandra/servers/${encodeURIComponent(node.ip_address)}/connections?date=${DIA}&start=10:00&end=11:10` : "";
    const eventsEndpoint = mac ? `/api/cassandra/devices/${mac}/alerts?month=${MES}` : connectionEndpoint;
    if (!eventsEndpoint) {
      body.replaceChildren(fields(metadata), el("p", "", "Este nodo no tiene una IP o MAC con la que consultar eventos de Cassandra."));
      return;
    }
    const response = await api(eventsEndpoint, request.signal);
    if (request.signal.aborted) return;
    const events = response.data.filter((entry) => entry.event_timestamp.startsWith(DIA)).map((entry) => ({
      ...entry,
      label: mac ? (labels[entry.alert_type] || entry.alert_type) : `Conexión desde ${entry.source_ip}`,
      description: mac ? entry.description : [entry.protocol, entry.action].filter(Boolean).join(" · "),
    }));
    body.replaceChildren(fields(metadata), el("h3", "", "Eventos de Cassandra"));
    body.append(el("p", "", mac ? "Alertas del 1 nov 2026" : "Conexiones recibidas · 1 nov 2026 · 10:00–11:10"));
    body.append(events.length ? eventsList(events) : el("p", "", "No hay registros para este nodo en el período consultado."));
  } catch (error) {
    if (request.signal.aborted) return;
    const message = error.status === 404 ? "No se encontró una ficha de MongoDB para este equipo." : error.message;
    body.replaceChildren(fields(metadata), el("p", "", message));
  }
}

function setInspectorView(view) {
  inspectorView = view;
  get("show-profile").setAttribute("aria-pressed", String(view === "profile"));
  get("show-events").setAttribute("aria-pressed", String(view === "events"));
  loadInspector();
}

let currentRun = 0;
async function runQuery() {
  const run = ++currentRun;
  const query = consultaActual;
  const form = get("formulario");
  if (!form.reportValidity()) return;
  const mac = form.elements.mac?.value.trim();
  const db = form.elements.db?.value;
  const hops = form.elements.hops?.value;
  get("query-status").textContent = "Consultando…";
  get("result-actions").hidden = true;
  get("resultado").hidden = true;
  await consultar();
  if (run !== currentRun || consultaActual !== query || get("resultado").hidden) return;
  get("query-status").textContent = "";
  if (get("resultado-codigo").textContent !== "HTTP 200") return;
  if (query.id === "RF-C3") {
    const result = ultimaRespuesta.data;
    const summary = el("div", "scan-summary");
    summary.append(
      el("strong", "", `${result.distinct_destinations} destinos distintos`),
      el("p", "", `Umbral ${result.threshold} · ${result.suspicious ? "Actividad sospechosa" : "Dentro del umbral"}`),
    );
    get("vista-tabla").prepend(summary);
  }
  if (mac) {
    get("result-actions").hidden = false;
    get("result-map").onclick = () => {
      originField.value = mac;
      if (db && BASES_DATOS.includes(db)) destinationField.value = db;
      if (query.id === "RF-D2" && hops) depthField.value = hops;
      showView("map");
      loadMap();
    };
    get("result-profile").onclick = () => openQuery(CONSULTAS.findIndex((q) => q.id === "RF-M1"), { mac }, true);
    get("result-profile").hidden = query.id === "RF-M1";
  }
}

get("formulario").addEventListener("submit", (event) => {
  event.preventDefault();
  runQuery();
});
filters.addEventListener("submit", (event) => { event.preventDefault(); loadMap(); });
get("all-nodes").addEventListener("change", () => {
  renderGraph();
  if (mapData && !graph.querySelector('[aria-pressed="true"]')) selectNode(mapData.topology.nodes.find((node) => node.hops === 0));
});
get("center-map").addEventListener("click", () => {
  const viewport = get("graph-scroll");
  const node = graph.querySelector('[aria-pressed="true"]');
  viewport.scrollTo(
    node ? node.offsetLeft - viewport.clientWidth / 2 : 0,
    node ? node.offsetTop - viewport.clientHeight / 2 : 0,
  );
});
get("show-map").addEventListener("click", () => showView("map"));
get("show-results").addEventListener("click", () => showView("results"));
get("show-profile").addEventListener("click", () => setInspectorView("profile"));
get("show-events").addEventListener("click", () => setInspectorView("events"));
new ResizeObserver(() => { if (visibleView === "map") renderGraph(); }).observe(get("graph-scroll"));

openQuery(CONSULTAS.findIndex((q) => q.id === "RF-D2"));
showView("map");
loadMap();
