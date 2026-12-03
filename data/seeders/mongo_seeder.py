"""Seeder para poblar la base de datos MongoDB."""
"""Seeder para poblar la base de datos MongoDB.

Uso (desde la raíz del proyecto):
    python data/seeders/mongo_seeder.py
o bien desde seed.py:
    from mongo_seeder import seed_mongo
"""
import os
import random
import sys
import uuid
from datetime import datetime, timedelta

# Permite ejecutar el archivo directamente: agrega la raíz del proyecto al path.
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from faker import Faker  # noqa: E402
from server.db.mongo_db import get_db, init_mongo  # noqa: E402

fake = Faker("en_US")

# Catálogo de CVE reales: (cve_id, título, cvss, severidad, exploit, software, versión, vendor, publicación)
CVES = [
    ("CVE-2022-3602", "OpenSSL X.509 email address buffer overflow", 7.5, "high", False,
     "OpenSSL", "3.0.1", "OpenSSL", datetime(2022, 11, 1)),
    ("CVE-2021-44228", "Apache Log4j2 remote code execution (Log4Shell)", 10.0, "critical", True,
     "Log4j", "2.14.1", "Apache", datetime(2021, 12, 10)),
    ("CVE-2017-0144", "Microsoft SMBv1 remote code execution (EternalBlue)", 8.1, "high", True,
     "Windows SMBv1", "1.0", "Microsoft", datetime(2017, 3, 14)),
    ("CVE-2021-34527", "Windows Print Spooler remote code execution (PrintNightmare)", 8.8, "high", True,
     "Print Spooler", "10.0", "Microsoft", datetime(2021, 7, 2)),
    ("CVE-2022-22965", "Spring Framework RCE (Spring4Shell)", 9.8, "critical", True,
     "Spring Framework", "5.3.17", "VMware", datetime(2022, 3, 31)),
    ("CVE-2021-3156", "Sudo heap-based buffer overflow (Baron Samedit)", 7.8, "high", True,
     "sudo", "1.8.31", "Sudo Project", datetime(2021, 1, 26)),
    ("CVE-2014-0160", "OpenSSL TLS heartbeat information disclosure (Heartbleed)", 7.5, "high", True,
     "OpenSSL", "1.0.1f", "OpenSSL", datetime(2014, 4, 7)),
    ("CVE-2023-4863", "libwebp heap buffer overflow", 8.8, "high", True,
     "Chrome", "115.0", "Google", datetime(2023, 9, 12)),
]

# Software sin vulnerabilidades conocidas para dar variedad.
SAFE_SOFTWARE = [
    {"name": "Python", "version": "3.12.1", "vendor": "PSF", "cve_ids": []},
    {"name": "Office", "version": "2021", "vendor": "Microsoft", "cve_ids": []},
    {"name": "Zoom", "version": "5.17", "vendor": "Zoom", "cve_ids": []},
    {"name": "Firefox", "version": "126.0", "vendor": "Mozilla", "cve_ids": []},
]

# Los IoC son ficticios (solo para pruebas).
MALWARE = [
    {"name": "Emotet", "family": "Emotet", "malware_type": "trojan",
     "description": "Troyano bancario que se propaga por correo y descarga otras amenazas.",
     "indicators": {"ips": ["185.220.101.4", "45.9.148.108"],
                    "hashes": ["44d88612fea8a8f36de82e1278abb02f"],
                    "domains": ["update-check.xyz"]},
     "exploited_cves": ["CVE-2017-0144"], "mitre_techniques": ["T1566", "T1021.002"],
     "first_seen": datetime(2014, 6, 1)},
    {"name": "WannaCry", "family": "WannaCry", "malware_type": "ransomware",
     "description": "Ransomware con propagación tipo gusano mediante SMBv1.",
     "indicators": {"ips": ["103.85.24.11"],
                    "hashes": ["db349b97c37d22f5ea1d1841e3c89eb4"],
                    "domains": ["iuqerfsodp9ifjaposdfjhgosurijfaewrwergwea.test"]},
     "exploited_cves": ["CVE-2017-0144"], "mitre_techniques": ["T1486", "T1210"],
     "first_seen": datetime(2017, 5, 12)},
    {"name": "LockBit", "family": "LockBit", "malware_type": "ransomware",
     "description": "Ransomware como servicio con cifrado rápido y exfiltración de datos.",
     "indicators": {"ips": ["91.92.109.43"],
                    "hashes": ["a1b2c3d4e5f60718293a4b5c6d7e8f90"],
                    "domains": ["lockbit-support.example"]},
     "exploited_cves": ["CVE-2021-44228"], "mitre_techniques": ["T1486", "T1490"],
     "first_seen": datetime(2019, 9, 1)},
    {"name": "Mirai", "family": "Mirai", "malware_type": "worm",
     "description": "Botnet que infecta dispositivos con credenciales por defecto.",
     "indicators": {"ips": ["198.51.100.23"],
                    "hashes": ["0f1e2d3c4b5a69788796a5b4c3d2e1f0"],
                    "domains": ["botnet-cnc.example"]},
     "exploited_cves": [], "mitre_techniques": ["T1110", "T1498"],
     "first_seen": datetime(2016, 8, 1)},
]

DEPARTMENTS = ["TI", "Finanzas", "RH", "Ventas", "Operaciones", "Legal"]
ROLES = ["Analista", "Gerente", "Ingeniero", "Coordinador", "Auxiliar"]
ANTIVIRUS = ["Defender", "CrowdStrike", "SentinelOne", "None"]
OS_LIST = [("Windows", "10 22H2"), ("Windows", "11 23H2"), ("Ubuntu", "22.04"), ("macOS", "14.4")]
SEVERITIES = ["LOW", "MEDIUM", "HIGH", "CRITICAL"]
STATUSES = ["open", "investigating", "contained", "closed"]
ANALYSTS = ["acastro", "lmontes", "icamerota"]


def _rand_date(start, end):
    return start + timedelta(seconds=random.randint(0, int((end - start).total_seconds())))


def _vuln_docs():
    return [{
        "cve_id": c[0], "title": c[1], "description": c[1] + ".",
        "cvss_score": float(c[2]), "severity": c[3], "exploit_available": c[4],
        "affected_software": [{"name": c[5], "versions": [c[6]]}],
        "published_date": c[8],
        "mitre_techniques": ["T1190"] if c[3] == "critical" else ["T1203"],
    } for c in CVES]


def _software_pool():
    pool = [{"name": c[5], "version": c[6], "vendor": c[7], "cve_ids": [c[0]]} for c in CVES]
    return pool + SAFE_SOFTWARE


def _gen_users(n):
    users = [{
        "username": "jperez", "full_name": "Juan Pérez", "email": "jperez@empresa.com",
        "department": "Finanzas", "role": "Analista", "privilege_level": "standard",
        "status": "active", "created_at": datetime(2024, 1, 15),
        "last_password_change": datetime(2026, 5, 2),
    }]
    seen = {"jperez"}
    while len(users) < n:
        first, last = fake.first_name(), fake.last_name()
        username = (first[0] + last).lower()
        if username in seen:
            continue
        seen.add(username)
        users.append({
            "username": username, "full_name": f"{first} {last}",
            "email": f"{username}@empresa.com",
            "department": random.choice(DEPARTMENTS), "role": random.choice(ROLES),
            "privilege_level": random.choices(["standard", "admin", "domain_admin"], [85, 12, 3])[0],
            "status": random.choices(["active", "suspended", "disabled"], [90, 6, 4])[0],
            "created_at": _rand_date(datetime(2020, 1, 1), datetime(2026, 1, 1)),
            "last_password_change": _rand_date(datetime(2026, 1, 1), datetime(2026, 11, 20)),
        })
    return users


def _gen_devices(n, users):
    pool = _software_pool()
    demo = {
        "mac_address": "AA:BB:CC:00:11:22", "hostname": "PC-104", "device_type": "workstation",
        "os": {"name": "Windows", "version": "10 22H2"}, "ip_address": "192.168.1.45",
        "owner_username": "jperez", "department": "Finanzas", "criticality": "medium",
        "location": "Guadalajara - Oficina 2",
        "software": [{"name": "OpenSSL", "version": "3.0.1", "vendor": "OpenSSL",
                      "cve_ids": ["CVE-2022-3602"]}],
        "open_ports": [135, 445, 3389],
        "config": {"firewall_enabled": False, "antivirus": "Defender",
                   "disk_encryption": True, "last_patch_date": datetime(2026, 6, 10)},
        "registered_at": datetime(2024, 1, 20),
    }
    devices, macs = [demo], {demo["mac_address"]}
    i = 0
    while len(devices) < n:
        i += 1
        mac = fake.mac_address().upper()
        if mac in macs:
            continue
        macs.add(mac)
        is_server = random.random() < 0.15
        user = random.choice(users)
        os_name, os_ver = random.choice(OS_LIST)
        devices.append({
            "mac_address": mac,
            "hostname": f"srv-{i:02d}" if is_server else f"PC-{100 + i}",
            "device_type": "server" if is_server else random.choice(["workstation", "laptop"]),
            "os": {"name": os_name, "version": os_ver},
            "ip_address": f"192.168.1.{random.randint(2, 250)}",
            "owner_username": user["username"], "department": user["department"],
            "criticality": random.choice(["high", "critical"]) if is_server
            else random.choices(["low", "medium", "high"], [50, 40, 10])[0],
            "location": random.choice(["Guadalajara", "CDMX", "Monterrey"]),
            "software": random.sample(pool, random.randint(1, 4)),
            "open_ports": random.sample([22, 80, 135, 443, 445, 3389, 8080], random.randint(1, 4)),
            "config": {
                "firewall_enabled": random.random() < 0.8,
                "antivirus": random.choice(ANTIVIRUS),
                "disk_encryption": random.random() < 0.7,
                "last_patch_date": _rand_date(datetime(2026, 3, 1), datetime(2026, 11, 20)),
            },
            "registered_at": _rand_date(datetime(2022, 1, 1), datetime(2026, 1, 1)),
        })
    return devices


def _gen_incidents(n, devices, users):
    titles = ["Escaneo de red sospechoso", "Fuerza bruta contra servidor", "Malware detectado en equipo",
              "Credenciales comprometidas", "Exfiltración de datos", "Explotación de vulnerabilidad"]
    incidents = [{
        "incident_id": "INC-482", "title": "Escaneo masivo desde PC-104",
        "description": "El dispositivo contactó 25 servidores distintos en 5 minutos.",
        "status": "investigating", "severity": "HIGH",
        "detected_at": datetime(2026, 11, 1, 10, 5), "closed_at": None,
        "affected_devices": ["AA:BB:CC:00:11:22"], "affected_users": ["jperez"],
        "related_cves": ["CVE-2022-3602"], "related_malware": ["Emotet"],
        "alert_ids": [str(uuid.uuid4())], "assigned_analyst": "acastro",
        "timeline": [{"timestamp": datetime(2026, 11, 1, 10, 10), "action": "Alerta recibida",
                      "analyst": "acastro", "note": "Cassandra reporta 25 destinos en 5 min."}],
    }]
    for k in range(1, n):
        status = random.choice(STATUSES)
        detected = _rand_date(datetime(2026, 9, 1), datetime(2026, 11, 27))
        closed = detected + timedelta(hours=random.randint(2, 120)) if status == "closed" else None
        affected = random.sample(devices, random.randint(1, 3))
        cves = sorted({c for d in affected for s in d["software"] for c in s["cve_ids"]})
        incidents.append({
            "incident_id": f"INC-{400 + k}", "title": random.choice(titles),
            "description": fake.sentence(nb_words=12),
            "status": status, "severity": random.choice(SEVERITIES),
            "detected_at": detected, "closed_at": closed,
            "affected_devices": [d["mac_address"] for d in affected],
            "affected_users": sorted({d["owner_username"] for d in affected}),
            "related_cves": cves,
            "related_malware": random.sample([m["name"] for m in MALWARE], random.randint(0, 2)),
            "alert_ids": [str(uuid.uuid4()) for _ in range(random.randint(1, 3))],
            "assigned_analyst": random.choice(ANALYSTS),
            "timeline": [{"timestamp": detected, "action": "Incidente creado",
                          "analyst": "sistema", "note": "Generado a partir de alertas."}],
        })
    return incidents


def seed_mongo(n_users=30, n_devices=60, n_incidents=20, reset=True, seed=42):
    """Crea la estructura (colecciones, validadores, índices) y carga datos sintéticos.

    reset=True vacía las colecciones antes de insertar (el seeder se puede repetir).
    """
    random.seed(seed)
    Faker.seed(seed)
    db = init_mongo()
    if reset:
        for name in ("users", "devices", "vulnerabilities", "malware", "incidents"):
            db[name].delete_many({})

    users = _gen_users(n_users)
    devices = _gen_devices(n_devices, users)
    db.users.insert_many(users)
    db.devices.insert_many(devices)
    db.vulnerabilities.insert_many(_vuln_docs())
    db.malware.insert_many([dict(m) for m in MALWARE])
    db.incidents.insert_many(_gen_incidents(n_incidents, devices, users))

    for name in ("users", "devices", "vulnerabilities", "malware", "incidents"):
        print(f"[+] {name}: {db[name].count_documents({})} documentos")


if __name__ == "__main__":
    seed_mongo()