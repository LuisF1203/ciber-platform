# iteso-bdnr-final-project-template

Plantilla (template) para el proyecto final de la materia de **Bases de Datos No Relacionales (BDNR)** en ITESO.

---

## Integrantes del Equipo

| Nombre | Expediente |
| :--- | :--- |
| *Nombre Completo 1* | *XXXXXX* |
| *Nombre Completo 2* | *XXXXXX* |
| *Nombre Completo 3* | *XXXXXX* |

---

## Descripción del Proyecto

Descripción general del proyecto, expresado en 2 párrafos.

---

## Flujo de Trabajo (Workflow)

Requisitos: Docker Desktop y Python 3.11.

0. **Levantar las bases de datos y preparar Python:**
   ```bash
   docker compose up -d
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```
   - *Detalles:* Cassandra tarda alrededor de 1 minuto en arrancar.

1. **Inserción / Carga de Datos:**
   - *Comando / Script:* `cd data/seeders && python seed.py` (todas las bases), o `python seed.py cassandra` / `python seed.py mongo` / `python seed.py dgraph`
   - *Detalles (Cassandra):* Crea el keyspace `ciber_platform` y las 8 tablas (`data/schema/cassandra_schema.cql`) y carga datos sintéticos generados con semilla fija (`generator.py`), por lo que siempre son los mismos. Se puede correr varias veces: vacía las tablas antes de cargar.
   - *Detalles (MongoDB):* Crea las colecciones `users`, `devices`, `vulnerabilities`, `malware` e `incidents` con validadores e índices, y carga datos sintéticos con semilla fija. También vacía las colecciones antes de cargar.
   - *Detalles (Dgraph):* Borra todo (`drop_all`), aplica el esquema (`data/schema/dgraph_schema.dql`) y carga el grafo: usuarios, dispositivos y servidores de `generator.py` (los mismos que Cassandra), más subredes, bases de datos y credenciales. Las aristas `connects_to` y `communicates_with` se obtienen de la misma telemetría que carga Cassandra (una arista por cada conexión `ALLOW`). Se puede correr varias veces.

2. **Ejecución del Servidor / Backend:**
   - *Comando:* `cd server && uvicorn app:app --port 8001`
   - *Detalles:* Levanta la API REST (Falcon) en `http://localhost:8001`.

   **Endpoints de Cassandra** (caso demo: dispositivo `AA:BB:CC:00:11:22` / PC-104, usuario `jperez`, IP `192.168.1.45`, día `2026-11-01`):

   | RF | Endpoint | Ejemplo |
   | :--- | :--- | :--- |
   | RF-C1 | `/api/cassandra/devices/<mac>/traffic?date&start&end` | `/api/cassandra/devices/AA:BB:CC:00:11:22/traffic?date=2026-11-01&start=10:00&end=10:10` |
   | RF-C2 | `/api/cassandra/servers/<ip>/connections?date&start&end` | `/api/cassandra/servers/10.0.5.20/connections?date=2026-11-01&start=10:00&end=11:00` |
   | RF-C3 | `/api/cassandra/devices/<mac>/destinations?timestamp&threshold` | `/api/cassandra/devices/AA:BB:CC:00:11:22/destinations?timestamp=2026-11-01T10:07` |
   | RF-C4 | `/api/cassandra/users/<username>/logins?month` | `/api/cassandra/users/jperez/logins?month=2026-11` |
   | RF-C5 | `/api/cassandra/ips/<ip>/failed-logins?date` | `/api/cassandra/ips/192.168.1.45/failed-logins?date=2026-11-01` |
   | RF-C6 | `/api/cassandra/alerts?date` | `/api/cassandra/alerts?date=2026-11-01` |
   | RF-C7 | `/api/cassandra/alerts/<severidad>?date` | `/api/cassandra/alerts/CRITICAL?date=2026-11-01` |
   | RF-C8 | `/api/cassandra/devices/<mac>/alerts?month` | `/api/cassandra/devices/AA:BB:CC:00:11:22/alerts?month=2026-11` |

   **Endpoints de MongoDB:**

   | RF | Endpoint | Ejemplo |
   | :--- | :--- | :--- |
   | RF-M1 | `/api/mongo/devices/<mac>` | `/api/mongo/devices/AA:BB:CC:00:11:22` |
   | RF-M2 | `/api/mongo/users/<username>/devices` | `/api/mongo/users/jperez/devices` |
   | RF-M3 | `/api/mongo/devices/<mac>/vulnerabilities` | `/api/mongo/devices/AA:BB:CC:00:11:22/vulnerabilities` |
   | RF-M4 | `/api/mongo/vulnerabilities/<cve_id>/devices` | `/api/mongo/vulnerabilities/CVE-2021-44228/devices` |
   | RF-M5 | `/api/mongo/unpatched-devices?before` | `/api/mongo/unpatched-devices?before=2026-09-01` |
   | RF-M6 | `/api/mongo/malware?ioc` | `/api/mongo/malware?ioc=185.220.101.4` |
   | RF-M7 | `/api/mongo/incidents/<incident_id>` | `/api/mongo/incidents/INC-482` |
   | RF-M8 | `/api/mongo/stats/incidents?year&month` | `/api/mongo/stats/incidents?year=2026&month=10` |

   **Endpoints de Dgraph:**

   | RF | Endpoint | Ejemplo |
   | :--- | :--- | :--- |
   | RF-D1 | `/api/dgraph/devices/<mac>/neighborhood` | `/api/dgraph/devices/AA:BB:CC:00:11:22/neighborhood` |
   | RF-D1 (por IP) | `/api/dgraph/ips/<ip>/neighborhood` | `/api/dgraph/ips/192.168.1.45/neighborhood` |
   | RF-D2 | `/api/dgraph/devices/<mac>/reach?hops` | `/api/dgraph/devices/AA:BB:CC:00:11:22/reach?hops=3` |
   | RF-D3 | `/api/dgraph/devices/<mac>/path?db` | `/api/dgraph/devices/AA:BB:CC:00:11:22/path?db=payroll_db` |
   | RF-D4 | `/api/dgraph/devices/<mac>/shared-credentials` | `/api/dgraph/devices/AA:BB:CC:00:11:22/shared-credentials` |
   | RF-D5 (buscar servidor) | `/api/dgraph/servers?pattern` | `/api/dgraph/servers?pattern=srv-0` |
   | RF-D5 | `/api/dgraph/servers/<hostname>/users?department&privilege_level` | `/api/dgraph/servers/srv-04/users?department=Finanzas` |
   | RF-D6 | `/api/dgraph/databases/exposure?classification&criticality&device_type` | `/api/dgraph/databases/exposure?classification=confidential&device_type=laptop` |
   | RF-D7 | `/api/dgraph/subnets/devices?cidr&limit` | `/api/dgraph/subnets/devices?cidr=192.168.1.0/24&limit=10` |
   | RF-D8 | `/api/dgraph/credentials/compromised?privilege` | `/api/dgraph/credentials/compromised?privilege=domain_admin` |

   *Prueba de los endpoints de Dgraph* (con los datos cargados y el servidor corriendo): `python tests/test_dgraph.py` → revisa los 8 requerimientos y los casos de error (26 pruebas).

3. **Ejecución de Consultas y Cliente:**
   - *Comando / Interfaz:* `python client/menu.py` (desde la raíz, con el servidor corriendo). Menú de consola; solo usa la librería estándar de Python.
   - *Detalles:* El menú principal tiene una opción por base de datos y cada una abre un submenú con sus 8 requerimientos (más dos variantes de Dgraph: RF-D1 por IP y la búsqueda de servidores de RF-D5). Cada consulta pide sus parámetros mostrando entre corchetes el valor del caso demo (PC-104 / `AA:BB:CC:00:11:22`, `jperez`, `2026-11-01`…): **Enter usa ese valor**. Después muestra la URL del endpoint que se llamó, el código HTTP y la respuesta en JSON. Los parámetros opcionales (filtros de Dgraph) se omiten con Enter. Si el servidor está en otro puerto: `API_URL=http://localhost:8011 python client/menu.py`.

   ```text
   ================================================================
      PLATAFORMA DE DETECCIÓN E INVESTIGACIÓN DE AMENAZAS
   ================================================================
     1. Cassandra  — ¿qué pasó y cuándo?
     2. MongoDB    — ¿qué sabemos de este equipo o usuario?
     3. Dgraph     — ¿hasta dónde llegó el atacante?
     0. Salir

   Opción: 3
   ...
   RF-D3 — Ruta más corta hacia una base de datos
     MAC del dispositivo [AA:BB:CC:00:11:22]:
     Base de datos destino [metrics_db]:

   GET http://localhost:8001/api/dgraph/devices/AA:BB:CC:00:11:22/path?db=metrics_db
   [HTTP 200]
   { ... }
   ```

   Flujo de investigación sugerido (caso demo): **Cassandra** RF-C3 (PC-104 contactó 30 destinos en 5 minutos) → **MongoDB** RF-M1 y RF-M3 (ficha y vulnerabilidades del equipo) → **Dgraph** RF-D2, RF-D3 y RF-D4 (alcance, ruta de ataque y credenciales compartidas).

---

## Estructura del Repositorio

```text
iteso-bdnr-final-project-template/
├── data/
│   ├── data1.csv
│   ├── data2.csv
│   ├── dataX.csv
│   ├── schema/
│   │   ├── cassandra_schema.cql        # Keyspace y tablas de Cassandra
│   │   └── dgraph_schema.dql           # Predicados, índices y tipos de Dgraph
│   └── seeders/                        # Se extraen datos de un csv o se generan datos sintéticos.
│       ├── generator.py             
│       ├── cassandra_seeder.py
│       ├── mongo_seeder.py
│       ├── dgraph_seeder.py
│       ├── chroma_seeder.py          
│       └── seed.py                   
│
├── client/
│   └── menu.py                         # Cliente de consola con las 24 consultas
│
├── server/
│   ├── app.py                          # Punto de entrada
│   └── db/
│       ├── cassandra_db.py             # Conexión a Cassandra
│       ├── mongo_db.py                 # Conexión a MongoDB
│       ├── dgraph_db.py                # Conexión a Dgraph
│       ├── chroma_db.py                # EXTRA: Conexión a ChromaDB
│       │
│       └── services/                   # Un servicio por cada base de datos.
│           ├── cassandra_service/
│           │   ├── model.py            # Consultas en CQL
│           │   └── resources.py        # Endpoints del servicio de Cassandra
│           ├── mongo_service/
│           │   ├── model.py            # Consultas en MQL
│           │   └── resources.py        # Endpoints del servicio de MongoDB
│           ├── dgraph_service/
│           │   ├── model.py            # Consultas en DQL
│           │   └── resources.py        # Endpoints del servicio de Dgraph
│           ├── chroma_service/         # EXTRA
│           │   ├── model.py         
│           │   └── resources.py      
│           └── extra_service/          # EXTRA: Servicio que utilice bases de datos combinadas.
│               ├── model.py          
│               └── resources.py
│
├── tests/
│   └── test_dgraph.py                  # Prueba de punta a punta de los endpoints de Dgraph
│
├── README.md                           # Descripción del proyecto.
└── requirements.txt                    # cassandra-driver, pymongo, pydgraph, ...
```

## Requisitos y Configuración

1. **Crear entorno virtual**:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```

2. **Instalar dependencias**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Cargar datos (seeders)**:
   ```bash
   python data/seeders/seed.py
   ```

4. **Iniciar servidor**:
   ```bash
   cd server && uvicorn app:app --port 8001
   ```

5. **Iniciar cliente**:
   ```bash
   python client/menu.py
   ```
