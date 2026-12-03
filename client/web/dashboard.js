"use strict";

const get = (id) => document.getElementById(id);
const filters = get("map-filters");
const graph = get("graph");
const originField = filters.elements.mac;
const depthField = filters.elements.hops;
const destinationField = filters.elements.db;
const svgNS = "http://www.w3.org/2000/svg";
const nodeTypes = { Device: "Equipo", Server: "Servidor", Database: "Base de datos" };
const icons = {
  Device: '<rect x="3" y="4" width="18" height="13" rx="2"/><path d="M8 21h8m-4-4v4"/>',
  Server: '<rect x="3" y="3" width="18" height="8" rx="2"/><rect x="3" y="13" width="18" height="8" rx="2"/><path d="M7 7h1m-1 10h1m7-10h2m-2 10h2"/>',
  Database: '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 4 16 4 16 0V5M4 12c0 4 16 4 16 0"/>',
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
let inspectorView = "events";

function icon(type) {
  const svg = document.createElementNS(svgNS, "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  svg.innerHTML = icons[type] || icons.Device;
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
  for (const id of ["server-count", "database-count", "edge-count"]) get(id).textContent = "—";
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
    get("server-count").textContent = reach.data.servers.length;
    get("database-count").textContent = reach.data.databases.length;
    get("edge-count").textContent = topology.edges.length;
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
    get("route-summary").textContent = selectedRoute.length
      ? `${route.data.hops} saltos hasta ${db}` : `Sin ruta a ${db} dentro del límite`;
    const retainSelection = previousNode && topology.nodes.find((node) =>
      node.id === previousNode.id &&
      (get("all-nodes").checked || selectedRoute.includes(node.id) || alternativeRoute.includes(node.id)));
    selectNode(retainSelection || root);
    renderGraph();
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
  get("map-message").textContent = `${nodes.length} de ${topology.nodes.length} nodos visibles`;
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
    const offset = nodeOffsets.get(node.id);
    positions.set(node.id, { x: 63 + col * stride + (offset?.x || 0), y: top + lane * 126 + (offset?.y || 0) });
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
    if (length < 70) continue;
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
    button.append(circle, el("span", "graph-label", node.name), el("small", "graph-type", nodeTypes[node.type] || node.type));
    button.addEventListener("click", () => {
      selectNode(node);
      if (document.fullscreenElement && matchMedia("(max-width: 850px)").matches) {
        get("inspector").scrollIntoView({ block: "start" });
      }
    });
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
    if (event.severity) {
      row.dataset.severity = event.severity;
      const severityNames = { CRITICAL: "Crítica", HIGH: "Alta", MEDIUM: "Media", LOW: "Baja" };
      row.querySelector("time").append(el("span", "event-severity", severityNames[event.severity] || event.severity));
    }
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
      const details = el("details", "node-profile");
      details.append(el("summary", "", "Ver ficha completa"), renderValor(profile));
      body.append(details);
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

filters.addEventListener("submit", (event) => { event.preventDefault(); loadMap(); });
get("all-nodes").addEventListener("change", () => {
  renderGraph();
  if (mapData && !graph.querySelector('[aria-pressed="true"]')) selectNode(mapData.topology.nodes.find((node) => node.hops === 0));
});
const viewport = get("graph-scroll");
const nodeOffsets = new Map();
let camera = { x: 0, y: 0 };
let gesture = null;
let zoom = 1;
const minZoom = 0.4;
const maxZoom = 3;

function moveCamera(x, y) {
  camera = { x, y };
  graph.style.transform = `translate(${x}px, ${y}px) scale(${zoom})`;
}

function zoomAt(value, clientX, clientY) {
  if (gesture) return;
  const next = Math.min(maxZoom, Math.max(minZoom, value));
  const bounds = graph.getBoundingClientRect();
  const frame = viewport.getBoundingClientRect();
  const x = (clientX ?? frame.left + frame.width / 2) - bounds.left;
  const y = (clientY ?? frame.top + frame.height / 2) - bounds.top;
  const ratio = next / zoom;
  zoom = next;
  moveCamera(camera.x + x * (1 - ratio), camera.y + y * (1 - ratio));
  get("zoom-reset").textContent = `${Math.round(zoom * 100)} %`;
  get("zoom-out").disabled = zoom <= minZoom;
  get("zoom-in").disabled = zoom >= maxZoom;
}
get("zoom-in").addEventListener("click", () => zoomAt(zoom * 1.25));
get("zoom-out").addEventListener("click", () => zoomAt(zoom / 1.25));
get("zoom-reset").addEventListener("click", () => zoomAt(1));
viewport.addEventListener("wheel", (event) => {
  event.preventDefault();
  const unit = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? viewport.clientHeight : 1;
  zoomAt(zoom * Math.exp(-event.deltaY * unit * 0.002), event.clientX, event.clientY);
}, { passive: false });

viewport.addEventListener("pointerdown", (event) => {
  if (!event.isPrimary || event.button !== 0) return;
  const nodeId = event.target.closest(".graph-node")?.dataset.node;
  const origin = nodeId ? nodeOffsets.get(nodeId) || { x: 0, y: 0 } : camera;
  gesture = { id: event.pointerId, nodeId, origin, x: event.clientX, y: event.clientY, dragged: false };
});
viewport.addEventListener("pointermove", (event) => {
  if (!gesture || event.pointerId !== gesture.id) return;
  const dx = event.clientX - gesture.x;
  const dy = event.clientY - gesture.y;
  if (!gesture.dragged) {
    if (Math.hypot(dx, dy) < 5) return;
    gesture.dragged = true;
    viewport.setPointerCapture(event.pointerId);
    viewport.classList.add("is-dragging");
  }
  const divisor = gesture.nodeId ? zoom : 1;
  const x = gesture.origin.x + dx / divisor;
  const y = gesture.origin.y + dy / divisor;
  if (gesture.nodeId) {
    nodeOffsets.set(gesture.nodeId, { x, y });
    renderGraph();
  } else {
    moveCamera(x, y);
  }
});
function endGesture(event) {
  if (gesture?.id !== event.pointerId) return;
  gesture = null;
  viewport.classList.remove("is-dragging");
}
window.addEventListener("pointerup", endGesture);
window.addEventListener("pointercancel", endGesture);
viewport.addEventListener("lostpointercapture", (event) => {
  if (event.target === viewport) endGesture(event);
});
get("center-map").addEventListener("click", () => {
  const node = graph.querySelector('[aria-pressed="true"] .graph-node__circle');
  if (!node) return;
  const target = node.getBoundingClientRect();
  const frame = viewport.getBoundingClientRect();
  moveCamera(camera.x + frame.left + frame.width / 2 - target.left - target.width / 2,
    camera.y + frame.top + frame.height / 2 - target.top - target.height / 2);
});
const fullscreenButton = get("fullscreen-map");
fullscreenButton.hidden = !document.fullscreenEnabled;
fullscreenButton.addEventListener("click", async () => {
  try {
    if (document.fullscreenElement) await document.exitFullscreen();
    else await get("incident-workspace").requestFullscreen();
  } catch {
    get("map-message").textContent = "El navegador no pudo cambiar a pantalla completa.";
  }
});
document.addEventListener("fullscreenchange", () => {
  const active = document.fullscreenElement === get("incident-workspace");
  fullscreenButton.textContent = active ? "Salir de pantalla completa" : "Pantalla completa";
  fullscreenButton.setAttribute("aria-pressed", String(active));
});
get("show-profile").addEventListener("click", () => setInspectorView("profile"));
get("show-events").addEventListener("click", () => setInspectorView("events"));
new ResizeObserver(renderGraph).observe(get("graph-scroll"));
loadMap();
