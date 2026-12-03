"""Servidor de la API con Falcon.
Uso (desde la carpeta server): uvicorn app:app --port 8001"""
import json
import os
from datetime import date, datetime
from pathlib import Path
from uuid import UUID

import falcon
import falcon.asgi
import falcon.media

from db.services.cassandra_service.resources import (
    AlertsByDateResource,
    AlertsBySeverityResource,
    DeviceAlertsResource,
    DeviceDestinationsResource,
    DeviceTrafficResource,
    FailedLoginsResource,
    ServerConnectionsResource,
    UserLoginsResource,
)
from db.services.mongo_service import resources as mongo_resources
from db.services.dgraph_service.resources import (
    CompromisedCredentialsResource,
    DatabaseExposureResource,
    DeviceNeighborhoodResource,
    DeviceReachResource,
    DgraphHealthResource,
    IpNeighborhoodResource,
    ServerSearchResource,
    ServerUsersResource,
    SharedCredentialsResource,
    ShortestPathResource,
    SubnetDevicesResource,
)


def convertir_a_json(valor):
    # fechas y uuid se pasan a texto
    if isinstance(valor, datetime) or isinstance(valor, date):
        return valor.isoformat()
    if isinstance(valor, UUID):
        return str(valor)
    return str(valor)


def a_json(datos):
    return json.dumps(datos, default=convertir_a_json, ensure_ascii=False)


class InicioResource:
    async def on_get(self, req, resp):
        resp.media = {"status": "ok", "servicios": ["/api/cassandra", "/api/mongo", "/api/dgraph"]}


async def manejar_error(req, resp, error, params):
    # errores que no son HTTP (ej. una base de datos apagada) -> 500
    print("ERROR:", error)
    resp.status = falcon.HTTP_500
    resp.media = {"title": "500 Internal Server Error", "description": str(error)}


app = falcon.asgi.App()

# usar nuestra función para convertir a JSON
manejador_json = falcon.media.JSONHandler(dumps=a_json)
app.resp_options.media_handlers[falcon.MEDIA_JSON] = manejador_json

app.add_error_handler(Exception, manejar_error)

app.add_route("/", InicioResource())

# Cliente web (interfaz gráfica): http://localhost:8001/ui/
# Falcon sirve los archivos de client/web; la ruta debe ser absoluta.
CARPETA_UI = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "client", "web"))


class DashboardResource:
    async def on_get(self, req, resp):
        resp.content_type = "text/html; charset=utf-8"
        resp.text = (Path(CARPETA_UI) / "dashboard.html").read_text(encoding="utf-8")


app.add_route("/ui/dashboard", DashboardResource())
app.add_static_route("/ui", CARPETA_UI, fallback_filename="index.html")

# Cassandra
app.add_route("/api/cassandra/devices/{mac_address}/traffic", DeviceTrafficResource())
app.add_route("/api/cassandra/servers/{destination_ip}/connections", ServerConnectionsResource())
app.add_route("/api/cassandra/devices/{mac_address}/destinations", DeviceDestinationsResource())
app.add_route("/api/cassandra/users/{username}/logins", UserLoginsResource())
app.add_route("/api/cassandra/ips/{source_ip}/failed-logins", FailedLoginsResource())
app.add_route("/api/cassandra/alerts", AlertsByDateResource())
app.add_route("/api/cassandra/alerts/{severity}", AlertsBySeverityResource())
app.add_route("/api/cassandra/devices/{mac_address}/alerts", DeviceAlertsResource())

# MongoDB (las rutas están en mongo_service/resources.py)
mongo_resources.add_routes(app)

# Dgraph
app.add_route("/api/dgraph/health", DgraphHealthResource())
app.add_route("/api/dgraph/devices/{mac_address}/neighborhood", DeviceNeighborhoodResource())        # RF-D1
app.add_route("/api/dgraph/ips/{ip_address}/neighborhood", IpNeighborhoodResource())                 # RF-D1 (por IP)
app.add_route("/api/dgraph/devices/{mac_address}/reach", DeviceReachResource())                      # RF-D2
app.add_route("/api/dgraph/devices/{mac_address}/path", ShortestPathResource())                      # RF-D3
app.add_route("/api/dgraph/devices/{mac_address}/shared-credentials", SharedCredentialsResource())   # RF-D4
app.add_route("/api/dgraph/servers", ServerSearchResource())                                         # RF-D5 (buscar)
app.add_route("/api/dgraph/servers/{hostname}/users", ServerUsersResource())                         # RF-D5
app.add_route("/api/dgraph/databases/exposure", DatabaseExposureResource())                          # RF-D6
app.add_route("/api/dgraph/subnets/devices", SubnetDevicesResource())                                # RF-D7
app.add_route("/api/dgraph/credentials/compromised", CompromisedCredentialsResource())               # RF-D8
