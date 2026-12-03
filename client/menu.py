"""Cliente de consola de la plataforma: las 24 consultas (Cassandra, MongoDB y Dgraph).

Uso (con el servidor corriendo):
    python client/menu.py
    API_URL=http://localhost:8011 python client/menu.py     (si el servidor está en otro puerto)

Cada consulta pide sus parámetros; si se presiona Enter se usa el valor del
caso demo (PC-104, jperez, 2026-11-01...). Luego hace un GET al servidor y
muestra la URL que se llamó y la respuesta en JSON.

Solo usa la librería estándar de Python (urllib), no hay que instalar nada.
"""
import json
import os
import urllib.error
import urllib.parse
import urllib.request

API_URL = os.getenv("API_URL", "http://localhost:8001")

# Valores del caso demo (los mismos en las 3 bases)
MAC = "AA:BB:CC:00:11:22"   # PC-104
IP = "192.168.1.45"
USUARIO = "jperez"
DIA = "2026-11-01"
MES = "2026-11"


# ---------------------------------------------------------------------------
# Las 24 consultas
# ---------------------------------------------------------------------------
# Cada consulta es un diccionario:
#   "id"     -> RF del documento
#   "nombre" -> texto del menú
#   "ruta"   -> endpoint; lo que va entre {llaves} se pide y se pone en la ruta
#   "params" -> parámetros que van después del "?" (query string)
# Cada parámetro es una tupla: (nombre, pregunta, valor por defecto).
# Si el valor por defecto es None, el parámetro es opcional: Enter = no se manda.

CASSANDRA = [
    {"id": "RF-C1", "nombre": "Tráfico de un dispositivo en un día y rango de horas",
     "ruta": "/api/cassandra/devices/{mac}/traffic",
     "ruta_params": [("mac", "MAC del dispositivo", MAC)],
     "params": [("date", "Día (YYYY-MM-DD)", DIA), ("start", "Hora inicio (HH:MM)", "10:00"),
                ("end", "Hora fin (HH:MM)", "10:10")]},
    {"id": "RF-C2", "nombre": "Conexiones recibidas por un servidor",
     "ruta": "/api/cassandra/servers/{ip}/connections",
     "ruta_params": [("ip", "IP del servidor", "10.0.5.20")],
     "params": [("date", "Día (YYYY-MM-DD)", DIA), ("start", "Hora inicio (HH:MM)", "10:00"),
                ("end", "Hora fin (HH:MM)", "11:00")]},
    {"id": "RF-C3", "nombre": "Destinos distintos de un equipo en una ventana de 5 minutos",
     "ruta": "/api/cassandra/devices/{mac}/destinations",
     "ruta_params": [("mac", "MAC del dispositivo", MAC)],
     "params": [("timestamp", "Fecha y hora (YYYY-MM-DDTHH:MM)", "2026-11-01T10:07"),
                ("threshold", "Umbral de escaneo (opcional)", None)]},
    {"id": "RF-C4", "nombre": "Inicios de sesión de un usuario en un mes",
     "ruta": "/api/cassandra/users/{username}/logins",
     "ruta_params": [("username", "Usuario", USUARIO)],
     "params": [("month", "Mes (YYYY-MM)", MES)]},
    {"id": "RF-C5", "nombre": "Inicios de sesión fallidos desde una IP en un día",
     "ruta": "/api/cassandra/ips/{ip}/failed-logins",
     "ruta_params": [("ip", "IP de origen", IP)],
     "params": [("date", "Día (YYYY-MM-DD)", DIA)]},
    {"id": "RF-C6", "nombre": "Alertas de seguridad de un día",
     "ruta": "/api/cassandra/alerts",
     "ruta_params": [],
     "params": [("date", "Día (YYYY-MM-DD)", DIA)]},
    {"id": "RF-C7", "nombre": "Alertas de un día por severidad",
     "ruta": "/api/cassandra/alerts/{severity}",
     "ruta_params": [("severity", "Severidad (LOW, MEDIUM, HIGH, CRITICAL)", "CRITICAL")],
     "params": [("date", "Día (YYYY-MM-DD)", DIA)]},
    {"id": "RF-C8", "nombre": "Alertas de un dispositivo en un mes",
     "ruta": "/api/cassandra/devices/{mac}/alerts",
     "ruta_params": [("mac", "MAC del dispositivo", MAC)],
     "params": [("month", "Mes (YYYY-MM)", MES)]},
]

MONGO = [
    {"id": "RF-M1", "nombre": "Ficha completa de un dispositivo",
     "ruta": "/api/mongo/devices/{mac}",
     "ruta_params": [("mac", "MAC del dispositivo", MAC)], "params": []},
    {"id": "RF-M2", "nombre": "Usuario con sus dispositivos asignados",
     "ruta": "/api/mongo/users/{username}/devices",
     "ruta_params": [("username", "Usuario", USUARIO)], "params": []},
    {"id": "RF-M3", "nombre": "Vulnerabilidades de un dispositivo (por CVSS)",
     "ruta": "/api/mongo/devices/{mac}/vulnerabilities",
     "ruta_params": [("mac", "MAC del dispositivo", MAC)], "params": []},
    {"id": "RF-M4", "nombre": "Dispositivos afectados por un CVE",
     "ruta": "/api/mongo/vulnerabilities/{cve_id}/devices",
     "ruta_params": [("cve_id", "CVE", "CVE-2022-3602")], "params": []},
    {"id": "RF-M5", "nombre": "Dispositivos críticos con parche desactualizado",
     "ruta": "/api/mongo/unpatched-devices",
     "ruta_params": [], "params": [("before", "Parche anterior a (YYYY-MM-DD)", "2026-09-01")]},
    {"id": "RF-M6", "nombre": "Malware asociado a un indicador (IP, hash o dominio)",
     "ruta": "/api/mongo/malware",
     "ruta_params": [], "params": [("ioc", "Indicador de compromiso", "185.220.101.4")]},
    {"id": "RF-M7", "nombre": "Detalle de un incidente",
     "ruta": "/api/mongo/incidents/{incident_id}",
     "ruta_params": [("incident_id", "Folio del incidente", "INC-482")], "params": []},
    {"id": "RF-M8", "nombre": "Indicadores mensuales de incidentes",
     "ruta": "/api/mongo/stats/incidents",
     "ruta_params": [], "params": [("year", "Año", "2026"), ("month", "Mes (1-12)", "11")]},
]

DGRAPH = [
    {"id": "RF-D1", "nombre": "Usuario y servidores directos de un dispositivo (por MAC)",
     "ruta": "/api/dgraph/devices/{mac}/neighborhood",
     "ruta_params": [("mac", "MAC del dispositivo", MAC)], "params": []},
    {"id": "RF-D1", "nombre": "Usuario y servidores directos de un dispositivo (por IP)",
     "ruta": "/api/dgraph/ips/{ip}/neighborhood",
     "ruta_params": [("ip", "IP del dispositivo", IP)], "params": []},
    {"id": "RF-D2", "nombre": "Servidores y BDs alcanzables en N saltos",
     "ruta": "/api/dgraph/devices/{mac}/reach",
     "ruta_params": [("mac", "MAC del dispositivo", MAC)],
     "params": [("hops", "Saltos (1-5)", "3")]},
    {"id": "RF-D3", "nombre": "Ruta más corta hacia una base de datos",
     "ruta": "/api/dgraph/devices/{mac}/path",
     "ruta_params": [("mac", "MAC del dispositivo", MAC)],
     "params": [("db", "Base de datos destino", "metrics_db")]},
    {"id": "RF-D4", "nombre": "Dispositivos que comparten credencial",
     "ruta": "/api/dgraph/devices/{mac}/shared-credentials",
     "ruta_params": [("mac", "MAC del dispositivo", MAC)], "params": []},
    {"id": "RF-D5", "nombre": "Buscar servidores por patrón de nombre",
     "ruta": "/api/dgraph/servers",
     "ruta_params": [], "params": [("pattern", "Patrón (mín. 3 caracteres)", "srv-0")]},
    {"id": "RF-D5", "nombre": "Usuarios con acceso a un servidor",
     "ruta": "/api/dgraph/servers/{hostname}/users",
     "ruta_params": [("hostname", "Servidor", "srv-04")],
     "params": [("department", "Departamento (opcional)", None),
                ("privilege_level", "Nivel: standard, admin, domain_admin (opcional)", None)]},
    {"id": "RF-D6", "nombre": "Exposición de las bases de datos por clasificación",
     "ruta": "/api/dgraph/databases/exposure",
     "ruta_params": [],
     "params": [("classification", "Clasificación: confidential, internal, public", "confidential"),
                ("criticality", "Criticidad del servidor (opcional)", None),
                ("device_type", "Tipo de equipo: workstation, laptop (opcional)", None)]},
    {"id": "RF-D7", "nombre": "Equipos de una subred por número de servidores",
     "ruta": "/api/dgraph/subnets/devices",
     "ruta_params": [],
     "params": [("cidr", "Subred (CIDR)", "192.168.1.0/24"), ("limit", "Cuántos mostrar", "10")]},
    {"id": "RF-D8", "nombre": "Credenciales comprometidas y su alcance",
     "ruta": "/api/dgraph/credentials/compromised",
     "ruta_params": [],
     "params": [("privilege", "Privilegio: user, admin, domain_admin (opcional)", None)]},
]

BASES = {
    "1": ("Cassandra  — ¿qué pasó y cuándo?", CASSANDRA),
    "2": ("MongoDB    — ¿qué sabemos de este equipo o usuario?", MONGO),
    "3": ("Dgraph     — ¿hasta dónde llegó el atacante?", DGRAPH),
}


# ---------------------------------------------------------------------------
# Peticiones al servidor
# ---------------------------------------------------------------------------

def preguntar(pregunta, por_defecto):
    """Pide un valor; Enter regresa el valor por defecto (o None si es opcional)."""
    if por_defecto is None:
        texto = input(f"  {pregunta}: ").strip()
        return texto or None
    texto = input(f"  {pregunta} [{por_defecto}]: ").strip()
    return texto or por_defecto


def armar_url(consulta):
    """Pide los parámetros de la consulta y arma la URL completa."""
    ruta = consulta["ruta"]
    for nombre, pregunta, por_defecto in consulta["ruta_params"]:
        valor = preguntar(pregunta, por_defecto)
        # quote: convierte caracteres especiales para que la URL sea válida
        ruta = ruta.replace("{" + nombre + "}", urllib.parse.quote(valor, safe=":"))

    params = {}
    for nombre, pregunta, por_defecto in consulta["params"]:
        valor = preguntar(pregunta, por_defecto)
        if valor is not None:
            params[nombre] = valor

    url = API_URL + ruta
    if params:
        # safe=":/" deja legibles horas (10:00) y subredes (192.168.1.0/24)
        url += "?" + urllib.parse.urlencode(params, safe=":/")
    return url


def pedir(url):
    """Hace el GET y regresa (código HTTP, respuesta como diccionario/lista)."""
    try:
        with urllib.request.urlopen(url) as respuesta:
            return respuesta.status, json.loads(respuesta.read())
    except urllib.error.HTTPError as error:
        # 400, 404, 500...: el servidor también manda un JSON con la descripción
        return error.code, json.loads(error.read())


def ejecutar(consulta):
    print(f"\n{consulta['id']} — {consulta['nombre']}")
    url = armar_url(consulta)
    print(f"\nGET {url}")

    try:
        codigo, datos = pedir(url)
    except urllib.error.URLError:
        print(f"[ERROR] No se pudo conectar a {API_URL}. ¿Está corriendo el servidor?")
        return

    if codigo != 200:
        # Los errores de Falcon traen "title" y "description"
        print(f"[HTTP {codigo}] {datos.get('description') or datos.get('title')}")
        return

    print(f"[HTTP {codigo}]")
    # ensure_ascii=False para que se vean bien los acentos
    print(json.dumps(datos, indent=2, ensure_ascii=False))
    if isinstance(datos, list):
        print(f"\n{len(datos)} resultado(s)")
    elif isinstance(datos, dict) and "count" in datos:
        print(f"\n{datos['count']} resultado(s)")


# ---------------------------------------------------------------------------
# Menús
# ---------------------------------------------------------------------------

def menu_base(nombre, consultas):
    while True:
        print("\n" + "-" * 64)
        print(f"  {nombre}")
        print("-" * 64)
        for numero, consulta in enumerate(consultas, start=1):
            print(f" {numero:>2}. {consulta['id']}  {consulta['nombre']}")
        print("  0. Regresar")

        opcion = input("\nOpción: ").strip()
        if opcion == "0":
            return
        if not opcion.isdigit() or not 1 <= int(opcion) <= len(consultas):
            print("Opción no válida")
            continue

        ejecutar(consultas[int(opcion) - 1])
        input("\nEnter para continuar...")


def main():
    print(f"Servidor: {API_URL}   (Enter en cada pregunta = valor del caso demo)")
    while True:
        print("\n" + "=" * 64)
        print("   PLATAFORMA DE DETECCIÓN E INVESTIGACIÓN DE AMENAZAS")
        print("=" * 64)
        for numero, (nombre, _) in BASES.items():
            print(f"  {numero}. {nombre}")
        print("  0. Salir")

        opcion = input("\nOpción: ").strip()
        if opcion == "0":
            print("¡Adiós!")
            break
        if opcion not in BASES:
            print("Opción no válida")
            continue

        nombre, consultas = BASES[opcion]
        menu_base(nombre, consultas)


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\n¡Adiós!")
