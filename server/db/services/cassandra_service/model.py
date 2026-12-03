"""Consultas CQL de Cassandra (RF-C1 a RF-C8)."""
from datetime import timedelta

from cassandra import ConsistencyLevel

from db.cassandra_db import get_session

consultas = {}


def preparar():
    # se preparan una sola vez y luego se reutilizan
    session = get_session()

    # RF-C1: tráfico de un dispositivo en un día y rango de horas
    consultas["trafico_dispositivo"] = session.prepare("""
        SELECT event_timestamp, source_ip, destination_ip, destination_port,
               protocol, bytes_sent, bytes_received, action
        FROM network_telemetry_by_device
        WHERE mac_address = ? AND event_date = ?
          AND event_timestamp >= ? AND event_timestamp < ?
    """)

    # RF-C2: conexiones que recibió un servidor en un día y rango de horas
    consultas["conexiones_servidor"] = session.prepare("""
        SELECT event_timestamp, mac_address, source_ip, destination_port, protocol, action
        FROM connections_by_destination
        WHERE destination_ip = ? AND event_date = ?
          AND event_timestamp >= ? AND event_timestamp < ?
    """)

    # RF-C3: cuántos destinos distintos contactó un equipo en 5 minutos, y cuáles
    consultas["contar_destinos"] = session.prepare("""
        SELECT COUNT(*) AS distinct_destinations
        FROM device_destinations_by_window
        WHERE mac_address = ? AND window_start = ?
    """)
    consultas["lista_destinos"] = session.prepare("""
        SELECT destination_ip, last_seen, last_destination_port
        FROM device_destinations_by_window
        WHERE mac_address = ? AND window_start = ?
    """)

    # RF-C4: logins de un usuario en un mes
    consultas["logins_usuario"] = session.prepare("""
        SELECT event_timestamp, mac_address, source_ip, target_system, auth_method, success
        FROM login_events_by_user
        WHERE username = ? AND event_month = ?
    """)

    # RF-C5: logins fallidos desde una IP en un día
    consultas["logins_fallidos_ip"] = session.prepare("""
        SELECT event_timestamp, username, mac_address, target_system, failure_reason
        FROM failed_logins_by_source_ip
        WHERE source_ip = ? AND event_date = ?
    """)

    # RF-C6: alertas de un día
    consultas["alertas_dia"] = session.prepare("""
        SELECT event_timestamp, alert_id, mac_address, alert_type, severity, description
        FROM security_alerts_by_date
        WHERE event_date = ?
    """)

    # RF-C7: alertas de un día por severidad
    consultas["alertas_severidad"] = session.prepare("""
        SELECT event_timestamp, alert_id, mac_address, alert_type, description
        FROM alerts_by_severity_and_date
        WHERE severity = ? AND event_date = ?
    """)

    # RF-C8: alertas de un dispositivo en un mes
    consultas["alertas_dispositivo"] = session.prepare("""
        SELECT event_timestamp, alert_id, alert_type, severity, description
        FROM alerts_by_device
        WHERE mac_address = ? AND event_month = ?
    """)

    # las alertas se leen con LOCAL_QUORUM, lo demás con LOCAL_ONE
    for nombre in consultas:
        consultas[nombre].consistency_level = ConsistencyLevel.LOCAL_ONE
    consultas["alertas_dia"].consistency_level = ConsistencyLevel.LOCAL_QUORUM
    consultas["alertas_severidad"].consistency_level = ConsistencyLevel.LOCAL_QUORUM
    consultas["alertas_dispositivo"].consistency_level = ConsistencyLevel.LOCAL_QUORUM


def ejecutar(nombre, parametros):
    if len(consultas) == 0:
        preparar()

    resultado = get_session().execute(consultas[nombre], parametros)
    return list(resultado)


# RF-C1: tráfico de un dispositivo en un día y rango de horas
def get_device_traffic(mac_address, event_date, inicio, fin):
    return ejecutar("trafico_dispositivo", (mac_address, event_date, inicio, fin))


# RF-C2: conexiones que recibió un servidor en un día y rango de horas
def get_connections_by_destination(destination_ip, event_date, inicio, fin):
    return ejecutar("conexiones_servidor", (destination_ip, event_date, inicio, fin))


# RF-C3: destinos distintos que contactó un equipo en 5 minutos
def inicio_de_ventana(hora):
    # 10:07:33 -> 10:05:00
    minuto = hora.minute - (hora.minute % 5)
    return hora.replace(minute=minuto, second=0, microsecond=0)


def get_device_destinations(mac_address, hora):
    ventana = inicio_de_ventana(hora)

    conteo = ejecutar("contar_destinos", (mac_address, ventana))
    destinos = ejecutar("lista_destinos", (mac_address, ventana))

    total = conteo[0]["distinct_destinations"]

    return {
        "window_start": ventana,
        "window_end": ventana + timedelta(minutes=5),
        "distinct_destinations": total,
        "destinations": destinos,
    }


# RF-C4: logins de un usuario en un mes
def get_user_logins(username, event_month):
    return ejecutar("logins_usuario", (username, event_month))


# RF-C5: logins fallidos desde una IP en un día
def get_failed_logins_by_ip(source_ip, event_date):
    return ejecutar("logins_fallidos_ip", (source_ip, event_date))


# RF-C6: alertas de un día
def get_alerts_by_date(event_date):
    return ejecutar("alertas_dia", (event_date,))


# RF-C7: alertas de un día por severidad
def get_alerts_by_severity(severity, event_date):
    return ejecutar("alertas_severidad", (severity, event_date))


# RF-C8: alertas de un dispositivo en un mes
def get_alerts_by_device(mac_address, event_month):
    return ejecutar("alertas_dispositivo", (mac_address, event_month))
