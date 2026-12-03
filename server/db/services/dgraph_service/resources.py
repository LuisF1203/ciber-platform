"""Endpoints de Dgraph (recursos de Falcon). Todas las rutas empiezan con /api/dgraph
Las rutas se registran en app.py"""
import ipaddress
import re

import falcon

import utils
from db import dgraph_db
from db.services.dgraph_service import model

# para RF-D2: más de 5 saltos ya recorre prácticamente toda la red
MAX_SALTOS = 5

# valores válidos de los filtros (son los que existen en el grafo)
CLASIFICACIONES = ["confidential", "internal", "public"]           # RF-D6
CRITICIDADES = ["low", "medium", "high", "critical"]               # RF-D6 (servidor)
TIPOS_EQUIPO = ["workstation", "laptop"]                           # RF-D6 (equipo)
NIVELES_USUARIO = ["standard", "admin", "domain_admin"]            # RF-D5
PRIVILEGIOS_CREDENCIAL = ["user", "admin", "domain_admin"]         # RF-D8


def opcion(req, nombre, opciones):
    """Parámetro opcional que solo puede tomar ciertos valores (None si no viene)."""
    valor = utils.parametro(req, nombre)
    if not valor:
        return None
    valor = valor.lower()
    if valor not in opciones:
        raise falcon.HTTPBadRequest(
            description=f"'{nombre}' inválido: '{valor}'. Opciones: {', '.join(opciones)}")
    return valor


def validar_patron(valor):
    # regexp con índice trigram necesita al menos 3 caracteres seguidos
    if len(valor) < 3:
        raise falcon.HTTPBadRequest(description="'pattern' debe tener al menos 3 caracteres.")
    if "/" in valor:
        raise falcon.HTTPBadRequest(description="'pattern' no puede llevar '/'.")
    try:
        re.compile(valor)
    except re.error:
        raise falcon.HTTPBadRequest(description=f"'pattern' no es una expresión regular válida: '{valor}'.")
    return valor


def validar_cidr(valor):
    # "192.168.1.0/24" -> válido; "192.168.1.45/24" o "hola" -> 400
    try:
        return str(ipaddress.ip_network(valor))
    except ValueError:
        raise falcon.HTTPBadRequest(
            description=f"CIDR inválido: '{valor}'. Formato esperado: 192.168.1.0/24")


# /health
class DgraphHealthResource:

    async def on_get(self, req, resp):
        # si Dgraph está apagado, version() truena y app.py responde 500
        resp.media = {
            "status": "ok",
            "dgraph": f"{dgraph_db.DGRAPH_HOST}:{dgraph_db.DGRAPH_PORT}",
            "version": dgraph_db.version(),
        }


def no_encontrado(mac):
    return falcon.HTTPNotFound(description=f"No existe un dispositivo con MAC {mac} en Dgraph.")


# RF-D1
# /devices/AA:BB:CC:00:11:22/neighborhood
class DeviceNeighborhoodResource:

    async def on_get(self, req, resp, mac_address):
        mac = utils.validar_mac(mac_address)

        datos = model.get_device_neighborhood(mac)
        if datos is None:
            raise no_encontrado(mac)
        resp.media = {
            "requirement": "RF-D1",
            "mac_address": mac,
            "count": len(datos.get("servers", [])),
            "data": datos,
        }


# RF-D1 (entrando por IP)
# /ips/192.168.1.45/neighborhood
class IpNeighborhoodResource:

    async def on_get(self, req, resp, ip_address):
        ip = utils.validar_ip(ip_address)

        datos = model.get_device_neighborhood(ip, campo="ip_address")
        if datos is None:
            raise falcon.HTTPNotFound(description=f"No existe un dispositivo con IP {ip} en Dgraph.")
        resp.media = {
            "requirement": "RF-D1",
            "ip_address": ip,
            "count": len(datos.get("servers", [])),
            "data": datos,
        }


# RF-D2
# /devices/AA:BB:CC:00:11:22/reach?hops=3
class DeviceReachResource:

    async def on_get(self, req, resp, mac_address):
        mac = utils.validar_mac(mac_address)

        saltos = 3
        if utils.parametro(req, "hops"):
            saltos = utils.validar_entero(utils.parametro(req, "hops"), "hops", minimo=1)
            if saltos > MAX_SALTOS:
                raise falcon.HTTPBadRequest(description=f"'hops' debe ser máximo {MAX_SALTOS}.")

        incluir_grafo = req.get_param_as_bool("graph", default=False)
        datos = model.get_device_reach(mac, saltos, incluir_grafo)
        if datos is None:
            raise no_encontrado(mac)
        resp.media = {
            "requirement": "RF-D2",
            "mac_address": mac,
            "hops": saltos,
            "count": len(datos["servers"]) + len(datos["databases"]),
            "data": datos,
        }


# RF-D3
# /devices/AA:BB:CC:00:11:22/path?db=payroll_db
class ShortestPathResource:

    async def on_get(self, req, resp, mac_address):
        mac = utils.validar_mac(mac_address)
        db_name = utils.parametro(req, "db", obligatorio=True)

        datos = model.get_shortest_path(mac, db_name)
        resp.media = {
            "requirement": "RF-D3",
            "mac_address": mac,
            "db": db_name,
            "data": datos,
        }


# RF-D4
# /devices/AA:BB:CC:00:11:22/shared-credentials
class SharedCredentialsResource:

    async def on_get(self, req, resp, mac_address):
        mac = utils.validar_mac(mac_address)

        datos = model.get_shared_credentials(mac)
        if datos is None:
            raise no_encontrado(mac)
        resp.media = {
            "requirement": "RF-D4",
            "mac_address": mac,
            "count": datos["total_sharing"],
            "data": datos,
        }


# RF-D5 (paso previo: buscar servidores por patrón, usa el índice trigram)
# /servers?pattern=srv-0
class ServerSearchResource:

    async def on_get(self, req, resp):
        patron = validar_patron(utils.parametro(req, "pattern", obligatorio=True))

        datos = model.search_servers(patron)
        resp.media = {
            "requirement": "RF-D5",
            "pattern": patron,
            "count": len(datos),
            "data": datos,
        }


# RF-D5
# /servers/srv-04/users?department=Finanzas&privilege_level=standard
class ServerUsersResource:

    async def on_get(self, req, resp, hostname):
        departamento = utils.parametro(req, "department")
        nivel = opcion(req, "privilege_level", NIVELES_USUARIO)

        datos = model.get_server_users(hostname, departamento, nivel)
        if datos is None:
            raise falcon.HTTPNotFound(description=f"No existe el servidor '{hostname}' en Dgraph.")
        resp.media = {
            "requirement": "RF-D5",
            "hostname": hostname,
            "department": departamento,
            "privilege_level": nivel,
            "count": len(datos["users"]),
            "data": datos,
        }


# RF-D6
# /databases/exposure?classification=confidential&criticality=critical&device_type=laptop
class DatabaseExposureResource:

    async def on_get(self, req, resp):
        clasificacion = utils.parametro(req, "classification") or "confidential"
        clasificacion = clasificacion.lower()
        if clasificacion not in CLASIFICACIONES:
            raise falcon.HTTPBadRequest(
                description=f"Clasificación inválida: '{clasificacion}'. Opciones: {', '.join(CLASIFICACIONES)}")

        criticidad = opcion(req, "criticality", CRITICIDADES)
        tipo_equipo = opcion(req, "device_type", TIPOS_EQUIPO)

        datos = model.get_database_exposure(clasificacion, criticidad, tipo_equipo)
        resp.media = {
            "requirement": "RF-D6",
            "classification": clasificacion,
            "criticality": criticidad,
            "device_type": tipo_equipo,
            "count": len(datos),
            "data": datos,
        }


# RF-D7
# /subnets/devices?cidr=192.168.1.0/24&limit=10
class SubnetDevicesResource:

    async def on_get(self, req, resp):
        cidr = validar_cidr(utils.parametro(req, "cidr", obligatorio=True))

        limite = 10
        if utils.parametro(req, "limit"):
            limite = utils.validar_entero(utils.parametro(req, "limit"), "limit", minimo=1)

        datos = model.get_subnet_devices(cidr, limite)
        if datos is None:
            raise falcon.HTTPNotFound(description=f"No existe la subred {cidr} en Dgraph.")
        resp.media = {
            "requirement": "RF-D7",
            "cidr": cidr,
            "limit": limite,
            "count": len(datos["devices"]),
            "data": datos,
        }


# RF-D8
# /credentials/compromised?privilege=domain_admin
class CompromisedCredentialsResource:

    async def on_get(self, req, resp):
        privilegio = opcion(req, "privilege", PRIVILEGIOS_CREDENCIAL)

        datos = model.get_compromised_credentials(privilegio)
        resp.media = {
            "requirement": "RF-D8",
            "privilege": privilegio,
            "count": len(datos),
            "data": datos,
        }
