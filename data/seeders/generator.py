"""Genera datos falsos para Cassandra: telemetría de red, logins y alertas.
Usa una semilla fija para que siempre salgan los mismos datos."""
import random
import unicodedata
import uuid
from datetime import date, datetime, time, timedelta

from faker import Faker

SEED = 42

# Caso demo: el equipo PC-104 es atacado el 1 de noviembre de 2026
DEMO_MAC = "AA:BB:CC:00:11:22"
DEMO_HOSTNAME = "PC-104"
DEMO_USER = "jperez"
DEMO_IP = "192.168.1.45"
DEMO_DATE = date(2026, 11, 1)
DEMO_SCAN_START = datetime(2026, 11, 1, 10, 5)

# (hostname, rol, puertos)
SERVIDORES = [
    ("srv-01", "domain_controller", [88, 389, 445]),
    ("srv-02", "file_server", [445, 139]),
    ("srv-03", "web_server", [80, 443]),
    ("srv-04", "db_server", [5432, 22]),
    ("srv-05", "mail_server", [25, 587, 993]),
    ("srv-06", "app_server", [8080, 8443]),
    ("srv-07", "backup_server", [22, 873]),
    ("srv-08", "vpn_gateway", [1194, 443]),
    ("srv-09", "erp_server", [443, 1433]),
    ("srv-10", "monitoring", [9090, 3000]),
    ("srv-11", "dev_server", [22, 8000]),
    ("srv-12", "hr_server", [443, 3306]),
]

IPS_EXTERNAS = ["8.8.8.8", "1.1.1.1", "142.250.72.14", "52.96.165.2", "185.220.101.4"]
IPS_MALICIOSAS = ["185.220.101.4", "91.219.236.18", "45.142.212.61"]
PUERTOS_UDP = [53, 123, 1194]
DEPARTAMENTOS = ["TI", "Finanzas", "RH", "Ventas", "Operaciones", "Legal"]


# Usuarios, servidores y dispositivos

def quitar_acentos(texto):
    # "Pérez" -> "perez"
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()


def crear_mundo(num_usuarios=30, num_dispositivos=40):
    rng = random.Random(SEED)
    fake = Faker("es_MX")
    Faker.seed(SEED)

    # el primer usuario es el del caso demo
    usuarios = [{"username": DEMO_USER, "full_name": "Juan Pérez", "department": "Finanzas"}]
    usados = {DEMO_USER}
    while len(usuarios) < num_usuarios:
        nombre = fake.first_name()
        apellido = fake.last_name().split()[0]
        username = quitar_acentos(nombre[0] + apellido)   # Ana López -> alopez
        if username in usados:
            continue
        usados.add(username)
        usuarios.append({"username": username,
                         "full_name": f"{nombre} {apellido}",
                         "department": rng.choice(DEPARTAMENTOS)})

    # srv-01 -> 10.0.5.5, srv-02 -> 10.0.5.10, ...
    servidores = []
    for i, (hostname, rol, puertos) in enumerate(SERVIDORES, start=1):
        servidores.append({"hostname": hostname, "role": rol, "ports": puertos,
                           "ip_address": f"10.0.5.{i * 5}"})

    # el primer dispositivo es el PC-104
    dispositivos = [{"mac_address": DEMO_MAC, "hostname": DEMO_HOSTNAME,
                     "ip_address": DEMO_IP, "owner_username": DEMO_USER}]
    macs_usadas = {DEMO_MAC}
    ips_usadas = {DEMO_IP}
    while len(dispositivos) < num_dispositivos:
        mac = "AA:BB:CC"
        for _ in range(3):
            mac = mac + ":" + format(rng.randint(0, 255), "02X")
        ip = f"192.168.{rng.choice([1, 2])}.{rng.randint(10, 250)}"
        if mac in macs_usadas or ip in ips_usadas:
            continue
        macs_usadas.add(mac)
        ips_usadas.add(ip)
        dueno = usuarios[len(dispositivos) % len(usuarios)]["username"]
        # PC-101, PC-102, ... saltando el 104, que ya es el equipo del caso demo
        numero = 100 + len(dispositivos)
        if numero >= 104:
            numero = numero + 1
        dispositivos.append({"mac_address": mac,
                             "hostname": f"PC-{numero}",
                             "ip_address": ip,
                             "owner_username": dueno})

    return {"usuarios": usuarios, "servidores": servidores, "dispositivos": dispositivos}


# Funciones de ayuda

def nuevo_uuid(rng):
    return uuid.UUID(int=rng.getrandbits(128), version=4)


def hora_aleatoria(rng, dia, hora_inicio=7, hora_fin=21):
    segundos = rng.randint(hora_inicio * 3600, hora_fin * 3600 - 1)
    return datetime.combine(dia, time.min) + timedelta(seconds=segundos,
                                                        milliseconds=rng.randint(0, 999))


def lista_de_dias(inicio, cuantos):
    dias = []
    for i in range(cuantos):
        dias.append(inicio + timedelta(days=i))
    return dias


# Telemetría de red (RF-C1, RF-C2, RF-C3)

def evento_red(rng, dispositivo, ts, ip_destino, puerto, accion=None):
    if accion is None:
        if rng.random() < 0.93:
            accion = "ALLOW"
        else:
            accion = "DENY"

    if puerto in PUERTOS_UDP:
        protocolo = "UDP"
    else:
        protocolo = "TCP"

    return {
        "event_id": nuevo_uuid(rng),
        "mac_address": dispositivo["mac_address"],
        "event_date": ts.date(),
        "event_timestamp": ts,
        "source_ip": dispositivo["ip_address"],
        "destination_ip": ip_destino,
        "source_port": rng.randint(49152, 65535),
        "destination_port": puerto,
        "protocol": protocolo,
        "bytes_sent": rng.randint(200, 2_000_000),
        "bytes_received": rng.randint(200, 20_000_000),
        "action": accion,
    }


def generar_telemetria(mundo, dias, rng):
    eventos = []
    for disp in mundo["dispositivos"]:
        favoritos = rng.sample(mundo["servidores"], rng.randint(2, 4))
        for dia in dias:
            for _ in range(rng.randint(20, 50)):
                ts = hora_aleatoria(rng, dia)
                if rng.random() < 0.15:
                    # tráfico a internet
                    eventos.append(evento_red(rng, disp, ts, rng.choice(IPS_EXTERNAS),
                                              rng.choice([53, 443, 80])))
                else:
                    srv = rng.choice(favoritos)
                    eventos.append(evento_red(rng, disp, ts, srv["ip_address"],
                                              rng.choice(srv["ports"])))
    return eventos


def generar_escaneo_demo(mundo, rng):
    # PC-104 contacta 30 destinos distintos entre 10:05 y 10:10
    demo = mundo["dispositivos"][0]
    destinos = []
    for servidor in mundo["servidores"]:
        destinos.append(servidor["ip_address"])
    for disp in mundo["dispositivos"][1:19]:
        destinos.append(disp["ip_address"])

    eventos = []
    for i, ip in enumerate(destinos):
        ts = DEMO_SCAN_START + timedelta(seconds=i * 9)   # uno cada 9 segundos
        puerto = rng.choice([22, 135, 445, 3389, 5432])
        if rng.random() < 0.4:
            accion = "DENY"
        else:
            accion = "ALLOW"
        eventos.append(evento_red(rng, demo, ts, ip, puerto, accion))
    return eventos


# Inicios de sesión (RF-C4, RF-C5)

def evento_login(rng, username, dispositivo, ts, sistema, exitoso, razon):
    return {
        "event_id": nuevo_uuid(rng),
        "username": username,
        "event_month": ts.strftime("%Y-%m"),
        "event_date": ts.date(),
        "event_timestamp": ts,
        "mac_address": dispositivo["mac_address"],
        "source_ip": dispositivo["ip_address"],
        "target_system": sistema,
        "auth_method": rng.choice(["password", "kerberos", "ntlm", "mfa"]),
        "success": exitoso,
        "failure_reason": razon,
    }


def generar_logins(mundo, dias, rng):
    sistemas = ["vpn", "o365", "erp"]
    for servidor in mundo["servidores"]:
        sistemas.append(servidor["hostname"])
    razones = ["bad_password", "bad_password", "account_locked", "expired_password", "mfa_failed"]

    # usuario -> lista de sus equipos
    equipos_de = {}
    for d in mundo["dispositivos"]:
        dueno = d["owner_username"]
        if dueno not in equipos_de:
            equipos_de[dueno] = []
        equipos_de[dueno].append(d)

    logins = []
    for usuario in mundo["usuarios"]:
        if usuario["username"] in equipos_de:
            sus_equipos = equipos_de[usuario["username"]]
        else:
            sus_equipos = [mundo["dispositivos"][0]]
        for dia in dias:
            for _ in range(rng.randint(2, 6)):
                exitoso = rng.random() < 0.9
                if exitoso:
                    razon = None
                else:
                    razon = rng.choice(razones)
                logins.append(evento_login(rng, usuario["username"], rng.choice(sus_equipos),
                                           hora_aleatoria(rng, dia), rng.choice(sistemas),
                                           exitoso, razon))

    # caso demo: 45 intentos fallidos desde PC-104 contra srv-01
    demo = mundo["dispositivos"][0]
    victimas = ["administrator", "admin"]
    for u in mundo["usuarios"][1:9]:
        victimas.append(u["username"])
    inicio = datetime(2026, 11, 1, 10, 12)
    for i in range(45):
        ts = inicio + timedelta(seconds=i * 13)
        logins.append(evento_login(rng, rng.choice(victimas), demo, ts, "srv-01",
                                   False, "bad_password"))
    # al final entra con "admin"
    logins.append(evento_login(rng, "admin", demo, inicio + timedelta(minutes=11), "srv-01",
                               True, None))
    return logins


# Alertas (RF-C6, RF-C7, RF-C8)

# tipo -> (severidad, descripción)
TIPOS_ALERTA = {
    "PORT_SCAN": ("HIGH", "Escaneo de puertos: {n} destinos distintos en 5 minutos"),
    "BRUTE_FORCE": ("CRITICAL", "Fuerza bruta: {n} inicios de sesión fallidos desde la misma IP"),
    "MALWARE_BEACON": ("CRITICAL", "Conexiones periódicas a IP de C2 conocida ({ip})"),
    "DATA_EXFILTRATION": ("HIGH", "Volumen de salida anómalo hacia {ip}"),
    "POLICY_VIOLATION": ("LOW", "Uso de puerto no autorizado hacia {ip}"),
    "SUSPICIOUS_LOGIN": ("MEDIUM", "Inicio de sesión fuera de horario desde {ip}"),
}


def evento_alerta(rng, dispositivo, ts, tipo, severidad, descripcion, ip_destino):
    return {
        "alert_id": nuevo_uuid(rng),
        "event_date": ts.date(),
        "event_month": ts.strftime("%Y-%m"),
        "event_timestamp": ts,
        "mac_address": dispositivo["mac_address"],
        "alert_type": tipo,
        "severity": severidad,
        "source_ip": dispositivo["ip_address"],
        "destination_ip": ip_destino,
        "description": descripcion,
    }


def generar_alertas(mundo, dias, rng):
    alertas = []

    # alertas normales en equipos aleatorios
    for dia in dias:
        for _ in range(rng.randint(6, 14)):
            disp = rng.choice(mundo["dispositivos"][1:])
            tipo = rng.choice(list(TIPOS_ALERTA))
            severidad, plantilla = TIPOS_ALERTA[tipo]
            if rng.random() < 0.3:
                severidad = rng.choice(["LOW", "MEDIUM", "HIGH", "CRITICAL"])
            if tipo in ("MALWARE_BEACON", "DATA_EXFILTRATION"):
                ip = rng.choice(IPS_MALICIOSAS)
            else:
                ip = rng.choice(IPS_EXTERNAS)
            alertas.append(evento_alerta(rng, disp, hora_aleatoria(rng, dia, 0, 24), tipo,
                                         severidad, plantilla.format(n=rng.randint(5, 40), ip=ip),
                                         ip))

    # las 5 alertas del caso demo
    demo = mundo["dispositivos"][0]
    alertas += [
        evento_alerta(rng, demo, datetime(2026, 11, 1, 10, 10, 2), "PORT_SCAN", "HIGH",
                      "Escaneo de puertos: 30 destinos distintos en 5 minutos", None),
        evento_alerta(rng, demo, datetime(2026, 11, 1, 10, 22, 40), "BRUTE_FORCE", "CRITICAL",
                      "Fuerza bruta: 45 inicios de sesión fallidos hacia srv-01", "10.0.5.5"),
        evento_alerta(rng, demo, datetime(2026, 11, 1, 10, 23, 15), "SUSPICIOUS_LOGIN", "MEDIUM",
                      "Inicio de sesión exitoso de 'admin' tras múltiples fallos", "10.0.5.5"),
        evento_alerta(rng, demo, datetime(2026, 11, 1, 10, 41, 0), "LATERAL_MOVEMENT", "CRITICAL",
                      "Acceso SMB/RDP a 6 equipos internos desde PC-104", "10.0.5.20"),
        evento_alerta(rng, demo, datetime(2026, 11, 1, 11, 2, 30), "DATA_EXFILTRATION", "CRITICAL",
                      "1.8 GB enviados desde srv-04 hacia 185.220.101.4", "185.220.101.4"),
    ]
    return alertas
