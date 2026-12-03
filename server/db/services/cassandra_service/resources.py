"""Endpoints de Cassandra (recursos de Falcon). Todas las rutas empiezan con /api/cassandra
Las rutas se registran en app.py"""
import utils
from db.services.cassandra_service import model

# más de 25 destinos en 5 minutos se considera escaneo
UMBRAL_ESCANEO = 25


# RF-C1
# /devices/AA:BB:CC:00:11:22/traffic?date=2026-11-01&start=10:00&end=11:00
class DeviceTrafficResource:

    async def on_get(self, req, resp, mac_address):
        mac = utils.validar_mac(mac_address)
        dia = utils.validar_fecha(utils.parametro(req, "date", obligatorio=True))
        inicio, fin = utils.rango_de_horas(dia, utils.parametro(req, "start"),
                                           utils.parametro(req, "end"))

        datos = model.get_device_traffic(mac, dia, inicio, fin)
        resp.media = {
            "requirement": "RF-C1",
            "mac_address": mac,
            "start": inicio,
            "end": fin,
            "count": len(datos),
            "data": datos,
        }


# RF-C2
# /servers/10.0.5.20/connections?date=2026-11-01&start=10:00&end=11:00
class ServerConnectionsResource:

    async def on_get(self, req, resp, destination_ip):
        ip = utils.validar_ip(destination_ip)
        dia = utils.validar_fecha(utils.parametro(req, "date", obligatorio=True))
        inicio, fin = utils.rango_de_horas(dia, utils.parametro(req, "start"),
                                           utils.parametro(req, "end"))

        datos = model.get_connections_by_destination(ip, dia, inicio, fin)
        resp.media = {
            "requirement": "RF-C2",
            "destination_ip": ip,
            "start": inicio,
            "end": fin,
            "count": len(datos),
            "data": datos,
        }


# RF-C3
# /devices/AA:BB:CC:00:11:22/destinations?timestamp=2026-11-01T10:07
class DeviceDestinationsResource:

    async def on_get(self, req, resp, mac_address):
        mac = utils.validar_mac(mac_address)
        hora = utils.validar_fecha_hora(utils.parametro(req, "timestamp", obligatorio=True))

        umbral = UMBRAL_ESCANEO
        if utils.parametro(req, "threshold"):
            umbral = utils.validar_entero(utils.parametro(req, "threshold"), "threshold", minimo=1)

        datos = model.get_device_destinations(mac, hora)
        datos["threshold"] = umbral
        datos["suspicious"] = datos["distinct_destinations"] > umbral

        resp.media = {
            "requirement": "RF-C3",
            "mac_address": mac,
            "data": datos,
        }


# RF-C4
# /users/jperez/logins?month=2026-11
class UserLoginsResource:

    async def on_get(self, req, resp, username):
        mes = utils.validar_mes(utils.parametro(req, "month", obligatorio=True))

        datos = model.get_user_logins(username, mes)
        resp.media = {
            "requirement": "RF-C4",
            "username": username,
            "month": mes,
            "count": len(datos),
            "data": datos,
        }


# RF-C5
# /ips/192.168.1.45/failed-logins?date=2026-11-01
class FailedLoginsResource:

    async def on_get(self, req, resp, source_ip):
        ip = utils.validar_ip(source_ip)
        dia = utils.validar_fecha(utils.parametro(req, "date", obligatorio=True))

        datos = model.get_failed_logins_by_ip(ip, dia)
        resp.media = {
            "requirement": "RF-C5",
            "source_ip": ip,
            "date": dia,
            "count": len(datos),
            "data": datos,
        }


# RF-C6
# /alerts?date=2026-11-01
class AlertsByDateResource:

    async def on_get(self, req, resp):
        dia = utils.validar_fecha(utils.parametro(req, "date", obligatorio=True))

        datos = model.get_alerts_by_date(dia)
        resp.media = {
            "requirement": "RF-C6",
            "date": dia,
            "count": len(datos),
            "data": datos,
        }


# RF-C7
# /alerts/CRITICAL?date=2026-11-01
class AlertsBySeverityResource:

    async def on_get(self, req, resp, severity):
        sev = utils.validar_severidad(severity)
        dia = utils.validar_fecha(utils.parametro(req, "date", obligatorio=True))

        datos = model.get_alerts_by_severity(sev, dia)
        resp.media = {
            "requirement": "RF-C7",
            "severity": sev,
            "date": dia,
            "count": len(datos),
            "data": datos,
        }


# RF-C8
# /devices/AA:BB:CC:00:11:22/alerts?month=2026-11
class DeviceAlertsResource:

    async def on_get(self, req, resp, mac_address):
        mac = utils.validar_mac(mac_address)
        mes = utils.validar_mes(utils.parametro(req, "month", obligatorio=True))

        datos = model.get_alerts_by_device(mac, mes)
        resp.media = {
            "requirement": "RF-C8",
            "mac_address": mac,
            "month": mes,
            "count": len(datos),
            "data": datos,
        }
