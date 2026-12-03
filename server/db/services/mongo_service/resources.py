"""Endpoints y lógica de rutas del servicio de MongoDB (Falcon).

Cada clase atiende un requerimiento (RF-M1 a RF-M8) y llama a la función
correspondiente de model.py. Las rutas se registran con add_routes(app).
"""
import json
from datetime import datetime

import falcon

from db.services.mongo_service import model


def _serializer(obj):
    """MongoDB devuelve datetime; JSON no lo soporta, así que se pasa a texto ISO."""
    if isinstance(obj, datetime):
        return obj.isoformat()
    return str(obj)


def _send(resp, data):
    resp.content_type = falcon.MEDIA_JSON
    resp.text = json.dumps(data, default=_serializer, ensure_ascii=False)
    resp.status = falcon.HTTP_200


def _not_found(what):
    raise falcon.HTTPNotFound(title="No encontrado", description=what)


# RF-M1
class DeviceResource:
    async def on_get(self, req, resp, mac):
        data = model.get_device_by_mac(mac)
        if data is None:
            _not_found(f"No existe un dispositivo con MAC {mac}")
        _send(resp, data)


# RF-M2
class UserDevicesResource:
    async def on_get(self, req, resp, username):
        data = model.get_user_with_devices(username)
        if data is None:
            _not_found(f"No existe el usuario {username}")
        _send(resp, data)


# RF-M3
class DeviceVulnerabilitiesResource:
    async def on_get(self, req, resp, mac):
        _send(resp, model.get_device_vulnerabilities(mac))


# RF-M4
class CveDevicesResource:
    async def on_get(self, req, resp, cve_id):
        _send(resp, model.get_devices_by_cve(cve_id))


# RF-M5  GET /api/mongo/unpatched-devices?before=2026-09-01
class UnpatchedDevicesResource:
    async def on_get(self, req, resp):
        before = req.get_param("before", required=True)
        try:
            data = model.get_critical_unpatched_devices(before)
        except ValueError:
            raise falcon.HTTPBadRequest(
                title="Fecha inválida", description="Usa el formato YYYY-MM-DD")
        _send(resp, data)


# RF-M6  GET /api/mongo/malware?ioc=185.220.101.4
class MalwareResource:
    async def on_get(self, req, resp):
        ioc = req.get_param("ioc", required=True)
        _send(resp, model.get_malware_by_ioc(ioc))


# RF-M7
class IncidentResource:
    async def on_get(self, req, resp, incident_id):
        data = model.get_incident_detail(incident_id)
        if data is None:
            _not_found(f"No existe el incidente {incident_id}")
        _send(resp, data)


# RF-M8  GET /api/mongo/stats/incidents?year=2026&month=10
class IncidentStatsResource:
    async def on_get(self, req, resp):
        year = req.get_param_as_int("year", required=True, min_value=2000, max_value=2100)
        month = req.get_param_as_int("month", required=True, min_value=1, max_value=12)
        _send(resp, model.get_monthly_incident_stats(year, month))


def add_routes(app):
    """Registra todas las rutas de MongoDB en la aplicación Falcon."""
    app.add_route("/api/mongo/devices/{mac}", DeviceResource())                              # RF-M1
    app.add_route("/api/mongo/users/{username}/devices", UserDevicesResource())             # RF-M2
    app.add_route("/api/mongo/devices/{mac}/vulnerabilities", DeviceVulnerabilitiesResource())  # RF-M3
    app.add_route("/api/mongo/vulnerabilities/{cve_id}/devices", CveDevicesResource())       # RF-M4
    app.add_route("/api/mongo/unpatched-devices", UnpatchedDevicesResource())                # RF-M5
    app.add_route("/api/mongo/malware", MalwareResource())                                   # RF-M6
    app.add_route("/api/mongo/incidents/{incident_id}", IncidentResource())                  # RF-M7
    app.add_route("/api/mongo/stats/incidents", IncidentStatsResource())                     # RF-M8