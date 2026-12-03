/*
 * Cliente web de la plataforma: las 24 consultas (Cassandra, MongoDB y Dgraph).
 *
 * La página la sirve el mismo servidor Falcon en /ui/, así que las peticiones
 * van al mismo origen (fetch("/api/...")) y no hay problemas de CORS.
 *
 * Igual que el cliente de consola: cada consulta es un objeto con su ruta y sus
 * campos. Una sola función arma la URL, hace el GET y muestra el resultado.
 */

// ---------------------------------------------------------------------------
// Valores del caso demo (los mismos en las 3 bases)
// ---------------------------------------------------------------------------
const MAC = "AA:BB:CC:00:11:22";   // PC-104
const IP = "192.168.1.45";
const USUARIO = "jperez";
const DIA = "2026-11-01";
const MES = "2026-11";

const SEVERIDADES = ["LOW", "MEDIUM", "HIGH", "CRITICAL"];
const BASES_DATOS = ["payroll_db", "finance_db", "hr_records", "erp_db",
                     "backup_catalog", "metrics_db", "dev_db", "web_content"];

// ---------------------------------------------------------------------------
// Las 24 consultas
// ---------------------------------------------------------------------------
// Cada campo:
//   nombre   -> nombre del parámetro en la API
//   etiqueta -> texto del formulario
//   valor    -> valor del caso demo (vacío = opcional)
//   en       -> "ruta" (va dentro de la URL, entre {llaves}) o "query" (después del ?)
//   tipo     -> tipo del <input> (text, date, time, month, datetime-local, number) o "select"
//   opciones -> para los select; "" = sin filtro
//   opcional -> si está vacío no se manda

const CONSULTAS = [
  // ----- Cassandra -----
  { bd: "cassandra", id: "RF-C1", nombre: "Tráfico de un dispositivo",
    descripcion: "Eventos de red de un dispositivo en un día y rango de horas, del más reciente al más antiguo.",
    ruta: "/api/cassandra/devices/{mac}/traffic",
    campos: [
      { nombre: "mac", etiqueta: "MAC del dispositivo", valor: MAC, en: "ruta" },
      { nombre: "date", etiqueta: "Día", valor: DIA, en: "query", tipo: "date" },
      { nombre: "start", etiqueta: "Hora inicio", valor: "10:00", en: "query", tipo: "time" },
      { nombre: "end", etiqueta: "Hora fin", valor: "10:10", en: "query", tipo: "time" },
    ] },
  { bd: "cassandra", id: "RF-C2", nombre: "Conexiones recibidas por un servidor",
    descripcion: "Quién se conectó a un activo crítico (por IP destino) en un día y rango de horas.",
    ruta: "/api/cassandra/servers/{ip}/connections",
    campos: [
      { nombre: "ip", etiqueta: "IP del servidor", valor: "10.0.5.20", en: "ruta" },
      { nombre: "date", etiqueta: "Día", valor: DIA, en: "query", tipo: "date" },
      { nombre: "start", etiqueta: "Hora inicio", valor: "10:00", en: "query", tipo: "time" },
      { nombre: "end", etiqueta: "Hora fin", valor: "11:00", en: "query", tipo: "time" },
    ] },
  { bd: "cassandra", id: "RF-C3", nombre: "Destinos distintos en 5 minutos",
    descripcion: "Cuántos y cuáles destinos distintos contactó un dispositivo en una ventana de 5 minutos (detección de escaneo).",
    ruta: "/api/cassandra/devices/{mac}/destinations",
    campos: [
      { nombre: "mac", etiqueta: "MAC del dispositivo", valor: MAC, en: "ruta" },
      { nombre: "timestamp", etiqueta: "Fecha y hora", valor: "2026-11-01T10:07", en: "query", tipo: "datetime-local" },
      { nombre: "threshold", etiqueta: "Umbral de escaneo", valor: "", en: "query", tipo: "number", opcional: true },
    ] },
  { bd: "cassandra", id: "RF-C4", nombre: "Inicios de sesión de un usuario",
    descripcion: "Historial de inicios de sesión, exitosos y fallidos, de un usuario durante un mes.",
    ruta: "/api/cassandra/users/{username}/logins",
    campos: [
      { nombre: "username", etiqueta: "Usuario", valor: USUARIO, en: "ruta" },
      { nombre: "month", etiqueta: "Mes", valor: MES, en: "query", tipo: "month" },
    ] },
  { bd: "cassandra", id: "RF-C5", nombre: "Inicios de sesión fallidos desde una IP",
    descripcion: "Intentos fallidos originados desde una IP durante un día (fuerza bruta).",
    ruta: "/api/cassandra/ips/{ip}/failed-logins",
    campos: [
      { nombre: "ip", etiqueta: "IP de origen", valor: IP, en: "ruta" },
      { nombre: "date", etiqueta: "Día", valor: DIA, en: "query", tipo: "date" },
    ] },
  { bd: "cassandra", id: "RF-C6", nombre: "Alertas del día",
    descripcion: "Todas las alertas de seguridad de un día, de la más reciente a la más antigua.",
    ruta: "/api/cassandra/alerts",
    campos: [
      { nombre: "date", etiqueta: "Día", valor: DIA, en: "query", tipo: "date" },
    ] },
  { bd: "cassandra", id: "RF-C7", nombre: "Alertas por severidad",
    descripcion: "Alertas de un día filtradas por severidad (triage).",
    ruta: "/api/cassandra/alerts/{severity}",
    campos: [
      { nombre: "severity", etiqueta: "Severidad", valor: "CRITICAL", en: "ruta", tipo: "select", opciones: SEVERIDADES },
      { nombre: "date", etiqueta: "Día", valor: DIA, en: "query", tipo: "date" },
    ] },
  { bd: "cassandra", id: "RF-C8", nombre: "Alertas de un dispositivo",
    descripcion: "Línea de tiempo de las alertas de un dispositivo durante un mes.",
    ruta: "/api/cassandra/devices/{mac}/alerts",
    campos: [
      { nombre: "mac", etiqueta: "MAC del dispositivo", valor: MAC, en: "ruta" },
      { nombre: "month", etiqueta: "Mes", valor: MES, en: "query", tipo: "month" },
    ] },

  // ----- MongoDB -----
  { bd: "mongo", id: "RF-M1", nombre: "Ficha de un dispositivo",
    descripcion: "Responsable, sistema operativo, software instalado y configuración de seguridad.",
    ruta: "/api/mongo/devices/{mac}",
    campos: [{ nombre: "mac", etiqueta: "MAC del dispositivo", valor: MAC, en: "ruta" }] },
  { bd: "mongo", id: "RF-M2", nombre: "Usuario con sus dispositivos",
    descripcion: "Información de un usuario junto con todos los dispositivos que tiene asignados.",
    ruta: "/api/mongo/users/{username}/devices",
    campos: [{ nombre: "username", etiqueta: "Usuario", valor: USUARIO, en: "ruta" }] },
  { bd: "mongo", id: "RF-M3", nombre: "Vulnerabilidades de un dispositivo",
    descripcion: "Vulnerabilidades conocidas del software instalado, ordenadas por puntaje CVSS.",
    ruta: "/api/mongo/devices/{mac}/vulnerabilities",
    campos: [{ nombre: "mac", etiqueta: "MAC del dispositivo", valor: MAC, en: "ruta" }] },
  { bd: "mongo", id: "RF-M4", nombre: "Dispositivos afectados por un CVE",
    descripcion: "Dispositivos con software afectado por un CVE específico.",
    ruta: "/api/mongo/vulnerabilities/{cve_id}/devices",
    campos: [{ nombre: "cve_id", etiqueta: "CVE", valor: "CVE-2022-3602", en: "ruta" }] },
  { bd: "mongo", id: "RF-M5", nombre: "Críticos con parche desactualizado",
    descripcion: "Dispositivos de criticidad alta o crítica cuyo último parche es anterior a una fecha.",
    ruta: "/api/mongo/unpatched-devices",
    campos: [{ nombre: "before", etiqueta: "Parche anterior a", valor: "2026-09-01", en: "query", tipo: "date" }] },
  { bd: "mongo", id: "RF-M6", nombre: "Malware por indicador de compromiso",
    descripcion: "Malware conocido asociado a una IP, hash o dominio.",
    ruta: "/api/mongo/malware",
    campos: [{ nombre: "ioc", etiqueta: "IP, hash o dominio", valor: "185.220.101.4", en: "query" }] },
  { bd: "mongo", id: "RF-M7", nombre: "Detalle de un incidente",
    descripcion: "Incidente con sus dispositivos afectados, vulnerabilidades y malware relacionados.",
    ruta: "/api/mongo/incidents/{incident_id}",
    campos: [{ nombre: "incident_id", etiqueta: "Folio", valor: "INC-482", en: "ruta" }] },
  { bd: "mongo", id: "RF-M8", nombre: "Indicadores mensuales de incidentes",
    descripcion: "Número de incidentes por severidad y estado, y tiempo promedio de resolución.",
    ruta: "/api/mongo/stats/incidents",
    campos: [
      { nombre: "year", etiqueta: "Año", valor: "2026", en: "query", tipo: "number" },
      { nombre: "month", etiqueta: "Mes (1-12)", valor: "11", en: "query", tipo: "number" },
    ] },

  // ----- Dgraph -----
  { bd: "dgraph", id: "RF-D1", nombre: "Vecindario de un dispositivo (MAC)",
    descripcion: "Qué usuario usa el dispositivo y a qué servidores se conecta, con puerto y protocolo.",
    ruta: "/api/dgraph/devices/{mac}/neighborhood",
    campos: [{ nombre: "mac", etiqueta: "MAC del dispositivo", valor: MAC, en: "ruta" }] },
  { bd: "dgraph", id: "RF-D1", nombre: "Vecindario de un dispositivo (IP)",
    descripcion: "La misma consulta entrando por IP, cuando la alerta solo trae la dirección.",
    ruta: "/api/dgraph/ips/{ip}/neighborhood",
    campos: [{ nombre: "ip", etiqueta: "IP del dispositivo", valor: IP, en: "ruta" }] },
  { bd: "dgraph", id: "RF-D2", nombre: "Alcance del movimiento lateral",
    descripcion: "Servidores y bases de datos alcanzables desde el dispositivo en N saltos.",
    ruta: "/api/dgraph/devices/{mac}/reach",
    campos: [
      { nombre: "mac", etiqueta: "MAC del dispositivo", valor: MAC, en: "ruta" },
      { nombre: "hops", etiqueta: "Saltos", valor: "3", en: "query", tipo: "select", opciones: ["1", "2", "3", "4", "5"] },
    ] },
  { bd: "dgraph", id: "RF-D3", nombre: "Ruta más corta a una base de datos",
    descripcion: "Camino de ataque más corto desde el dispositivo hasta una base de datos.",
    ruta: "/api/dgraph/devices/{mac}/path",
    campos: [
      { nombre: "mac", etiqueta: "MAC del dispositivo", valor: MAC, en: "ruta" },
      { nombre: "db", etiqueta: "Base de datos", valor: "metrics_db", en: "query", tipo: "select", opciones: BASES_DATOS },
    ] },
  { bd: "dgraph", id: "RF-D4", nombre: "Credenciales compartidas",
    descripcion: "Dispositivos que comparten alguna credencial con el dispositivo comprometido.",
    ruta: "/api/dgraph/devices/{mac}/shared-credentials",
    campos: [{ nombre: "mac", etiqueta: "MAC del dispositivo", valor: MAC, en: "ruta" }] },
  { bd: "dgraph", id: "RF-D5", nombre: "Buscar servidores por patrón",
    descripcion: "Búsqueda por patrón de nombre (índice trigram). Mínimo 3 caracteres.",
    ruta: "/api/dgraph/servers",
    campos: [{ nombre: "pattern", etiqueta: "Patrón", valor: "srv-0", en: "query" }] },
  { bd: "dgraph", id: "RF-D5", nombre: "Usuarios con acceso a un servidor",
    descripcion: "Usuarios con acceso al servidor y su nivel de acceso. Filtros opcionales.",
    ruta: "/api/dgraph/servers/{hostname}/users",
    campos: [
      { nombre: "hostname", etiqueta: "Servidor", valor: "srv-04", en: "ruta" },
      { nombre: "department", etiqueta: "Departamento", valor: "", en: "query", opcional: true },
      { nombre: "privilege_level", etiqueta: "Nivel de privilegio", valor: "", en: "query", tipo: "select",
        opciones: ["", "standard", "admin", "domain_admin"], opcional: true },
    ] },
  { bd: "dgraph", id: "RF-D6", nombre: "Exposición de bases de datos",
    descripcion: "Qué servidores alojan las bases de una clasificación y qué equipos y usuarios llegan a ellos.",
    ruta: "/api/dgraph/databases/exposure",
    campos: [
      { nombre: "classification", etiqueta: "Clasificación", valor: "confidential", en: "query", tipo: "select",
        opciones: ["confidential", "internal", "public"] },
      { nombre: "criticality", etiqueta: "Criticidad del servidor", valor: "", en: "query", tipo: "select",
        opciones: ["", "low", "medium", "high", "critical"], opcional: true },
      { nombre: "device_type", etiqueta: "Tipo de equipo", valor: "", en: "query", tipo: "select",
        opciones: ["", "workstation", "laptop"], opcional: true },
    ] },
  { bd: "dgraph", id: "RF-D7", nombre: "Conectividad por subred",
    descripcion: "Dispositivos de una subred ordenados por el número de servidores a los que se conectan.",
    ruta: "/api/dgraph/subnets/devices",
    campos: [
      { nombre: "cidr", etiqueta: "Subred", valor: "192.168.1.0/24", en: "query", tipo: "select",
        opciones: ["192.168.1.0/24", "192.168.2.0/24", "10.0.5.0/24"] },
      { nombre: "limit", etiqueta: "Cuántos mostrar", valor: "10", en: "query", tipo: "number" },
    ] },
  { bd: "dgraph", id: "RF-D8", nombre: "Credenciales comprometidas",
    descripcion: "Credenciales comprometidas: dueño, dónde están guardadas y a qué servidores dan acceso.",
    ruta: "/api/dgraph/credentials/compromised",
    campos: [
      { nombre: "privilege", etiqueta: "Privilegio", valor: "", en: "query", tipo: "select",
        opciones: ["", "user", "admin", "domain_admin"], opcional: true },
    ] },
];

const BASES = {
  cassandra: { titulo: "Cassandra", pregunta: "¿Qué pasó y cuándo?" },
  mongo: { titulo: "MongoDB", pregunta: "¿Qué sabemos del equipo o usuario?" },
  dgraph: { titulo: "Dgraph", pregunta: "¿Hasta dónde llegó el atacante?" },
};

// Flujo sugerido en la pantalla de inicio: la historia del ataque en 6 consultas
const FLUJO = [
  { paso: "1. Detectar", id: "RF-C3" },
  { paso: "2. Contexto", id: "RF-M1" },
  { paso: "3. Vulnerabilidades", id: "RF-M3" },
  { paso: "4. Alcance", id: "RF-D2" },
  { paso: "5. Ruta de ataque", id: "RF-D3" },
  { paso: "6. Credenciales", id: "RF-D4" },
];

let consultaActual = null;
let ultimaRespuesta = null;
let peticionActual = null;


// ---------------------------------------------------------------------------
// Utilidades
// ---------------------------------------------------------------------------

// Crea un elemento HTML: el("div", "clase", "texto")
function el(etiqueta, clase, texto) {
  const nodo = document.createElement(etiqueta);
  if (clase) nodo.className = clase;
  if (texto !== undefined && texto !== null) nodo.textContent = texto;
  return nodo;
}

// Las fechas ISO ("2026-11-01T10:05:00Z") se muestran más cortas
function formatear(valor) {
  if (valor === null || valor === undefined) return "—";
  if (typeof valor === "boolean") return valor ? "sí" : "no";
  if (typeof valor === "string" && /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/.test(valor)) {
    return valor.replace("T", " ").replace(/(\.\d+)?(Z|\+00:00)?$/, "");
  }
  return String(valor);
}

function esObjeto(valor) {
  return valor !== null && typeof valor === "object" && !Array.isArray(valor);
}


// ---------------------------------------------------------------------------
// Menú lateral y pantalla de inicio
// ---------------------------------------------------------------------------

function construirMenu() {
  const menu = document.getElementById("menu");
  for (const [clave, base] of Object.entries(BASES)) {
    const seccion = el("section", `menu__seccion menu__seccion--${clave}`);
    const titulo = el("h3", "menu__titulo", base.titulo);
    seccion.append(titulo, el("p", "menu__pregunta", base.pregunta));

    CONSULTAS.forEach((consulta, indice) => {
      if (consulta.bd !== clave) return;
      const boton = el("button", "menu__opcion");
      boton.type = "button";
      boton.dataset.indice = indice;
      boton.append(el("span", "menu__id", consulta.id), el("span", "", consulta.nombre));
      boton.addEventListener("click", () => seleccionar(indice));
      seccion.append(boton);
    });
    menu.append(seccion);
  }

  const flujo = document.getElementById("flujo");
  for (const { paso, id } of FLUJO) {
    const indice = CONSULTAS.findIndex((consulta) => consulta.id === id);
    const consulta = CONSULTAS[indice];
    const boton = el("button", `flujo__paso flujo__paso--${consulta.bd}`);
    boton.type = "button";
    boton.append(el("span", "flujo__numero", paso), el("span", "flujo__id", consulta.id),
                 el("span", "", consulta.nombre));
    boton.addEventListener("click", () => seleccionar(indice, true));
    flujo.append(boton);
  }
}

// Muestra el formulario de una consulta (y la ejecuta si ejecutar = true)
function seleccionar(indice, ejecutar = false) {
  peticionActual?.abort();
  consultaActual = CONSULTAS[indice];

  document.querySelectorAll(".menu__opcion").forEach((boton) => {
    boton.classList.toggle("menu__opcion--activa", Number(boton.dataset.indice) === indice);
  });
  document.getElementById("inicio").hidden = true;
  document.getElementById("consulta").hidden = false;
  document.getElementById("resultado").hidden = true;

  const etiqueta = document.getElementById("consulta-id");
  etiqueta.textContent = consultaActual.id;
  etiqueta.className = `etiqueta etiqueta--${consultaActual.bd}`;
  document.getElementById("consulta-nombre").textContent = consultaActual.nombre;
  document.getElementById("consulta-descripcion").textContent = consultaActual.descripcion;

  const campos = document.getElementById("campos");
  campos.replaceChildren();
  for (const campo of consultaActual.campos) {
    const contenedor = el("label", "campo");
    const texto = campo.opcional ? `${campo.etiqueta} (opcional)` : campo.etiqueta;
    contenedor.append(el("span", "campo__etiqueta", texto));

    let entrada;
    if (campo.tipo === "select") {
      entrada = el("select");
      for (const opcion of campo.opciones) {
        const elemento = el("option", "", opcion === "" ? "— sin filtro —" : opcion);
        elemento.value = opcion;
        entrada.append(elemento);
      }
    } else {
      entrada = el("input");
      entrada.type = campo.tipo || "text";
    }
    entrada.name = campo.nombre;
    entrada.value = campo.valor;
    entrada.required = !campo.opcional;
    contenedor.append(entrada);
    campos.append(contenedor);
  }

  if (ejecutar) consultar();
}


// ---------------------------------------------------------------------------
// Petición al servidor
// ---------------------------------------------------------------------------

function armarUrl(consulta) {
  const formulario = document.getElementById("formulario");
  let ruta = consulta.ruta;
  const params = new URLSearchParams();

  for (const campo of consulta.campos) {
    const valor = formulario.elements[campo.nombre].value.trim();
    if (campo.en === "ruta") {
      // encodeURIComponent convierte caracteres especiales; los ":" de la MAC se dejan legibles
      ruta = ruta.replace(`{${campo.nombre}}`, encodeURIComponent(valor).replaceAll("%3A", ":"));
    } else if (valor !== "") {
      params.append(campo.nombre, valor);
    }
  }
  const query = params.toString().replaceAll("%3A", ":").replaceAll("%2F", "/");
  return query ? `${ruta}?${query}` : ruta;
}

async function consultar() {
  peticionActual?.abort();
  const peticion = new AbortController();
  peticionActual = peticion;
  const url = armarUrl(consultaActual);
  const inicio = performance.now();
  let codigo;
  let datos;

  try {
    const respuesta = await fetch(url, { signal: peticion.signal });
    codigo = respuesta.status;
    datos = await respuesta.json();
  } catch (error) {
    if (peticion.signal.aborted) return;
    codigo = 0;
    datos = { title: "Sin conexión", description: "No se pudo conectar al servidor. ¿Está corriendo uvicorn?" };
  }
  if (peticionActual !== peticion || peticion.signal.aborted) return;
  const milisegundos = Math.round(performance.now() - inicio);
  mostrarResultado(url, codigo, datos, milisegundos);
}


// ---------------------------------------------------------------------------
// Resultado
// ---------------------------------------------------------------------------

function mostrarResultado(url, codigo, datos, milisegundos) {
  ultimaRespuesta = datos;
  document.getElementById("resultado").hidden = false;
  document.getElementById("resultado-url").textContent = `GET ${url}`;

  const etiquetaCodigo = document.getElementById("resultado-codigo");
  etiquetaCodigo.textContent = codigo ? `HTTP ${codigo}` : "Sin conexión";
  etiquetaCodigo.className = `codigo ${codigo === 200 ? "codigo--ok" : "codigo--error"}`;
  document.getElementById("resultado-tiempo").textContent = `${milisegundos} ms`;

  document.getElementById("vista-json").textContent = JSON.stringify(datos, null, 2);

  const vista = document.getElementById("vista-tabla");
  vista.replaceChildren();
  if (codigo !== 200) {
    vista.append(el("p", "error", datos.description || datos.title || "Error"));
  } else {
    vista.append(renderRespuesta(datos));
  }
  cambiarVista("tabla");
}

// Las respuestas de Cassandra y Dgraph vienen como {requirement, ..., count, data};
// las de MongoDB vienen directas. Aquí se muestran las dos formas.
function renderRespuesta(datos) {
  const contenedor = el("div");

  if (esObjeto(datos) && "data" in datos) {
    // resumen: los valores simples del "sobre" (requirement, mac_address, count...)
    const resumen = el("div", "resumen");
    for (const [clave, valor] of Object.entries(datos)) {
      if (clave === "data" || esObjeto(valor) || Array.isArray(valor) || valor === null) continue;
      const chip = el("span", "chip");
      chip.append(el("span", "chip__clave", clave), el("span", "", formatear(valor)));
      resumen.append(chip);
    }
    contenedor.append(resumen);
    datos = datos.data;
  } else if (Array.isArray(datos)) {
    const resumen = el("div", "resumen");
    const chip = el("span", "chip");
    chip.append(el("span", "chip__clave", "count"), el("span", "", String(datos.length)));
    resumen.append(chip);
    contenedor.append(resumen);
  }

  // Vista especial para RF-D3: la ruta como cadena de nodos
  if (esObjeto(datos) && Array.isArray(datos.path)) {
    contenedor.append(renderRuta(datos));
  }

  contenedor.append(renderValor(datos));
  return contenedor;
}

// Muestra cualquier valor JSON: objeto -> lista clave/valor, lista de objetos -> tabla
function renderValor(valor) {
  if (Array.isArray(valor)) {
    if (valor.length === 0) return el("span", "vacio", "sin resultados");
    // lista de objetos con un solo campo simple (ej. [{username: "jperez"}]) -> "jperez, ..."
    const unCampo = valor.every((v) => esObjeto(v) && Object.keys(v).length === 1
                                       && !esObjeto(Object.values(v)[0]) && !Array.isArray(Object.values(v)[0]));
    if (unCampo) return el("span", "", valor.map((v) => formatear(Object.values(v)[0])).join(", "));
    if (valor.every(esObjeto)) return renderTabla(valor);
    return el("span", "", valor.map(formatear).join(", "));
  }
  if (esObjeto(valor)) {
    const lista = el("dl", "detalle");
    for (const [clave, interno] of Object.entries(valor)) {
      lista.append(el("dt", "", clave));
      const dd = el("dd");
      dd.append(renderValor(interno));
      lista.append(dd);
    }
    return lista;
  }
  return el("span", "", formatear(valor));
}

function renderTabla(filas) {
  // columnas = todas las llaves que aparecen, en el orden en que aparecen
  const columnas = [];
  for (const fila of filas) {
    for (const clave of Object.keys(fila)) {
      if (!columnas.includes(clave)) columnas.push(clave);
    }
  }

  const tabla = el("table", "tabla");
  const encabezado = el("tr");
  for (const columna of columnas) encabezado.append(el("th", "", columna));
  const thead = el("thead");
  thead.append(encabezado);
  tabla.append(thead);

  const cuerpo = el("tbody");
  for (const fila of filas) {
    const tr = el("tr");
    for (const columna of columnas) {
      const td = el("td");
      td.append(renderValor(fila[columna]));
      tr.append(td);
    }
    cuerpo.append(tr);
  }
  tabla.append(cuerpo);

  const desplazable = el("div", "tabla__contenedor");
  desplazable.append(tabla);
  return desplazable;
}

function renderRuta(datos) {
  const ruta = el("div", "ruta");
  if (!datos.found) {
    ruta.append(el("span", "vacio", "No hay ruta entre el dispositivo y la base de datos."));
    return ruta;
  }
  datos.path.forEach((paso) => {
    if (paso.via) ruta.append(el("span", "ruta__arista", paso.via));
    const nodo = el("span", `ruta__nodo ruta__nodo--${paso.type.toLowerCase()}`);
    nodo.append(el("span", "ruta__tipo", paso.type), el("span", "", paso.name));
    ruta.append(nodo);
  });
  ruta.append(el("span", "ruta__saltos", `${datos.hops} saltos`));
  return ruta;
}

function cambiarVista(vista) {
  document.querySelectorAll(".pestana").forEach((boton) => {
    boton.classList.toggle("pestana--activa", boton.dataset.vista === vista);
  });
  document.getElementById("vista-tabla").hidden = vista !== "tabla";
  document.getElementById("vista-json").hidden = vista !== "json";
}


// ---------------------------------------------------------------------------
// Estado del servidor
// ---------------------------------------------------------------------------

async function revisarServidor() {
  const estado = document.getElementById("estado");
  try {
    const respuesta = await fetch("/");
    const datos = await respuesta.json();
    estado.textContent = `Servidor conectado · ${datos.servicios.length} servicios`;
    estado.className = "estado estado--ok";
  } catch (error) {
    estado.textContent = "Servidor sin conexión";
    estado.className = "estado estado--error";
  }
}


// ---------------------------------------------------------------------------
// Inicio
// ---------------------------------------------------------------------------

document.querySelectorAll(".pestana").forEach((boton) => {
  boton.addEventListener("click", () => cambiarVista(boton.dataset.vista));
});

if (!document.body.classList.contains("dashboard")) {
  document.getElementById("formulario").addEventListener("submit", (evento) => {
    evento.preventDefault();
    consultar();
  });
  construirMenu();
  revisarServidor();
}
