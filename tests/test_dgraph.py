"""Prueba de punta a punta de los endpoints de Dgraph (RF-D1 a RF-D8).

Requisitos: Dgraph cargado (cd data/seeders && python seed.py dgraph)
            y el servidor corriendo (cd server && uvicorn app:app --port 8001).
Uso:        python tests/test_dgraph.py
            API_URL=http://localhost:8011 python tests/test_dgraph.py   (otro puerto)

Revisa el código HTTP y los valores del caso demo (PC-104). Solo usa la
librería estándar de Python (urllib), así que no hay que instalar nada.
"""
import json
import os
import sys
import urllib.error
import urllib.request

API_URL = os.getenv("API_URL", "http://localhost:8001")
MAC = "AA:BB:CC:00:11:22"   # PC-104, el equipo del caso demo

resultados = []   # (ok, nombre, detalle)


def pedir(ruta):
    """Hace un GET y regresa (código HTTP, JSON)."""
    try:
        with urllib.request.urlopen(API_URL + ruta) as respuesta:
            return respuesta.status, json.loads(respuesta.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read())


def revisar(nombre, ruta, codigo_esperado, condicion=None):
    """Pide la ruta y revisa el código HTTP y (opcional) una condición sobre el JSON."""
    try:
        codigo, datos = pedir(ruta)
    except urllib.error.URLError:
        print(f"No se pudo conectar a {API_URL}. ¿Está corriendo el servidor?")
        sys.exit(1)

    ok = codigo == codigo_esperado
    detalle = f"HTTP {codigo}"
    if ok and condicion is not None:
        try:
            ok = condicion(datos)
        except (KeyError, IndexError, TypeError) as error:
            ok = False
            detalle += f", falta un campo: {error}"
    if not ok:
        detalle += " | " + json.dumps(datos, ensure_ascii=False)[:200]
    resultados.append((ok, nombre, detalle))


def nombres(lista, campo="hostname"):
    return [elemento[campo] for elemento in lista]


# --- Conexión -------------------------------------------------------------
revisar("health", "/api/dgraph/health", 200, lambda d: d["status"] == "ok")

# --- RF-D1 ----------------------------------------------------------------
revisar("RF-D1 vecindario por MAC", f"/api/dgraph/devices/{MAC}/neighborhood", 200,
        lambda d: d["data"]["users"][0]["username"] == "jperez" and d["count"] == 9
        and "port" in d["data"]["servers"][0])
revisar("RF-D1 vecindario por IP", "/api/dgraph/ips/192.168.1.45/neighborhood", 200,
        lambda d: d["data"]["mac_address"] == MAC)

# --- RF-D2 ----------------------------------------------------------------
revisar("RF-D2 alcance 1 salto", f"/api/dgraph/devices/{MAC}/reach?hops=1", 200,
        lambda d: len(d["data"]["servers"]) == 9)
revisar("RF-D2 alcance 3 saltos", f"/api/dgraph/devices/{MAC}/reach?hops=3", 200,
        lambda d: len(d["data"]["servers"]) == 11 and len(d["data"]["databases"]) == 8)

# --- RF-D3 ----------------------------------------------------------------
revisar("RF-D3 ruta a payroll_db", f"/api/dgraph/devices/{MAC}/path?db=payroll_db", 200,
        lambda d: nombres(d["data"]["path"], "name") == ["PC-104", "srv-04", "payroll_db"])
revisar("RF-D3 ruta a metrics_db", f"/api/dgraph/devices/{MAC}/path?db=metrics_db", 200,
        lambda d: nombres(d["data"]["path"], "name") == ["PC-104", "srv-11", "srv-10", "metrics_db"]
        and d["data"]["path"][2]["via"] == "links_to")
revisar("RF-D3 BD inexistente", f"/api/dgraph/devices/{MAC}/path?db=no_existe", 200,
        lambda d: d["data"]["found"] is False)

# --- RF-D4 ----------------------------------------------------------------
revisar("RF-D4 credenciales compartidas", f"/api/dgraph/devices/{MAC}/shared-credentials", 200,
        lambda d: d["count"] == 7)

# --- RF-D5 ----------------------------------------------------------------
revisar("RF-D5 buscar servidores (trigram)", "/api/dgraph/servers?pattern=srv-1", 200,
        lambda d: nombres(d["data"]) == ["srv-10", "srv-11", "srv-12"])
revisar("RF-D5 usuarios de srv-04", "/api/dgraph/servers/srv-04/users", 200,
        lambda d: d["count"] == 8 and "access_level" in d["data"]["users"][0])
revisar("RF-D5 filtro por departamento", "/api/dgraph/servers/srv-04/users?department=Finanzas", 200,
        lambda d: d["count"] == 7)

# --- RF-D6 ----------------------------------------------------------------
revisar("RF-D6 BDs confidenciales", "/api/dgraph/databases/exposure", 200,
        lambda d: nombres(d["data"], "db_name") == ["finance_db", "hr_records", "payroll_db"])
revisar("RF-D6 filtro por criticidad", "/api/dgraph/databases/exposure?criticality=critical", 200,
        lambda d: d["data"][1]["servers"] == [])   # hr_records está en srv-12 (high)

# --- RF-D7 ----------------------------------------------------------------
revisar("RF-D7 ranking de la subred", "/api/dgraph/subnets/devices?cidr=192.168.1.0/24&limit=3", 200,
        lambda d: d["data"]["devices"][0]["hostname"] == "PC-104"
        and d["data"]["devices"][0]["servers"] == 9 and d["count"] == 3)

# --- RF-D8 ----------------------------------------------------------------
revisar("RF-D8 credenciales comprometidas", "/api/dgraph/credentials/compromised", 200,
        lambda d: nombres(d["data"], "credential_id") == ["CRED-DOMAINADMIN", "CRED-LOCALADMIN", "CRED-jperez"])
revisar("RF-D8 filtro por privilegio", "/api/dgraph/credentials/compromised?privilege=domain_admin", 200,
        lambda d: d["count"] == 1)

# --- Errores --------------------------------------------------------------
revisar("400 MAC inválida", "/api/dgraph/devices/hola/neighborhood", 400)
revisar("404 MAC inexistente", "/api/dgraph/devices/AA:BB:CC:FF:FF:FF/neighborhood", 404)
revisar("400 hops fuera de rango", f"/api/dgraph/devices/{MAC}/reach?hops=9", 400)
revisar("400 falta db", f"/api/dgraph/devices/{MAC}/path", 400)
revisar("400 patrón muy corto", "/api/dgraph/servers?pattern=sr", 400)
revisar("404 servidor inexistente", "/api/dgraph/servers/srv-99/users", 404)
revisar("400 clasificación inválida", "/api/dgraph/databases/exposure?classification=secreto", 400)
revisar("400 CIDR inválido", "/api/dgraph/subnets/devices?cidr=192.168.1.45/24", 400)
revisar("404 subred inexistente", "/api/dgraph/subnets/devices?cidr=172.16.0.0/16", 404)


# --- Resumen --------------------------------------------------------------
fallas = 0
for ok, nombre, detalle in resultados:
    if ok:
        print(f"  OK    {nombre}")
    else:
        fallas += 1
        print(f"  FALLA {nombre}  ({detalle})")

print(f"\n{len(resultados) - fallas}/{len(resultados)} pruebas pasaron")
sys.exit(1 if fallas else 0)
