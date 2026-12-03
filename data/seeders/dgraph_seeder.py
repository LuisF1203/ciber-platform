"""Crea el esquema de Dgraph y carga el grafo con los datos de generator.py.
Uso: python seed.py dgraph

Qué sale de dónde:
  - Usuarios, dispositivos y servidores ........ generator.crear_mundo() (los mismos que Cassandra)
  - Aristas connects_to y communicates_with .... resumen de la telemetría de Cassandra:
                                                 hay arista si hubo al menos una conexión ALLOW
  - Subredes, bases de datos, credenciales,
    links_to, has_access ....................... definidos aquí (propios del grafo)
"""
import os
import random
import time
from datetime import timedelta

import pydgraph

import generator as gen
from cassandra_seeder import DIAS_A_GENERAR   # mismos días de telemetría que Cassandra

HOST = os.getenv("DGRAPH_HOST", "localhost")
PORT = int(os.getenv("DGRAPH_PORT", "9080"))

CARPETA_ACTUAL = os.path.dirname(os.path.abspath(__file__))
ARCHIVO_ESQUEMA = os.path.join(CARPETA_ACTUAL, "..", "schema", "dgraph_schema.dql")


# ---------------------------------------------------------------------------
# Datos propios del grafo
# ---------------------------------------------------------------------------

# (cidr, nombre, zona)
SUBREDES = [
    ("192.168.1.0/24", "Oficinas piso 1", "corporate"),
    ("192.168.2.0/24", "Oficinas piso 2", "corporate"),
    ("10.0.5.0/24", "Centro de datos", "datacenter"),
]

# rol del servidor -> criticidad
CRITICIDAD_SERVIDOR = {
    "domain_controller": "critical",
    "db_server": "critical",
    "erp_server": "critical",
    "hr_server": "high",
    "backup_server": "high",
    "file_server": "high",
    "vpn_gateway": "high",
    "mail_server": "medium",
    "app_server": "medium",
    "web_server": "medium",
    "monitoring": "medium",
    "dev_server": "low",
}

# (servidor, nombre de la BD, motor, clasificación)
BASES_DE_DATOS = [
    ("srv-04", "payroll_db", "PostgreSQL", "confidential"),
    ("srv-04", "finance_db", "PostgreSQL", "confidential"),
    ("srv-12", "hr_records", "MySQL", "confidential"),
    ("srv-09", "erp_db", "SQL Server", "internal"),
    ("srv-07", "backup_catalog", "PostgreSQL", "internal"),
    ("srv-10", "metrics_db", "PostgreSQL", "internal"),
    ("srv-11", "dev_db", "PostgreSQL", "internal"),
    ("srv-03", "web_content", "MySQL", "public"),
]

# Servidor -> servidor (puerto del destino). Es la cadena del movimiento lateral:
# desde un equipo se llega a un servidor, y de ahí a otros servidores.
ENLACES_SERVIDORES = [
    ("srv-01", "srv-02", 445),    # el DC administra el file server
    ("srv-01", "srv-09", 443),
    ("srv-03", "srv-06", 8080),   # web -> app
    ("srv-06", "srv-04", 5432),   # app -> base de datos
    ("srv-06", "srv-09", 1433),   # app -> ERP
    ("srv-08", "srv-03", 443),    # VPN -> web
    ("srv-08", "srv-06", 8443),   # VPN -> app
    ("srv-09", "srv-04", 5432),   # ERP -> base de datos
    ("srv-09", "srv-12", 3306),   # ERP -> RH
    ("srv-07", "srv-04", 22),     # respaldos
    ("srv-07", "srv-02", 873),
    ("srv-07", "srv-12", 3306),
    ("srv-10", "srv-01", 389),    # monitoreo
    ("srv-10", "srv-06", 8080),
    ("srv-11", "srv-04", 5432),   # dev -> producción (mala práctica, a propósito)
    ("srv-11", "srv-10", 9090),
]

# Departamento -> servidores a los que tienen acceso y con qué nivel
ACCESOS_POR_DEPARTAMENTO = {
    "TI": [("srv-01", "admin"), ("srv-07", "admin"), ("srv-10", "admin"), ("srv-11", "admin")],
    "Finanzas": [("srv-04", "read"), ("srv-09", "write")],
    "RH": [("srv-12", "write")],
    "Ventas": [("srv-09", "read")],
    "Operaciones": [("srv-02", "write"), ("srv-06", "read")],
    "Legal": [("srv-02", "read")],
}

SISTEMAS_OPERATIVOS = ["Windows 10", "Windows 11", "Ubuntu 22.04", "macOS 14"]


# ---------------------------------------------------------------------------
# Conexión y esquema
# ---------------------------------------------------------------------------

def conectar(intentos=20, espera=3):
    # Dgraph tarda unos segundos en arrancar en Docker, así que reintentamos
    for intento in range(1, intentos + 1):
        stub = pydgraph.DgraphClientStub(f"{HOST}:{PORT}")
        client = pydgraph.DgraphClient(stub)
        try:
            client.check_version()   # crear el stub no conecta; esto sí
            return stub, client
        except Exception:
            stub.close()
            print(f"  Dgraph no responde todavía ({intento}/{intentos}), esperando {espera}s...")
            time.sleep(espera)
    raise SystemExit("No se pudo conectar a Dgraph. ¿Ya corriste 'docker compose up -d'?")


def crear_esquema(client):
    # drop_all borra datos Y esquema, así se puede correr varias veces sin duplicar
    client.alter(pydgraph.Operation(drop_all=True))
    with open(ARCHIVO_ESQUEMA, encoding="utf-8") as archivo:
        client.alter(pydgraph.Operation(schema=archivo.read()))


# ---------------------------------------------------------------------------
# Construcción de los nodos
# ---------------------------------------------------------------------------
# Cada nodo lleva un alias "_:algo" para poder conectarlo con otros en la
# misma mutación sin saber todavía su UID (igual que en el lab).

def alias_usuario(username):
    return "_:usr_" + username


def alias_dispositivo(i):
    return f"_:dev{i}"


def alias_servidor(hostname):
    return "_:" + hostname.replace("-", "")       # srv-04 -> _:srv04


def subred_de(ip):
    # 192.168.1.45 -> 192.168.1.0/24
    partes = ip.split(".")
    return f"{partes[0]}.{partes[1]}.{partes[2]}.0/24"


def alias_subred(cidr):
    return "_:net_" + cidr.split("/")[0].replace(".", "_")


def crear_subredes():
    nodos = []
    for cidr, nombre, zona in SUBREDES:
        nodos.append({"uid": alias_subred(cidr), "dgraph.type": "Subnet",
                      "cidr": cidr, "name": nombre, "zone": zona})
    return nodos


def crear_servidores(mundo):
    nodos = {}
    for i, srv in enumerate(mundo["servidores"], start=1):
        nodos[srv["hostname"]] = {
            "uid": alias_servidor(srv["hostname"]),
            "dgraph.type": "Server",
            "hostname": srv["hostname"],
            "ip_address": srv["ip_address"],
            "mac_address": f"00:50:56:00:00:{i:02X}",
            "role": srv["role"],
            "criticality": CRITICIDAD_SERVIDOR[srv["role"]],
            "in_subnet": {"uid": alias_subred(subred_de(srv["ip_address"]))},
        }
    return nodos


def crear_bases_de_datos(servidores):
    nodos = []
    for hostname, nombre, motor, clasificacion in BASES_DE_DATOS:
        alias = "_:db_" + nombre
        nodos.append({"uid": alias, "dgraph.type": "Database", "db_name": nombre,
                      "engine": motor, "data_classification": clasificacion})
        # arista servidor --hosts--> base de datos
        servidores[hostname].setdefault("hosts", []).append({"uid": alias})
    return nodos


def enlazar_servidores(servidores):
    for origen, destino, puerto in ENLACES_SERVIDORES:
        # la faceta se escribe "arista|faceta" dentro del objeto destino
        servidores[origen].setdefault("links_to", []).append(
            {"uid": alias_servidor(destino), "links_to|port": puerto})


def crear_dispositivos(mundo, rng):
    nodos = []
    for i, disp in enumerate(mundo["dispositivos"]):
        if disp["mac_address"] == gen.DEMO_MAC:
            # mismos datos que la ficha del PC-104 en MongoDB
            tipo, so, criticidad = "workstation", "Windows 10", "medium"
        else:
            tipo = rng.choice(["workstation", "laptop"])
            so = rng.choice(SISTEMAS_OPERATIVOS)
            criticidad = rng.choice(["low", "low", "medium", "high"])
        nodos.append({
            "uid": alias_dispositivo(i),
            "dgraph.type": "Device",
            "mac_address": disp["mac_address"],
            "hostname": disp["hostname"],
            "ip_address": disp["ip_address"],
            "device_type": tipo,
            "os": so,
            "criticality": criticidad,
            "in_subnet": {"uid": alias_subred(subred_de(disp["ip_address"]))},
        })
    return nodos


def crear_usuarios(mundo):
    nodos = {}
    for usuario in mundo["usuarios"]:
        if usuario["department"] == "TI":
            privilegio = "admin"
        else:
            privilegio = "standard"
        nodos[usuario["username"]] = {
            "uid": alias_usuario(usuario["username"]),
            "dgraph.type": "User",
            "username": usuario["username"],
            "full_name": usuario["full_name"],
            "department": usuario["department"],
            "privilege_level": privilegio,
        }
    # cuenta "admin": la que el atacante obtiene por fuerza bruta en srv-01 (ver Cassandra)
    nodos["admin"] = {
        "uid": alias_usuario("admin"),
        "dgraph.type": "User",
        "username": "admin",
        "full_name": "Cuenta de administrador de dominio",
        "department": "TI",
        "privilege_level": "domain_admin",
    }
    return nodos


# ---------------------------------------------------------------------------
# Aristas
# ---------------------------------------------------------------------------

def conectar_usuarios_con_equipos(mundo, usuarios, dispositivos):
    # User --uses--> Device (el dueño de cada equipo)
    for i, disp in enumerate(mundo["dispositivos"]):
        usuarios[disp["owner_username"]].setdefault("uses", []).append(
            {"uid": dispositivos[i]["uid"]})


def dar_accesos(usuarios, servidores):
    # User --has_access{access_level}--> Server, según el departamento
    for username, usuario in usuarios.items():
        if username == "admin":
            accesos = [(hostname, "admin") for hostname in servidores]
        else:
            accesos = ACCESOS_POR_DEPARTAMENTO.get(usuario["department"], [])
        for hostname, nivel in accesos:
            usuario.setdefault("has_access", []).append(
                {"uid": alias_servidor(hostname), "has_access|access_level": nivel})


def conexiones_desde_telemetria(mundo, dispositivos):
    """
    Genera la MISMA telemetría que carga Cassandra (misma semilla y mismo orden
    de llamadas que cassandra_seeder.seed) y la resume en aristas:
      - Device --connects_to{port, protocol, last_seen}--> Server
      - Device --communicates_with--> Device
    Solo cuentan las conexiones ALLOW (las DENY las bloqueó el firewall).
    Si un equipo se conectó varias veces al mismo destino, queda la más reciente.
    """
    rng = random.Random(gen.SEED)
    dias = gen.lista_de_dias(gen.DEMO_DATE, DIAS_A_GENERAR)
    eventos = gen.generar_telemetria(mundo, dias, rng) + gen.generar_escaneo_demo(mundo, rng)

    servidor_por_ip = {}
    for srv in mundo["servidores"]:
        servidor_por_ip[srv["ip_address"]] = srv["hostname"]
    dispositivo_por_ip = {}
    dispositivo_por_mac = {}
    for nodo in dispositivos:
        dispositivo_por_ip[nodo["ip_address"]] = nodo
        dispositivo_por_mac[nodo["mac_address"]] = nodo

    ultima_conexion = {}     # (mac, hostname del servidor) -> evento más reciente
    entre_equipos = set()    # (mac origen, ip destino)
    for e in eventos:
        if e["action"] != "ALLOW":
            continue
        destino = e["destination_ip"]
        if destino in servidor_por_ip:
            llave = (e["mac_address"], servidor_por_ip[destino])
            if llave not in ultima_conexion or e["event_timestamp"] > ultima_conexion[llave]["event_timestamp"]:
                ultima_conexion[llave] = e
        elif destino in dispositivo_por_ip:
            entre_equipos.add((e["mac_address"], destino))

    for (mac, hostname), e in sorted(ultima_conexion.items()):
        dispositivo_por_mac[mac].setdefault("connects_to", []).append({
            "uid": alias_servidor(hostname),
            "connects_to|port": e["destination_port"],
            "connects_to|protocol": e["protocol"],
            # formato RFC 3339 para que Dgraph guarde la faceta como datetime
            "connects_to|last_seen": e["event_timestamp"].strftime("%Y-%m-%dT%H:%M:%SZ"),
        })
    for mac, ip in sorted(entre_equipos):
        dispositivo_por_mac[mac].setdefault("communicates_with", []).append(
            {"uid": dispositivo_por_ip[ip]["uid"]})

    return len(ultima_conexion), len(entre_equipos)


def crear_credenciales(mundo, usuarios, dispositivos, servidores, rng):
    """
    Credential es un nodo: si dos equipos guardan la MISMA credencial,
    los dos apuntan (stores_credential) al mismo nodo. Así se detecta la reutilización (RF-D4).
    """
    nodos = []

    def nueva(credential_id, tipo, privilegio, comprometida, dueno, guardada_en, da_acceso_a):
        alias = "_:cred_" + credential_id.replace("-", "_")
        # última rotación: entre 5 y 400 días antes del día del ataque
        rotada = gen.DEMO_DATE - timedelta(days=rng.randint(5, 400))
        nodos.append({
            "uid": alias,
            "dgraph.type": "Credential",
            "credential_id": credential_id,
            "credential_type": tipo,
            "privilege": privilegio,
            "compromised": comprometida,
            "last_rotated": rotada.isoformat() + "T00:00:00Z",
            "authenticates_to": [{"uid": alias_servidor(h)} for h in da_acceso_a],
        })
        usuarios[dueno].setdefault("owns_credential", []).append({"uid": alias})
        for nodo in guardada_en:
            nodo.setdefault("stores_credential", []).append({"uid": alias})

    # 1. Una contraseña por usuario, guardada en sus equipos.
    #    Da acceso a los servidores de su departamento y al correo (srv-05).
    for usuario in mundo["usuarios"]:
        username = usuario["username"]
        sus_equipos = []
        for i, disp in enumerate(mundo["dispositivos"]):
            if disp["owner_username"] == username:
                sus_equipos.append(dispositivos[i])
        servidores_acceso = ["srv-05"]
        for hostname, _ in ACCESOS_POR_DEPARTAMENTO.get(usuario["department"], []):
            servidores_acceso.append(hostname)
        # la de jperez está comprometida: es el dueño del equipo atacado
        nueva(f"CRED-{username}", "password", "user", username == gen.DEMO_USER,
              username, sus_equipos, servidores_acceso)

    # 2. Administrador local REUTILIZADO: la misma contraseña en el PC-104 y en otros
    #    5 equipos (el error clásico que permite el movimiento lateral).
    equipos_con_admin_local = [dispositivos[0]] + dispositivos[1:40:8]   # PC-104 + 5 más
    nueva("CRED-LOCALADMIN", "local_admin", "admin", True, "admin", equipos_con_admin_local, [])

    # 3. Administrador de dominio: el atacante la obtuvo por fuerza bruta en srv-01
    #    y quedó guardada en el PC-104. Da acceso a todos los servidores.
    nueva("CRED-DOMAINADMIN", "password", "domain_admin", True, "admin",
          [dispositivos[0], servidores["srv-01"]], list(servidores))

    # 4. Llave SSH de la cuenta de respaldos, copiada también al servidor de desarrollo.
    nueva("CRED-SVC-BACKUP", "ssh_key", "admin", False, "admin",
          [servidores["srv-07"], servidores["srv-11"]], ["srv-02", "srv-04", "srv-12"])

    return nodos


# ---------------------------------------------------------------------------
# Carga
# ---------------------------------------------------------------------------

def seed():
    rng = random.Random(gen.SEED)
    mundo = gen.crear_mundo()

    # 1. Nodos
    subredes = crear_subredes()
    servidores = crear_servidores(mundo)              # dict hostname -> nodo
    bases = crear_bases_de_datos(servidores)
    dispositivos = crear_dispositivos(mundo, rng)     # lista en el mismo orden que el mundo
    usuarios = crear_usuarios(mundo)                  # dict username -> nodo

    # 2. Aristas
    enlazar_servidores(servidores)
    conectar_usuarios_con_equipos(mundo, usuarios, dispositivos)
    dar_accesos(usuarios, servidores)
    num_conexiones, num_entre_equipos = conexiones_desde_telemetria(mundo, dispositivos)
    credenciales = crear_credenciales(mundo, usuarios, dispositivos, servidores, rng)

    todos = (subredes + list(servidores.values()) + bases + dispositivos
             + list(usuarios.values()) + credenciales)

    print("Dgraph: conectando...")
    stub, client = conectar()
    try:
        crear_esquema(client)
        # 3. Todo en UNA sola mutación: los alias _:algo se resuelven juntos
        txn = client.txn()
        try:
            txn.mutate(set_obj=todos, commit_now=True)
        finally:
            txn.discard()
    finally:
        stub.close()

    print("  User:", len(usuarios))
    print("  Device:", len(dispositivos))
    print("  Server:", len(servidores))
    print("  Database:", len(bases))
    print("  Subnet:", len(subredes))
    print("  Credential:", len(credenciales))
    print("  connects_to (desde la telemetría de Cassandra):", num_conexiones)
    print("  communicates_with (desde la telemetría de Cassandra):", num_entre_equipos)
    print("Dgraph: listo.")


if __name__ == "__main__":
    seed()
