"""Crea las tablas de Cassandra y las llena con los datos de generator.py.
Uso: python seed.py cassandra"""
import os
import random
import time

from cassandra import ConsistencyLevel
from cassandra.cluster import Cluster, NoHostAvailable
from cassandra.concurrent import execute_concurrent_with_args
from cassandra.query import BatchStatement, BatchType

import generator as gen

HOSTS = os.getenv("CASSANDRA_HOSTS", "127.0.0.1").split(",")
PORT = int(os.getenv("CASSANDRA_PORT", "9042"))
KEYSPACE = os.getenv("CASSANDRA_KEYSPACE", "ciber_platform")

CARPETA_ACTUAL = os.path.dirname(os.path.abspath(__file__))
ARCHIVO_ESQUEMA = os.path.join(CARPETA_ACTUAL, "..", "schema", "cassandra_schema.cql")

DIAS_A_GENERAR = 3

TABLAS = [
    "network_telemetry_by_device",    # RF-C1
    "connections_by_destination",     # RF-C2
    "device_destinations_by_window",  # RF-C3
    "login_events_by_user",           # RF-C4
    "failed_logins_by_source_ip",     # RF-C5
    "security_alerts_by_date",        # RF-C6
    "alerts_by_severity_and_date",    # RF-C7
    "alerts_by_device",               # RF-C8
]


def conectar(intentos=30, espera=5):
    # Cassandra tarda en arrancar en Docker, así que reintentamos
    for intento in range(1, intentos + 1):
        try:
            cluster = Cluster(HOSTS, port=PORT)
            session = cluster.connect()
            return cluster, session
        except NoHostAvailable:
            print(f"  Cassandra no responde todavía ({intento}/{intentos}), esperando {espera}s...")
            time.sleep(espera)
    raise SystemExit("No se pudo conectar a Cassandra. ¿Ya corriste 'docker compose up -d'?")


def crear_esquema(session):
    # Quitamos los comentarios (--) antes de partir por ';'
    lineas_limpias = []
    with open(ARCHIVO_ESQUEMA, encoding="utf-8") as archivo:
        contenido = archivo.read()
    for linea in contenido.splitlines():
        lineas_limpias.append(linea.split("--")[0])
    texto = "\n".join(lineas_limpias)

    for sentencia in texto.split(";"):
        cql = sentencia.strip()

        if cql == "":
            continue
        if cql.upper().startswith("USE "):
            # USE solo funciona en cqlsh, en Python se usa set_keyspace
            session.set_keyspace(cql.split()[1])
            continue

        session.execute(cql, timeout=60)

    session.set_keyspace(KEYSPACE)


def vaciar_tablas(session):
    # para no duplicar datos si se corre otra vez
    for tabla in TABLAS:
        session.execute(f"TRUNCATE {tabla}", timeout=60)


def preparar_inserts(session):
    st = {}

    # RF-C1
    st["telemetria"] = session.prepare("""
        INSERT INTO network_telemetry_by_device (mac_address, event_date, event_timestamp,
            event_id, source_ip, destination_ip, source_port, destination_port, protocol,
            bytes_sent, bytes_received, action)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""")

    # RF-C2
    st["por_destino"] = session.prepare("""
        INSERT INTO connections_by_destination (destination_ip, event_date, event_timestamp,
            event_id, mac_address, source_ip, destination_port, protocol, action)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""")

    # RF-C3
    st["ventana"] = session.prepare("""
        INSERT INTO device_destinations_by_window (mac_address, window_start, destination_ip,
            last_seen, last_destination_port)
        VALUES (?, ?, ?, ?, ?)""")

    # RF-C4
    st["login"] = session.prepare("""
        INSERT INTO login_events_by_user (username, event_month, event_timestamp, event_id,
            mac_address, source_ip, target_system, auth_method, success)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""")

    # RF-C5
    st["login_fallido"] = session.prepare("""
        INSERT INTO failed_logins_by_source_ip (source_ip, event_date, event_timestamp, event_id,
            username, mac_address, target_system, failure_reason)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)""")

    # RF-C6
    st["alerta_fecha"] = session.prepare("""
        INSERT INTO security_alerts_by_date (event_date, event_timestamp, alert_id, mac_address,
            alert_type, severity, source_ip, destination_ip, description)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""")

    # RF-C7
    st["alerta_severidad"] = session.prepare("""
        INSERT INTO alerts_by_severity_and_date (severity, event_date, event_timestamp, alert_id,
            mac_address, alert_type, source_ip, destination_ip, description)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""")

    # RF-C8
    st["alerta_dispositivo"] = session.prepare("""
        INSERT INTO alerts_by_device (mac_address, event_month, event_timestamp, alert_id,
            alert_type, severity, source_ip, destination_ip, description)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""")

    # alertas con LOCAL_QUORUM, lo demás con LOCAL_ONE
    for nombre, sentencia in st.items():
        if nombre.startswith("alerta"):
            sentencia.consistency_level = ConsistencyLevel.LOCAL_QUORUM
        else:
            sentencia.consistency_level = ConsistencyLevel.LOCAL_ONE

    return st


def insertar_muchos(session, sentencia, filas, nombre):
    # inserta hasta 100 filas al mismo tiempo
    execute_concurrent_with_args(session, sentencia, filas, concurrency=100,
                                 raise_on_first_error=True)
    print("  " + nombre + ":", len(filas), "filas")


def inicio_de_ventana(ts):
    # 10:07:33 -> 10:05:00
    minuto = ts.minute - (ts.minute % 5)
    return ts.replace(minute=minuto, second=0, microsecond=0)


def cargar_telemetria(session, st, eventos):
    # RF-C1
    filas = []
    for e in eventos:
        filas.append((e["mac_address"], e["event_date"], e["event_timestamp"], e["event_id"],
                      e["source_ip"], e["destination_ip"], e["source_port"],
                      e["destination_port"], e["protocol"], e["bytes_sent"],
                      e["bytes_received"], e["action"]))
    insertar_muchos(session, st["telemetria"], filas, "network_telemetry_by_device")

    # RF-C2
    filas = []
    for e in eventos:
        filas.append((e["destination_ip"], e["event_date"], e["event_timestamp"], e["event_id"],
                      e["mac_address"], e["source_ip"], e["destination_port"], e["protocol"],
                      e["action"]))
    insertar_muchos(session, st["por_destino"], filas, "connections_by_destination")

    # RF-C3: uno por uno y en orden, para que last_seen quede con la última conexión
    for e in eventos:
        session.execute(st["ventana"], (e["mac_address"], inicio_de_ventana(e["event_timestamp"]),
                                        e["destination_ip"], e["event_timestamp"],
                                        e["destination_port"]))
    print("  device_destinations_by_window:", len(eventos), "upserts")


def cargar_logins(session, st, logins):
    # RF-C4
    filas = []
    for l in logins:
        filas.append((l["username"], l["event_month"], l["event_timestamp"], l["event_id"],
                      l["mac_address"], l["source_ip"], l["target_system"], l["auth_method"],
                      l["success"]))
    insertar_muchos(session, st["login"], filas, "login_events_by_user")

    # RF-C5: solo los fallidos
    filas = []
    for l in logins:
        if not l["success"]:
            filas.append((l["source_ip"], l["event_date"], l["event_timestamp"], l["event_id"],
                          l["username"], l["mac_address"], l["target_system"],
                          l["failure_reason"]))
    insertar_muchos(session, st["login_fallido"], filas, "failed_logins_by_source_ip")


def cargar_alertas(session, st, alertas):
    # cada alerta va a 3 tablas en un BATCH, para que se guarde en todas o en ninguna
    for a in alertas:
        batch = BatchStatement(batch_type=BatchType.LOGGED,
                               consistency_level=ConsistencyLevel.LOCAL_QUORUM)
        # RF-C6
        batch.add(st["alerta_fecha"], (a["event_date"], a["event_timestamp"], a["alert_id"],
                                       a["mac_address"], a["alert_type"], a["severity"],
                                       a["source_ip"], a["destination_ip"], a["description"]))
        # RF-C7
        batch.add(st["alerta_severidad"], (a["severity"], a["event_date"], a["event_timestamp"],
                                           a["alert_id"], a["mac_address"], a["alert_type"],
                                           a["source_ip"], a["destination_ip"], a["description"]))
        # RF-C8
        batch.add(st["alerta_dispositivo"], (a["mac_address"], a["event_month"],
                                             a["event_timestamp"], a["alert_id"], a["alert_type"],
                                             a["severity"], a["source_ip"], a["destination_ip"],
                                             a["description"]))
        session.execute(batch)
    print("  alertas (BATCH a 3 tablas):", len(alertas), "alertas")


def obtener_hora(evento):
    return evento["event_timestamp"]


def seed():
    rng = random.Random(gen.SEED)
    mundo = gen.crear_mundo()
    dias = gen.lista_de_dias(gen.DEMO_DATE, DIAS_A_GENERAR)

    print("Cassandra: conectando...")
    cluster, session = conectar()
    try:
        crear_esquema(session)
        vaciar_tablas(session)
        st = preparar_inserts(session)

        telemetria = gen.generar_telemetria(mundo, dias, rng) + gen.generar_escaneo_demo(mundo, rng)
        telemetria.sort(key=obtener_hora)   # ordenados por hora
        logins = gen.generar_logins(mundo, dias, rng)
        alertas = gen.generar_alertas(mundo, dias, rng)

        cargar_telemetria(session, st, telemetria)
        cargar_logins(session, st, logins)
        cargar_alertas(session, st, alertas)
    finally:
        cluster.shutdown()
    print("Cassandra: listo.")


if __name__ == "__main__":
    seed()
