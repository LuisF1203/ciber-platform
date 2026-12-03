"""Configuración y conexión a la base de datos MongoDB."""
"""Configuración y conexión a la base de datos MongoDB."""
import os

from pymongo import MongoClient, ASCENDING, DESCENDING
from pymongo.errors import CollectionInvalid

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = os.getenv("MONGO_DB", "ciber_platform")

_client = None


def get_client():
    """Devuelve un único MongoClient para todo el proceso."""
    global _client
    if _client is None:
        _client = MongoClient(MONGO_URI)
    return _client


def get_db():
    """Devuelve la base ciber_platform."""
    return get_client()[DB_NAME]


# ---------------------------------------------------------------------------
# Validación de esquema ($jsonSchema): solo se exigen los campos clave.
# ---------------------------------------------------------------------------
VALIDATORS = {
    "users": {
        "bsonType": "object",
        "required": ["username", "full_name", "privilege_level", "status"],
        "properties": {
            "username": {"bsonType": "string"},
            "full_name": {"bsonType": "string"},
            "email": {"bsonType": "string"},
            "department": {"bsonType": "string"},
            "role": {"bsonType": "string"},
            "privilege_level": {"enum": ["standard", "admin", "domain_admin"]},
            "status": {"enum": ["active", "suspended", "disabled"]},
            "created_at": {"bsonType": "date"},
            "last_password_change": {"bsonType": "date"},
        },
    },
    "devices": {
        "bsonType": "object",
        "required": ["mac_address", "hostname", "device_type", "criticality"],
        "properties": {
            "mac_address": {"bsonType": "string"},
            "hostname": {"bsonType": "string"},
            "device_type": {"enum": ["workstation", "laptop", "server", "database"]},
            "os": {"bsonType": "object"},
            "ip_address": {"bsonType": "string"},
            "owner_username": {"bsonType": "string"},
            "criticality": {"enum": ["low", "medium", "high", "critical"]},
            "software": {
                "bsonType": "array",
                "items": {
                    "bsonType": "object",
                    "required": ["name", "version"],
                    "properties": {
                        "name": {"bsonType": "string"},
                        "version": {"bsonType": "string"},
                        "vendor": {"bsonType": "string"},
                        "cve_ids": {"bsonType": "array", "items": {"bsonType": "string"}},
                    },
                },
            },
            "open_ports": {"bsonType": "array", "items": {"bsonType": "int"}},
            "config": {
                "bsonType": "object",
                "properties": {
                    "firewall_enabled": {"bsonType": "bool"},
                    "antivirus": {"bsonType": "string"},
                    "disk_encryption": {"bsonType": "bool"},
                    "last_patch_date": {"bsonType": "date"},
                },
            },
            "registered_at": {"bsonType": "date"},
        },
    },
    "vulnerabilities": {
        "bsonType": "object",
        "required": ["cve_id", "cvss_score", "severity"],
        "properties": {
            "cve_id": {"bsonType": "string"},
            "cvss_score": {"bsonType": ["double", "int"], "minimum": 0, "maximum": 10},
            "severity": {"enum": ["low", "medium", "high", "critical"]},
            "exploit_available": {"bsonType": "bool"},
            "published_date": {"bsonType": "date"},
        },
    },
    "malware": {
        "bsonType": "object",
        "required": ["name", "malware_type"],
        "properties": {
            "name": {"bsonType": "string"},
            "malware_type": {"enum": ["ransomware", "trojan", "worm", "backdoor"]},
            "indicators": {
                "bsonType": "object",
                "properties": {
                    "ips": {"bsonType": "array", "items": {"bsonType": "string"}},
                    "hashes": {"bsonType": "array", "items": {"bsonType": "string"}},
                    "domains": {"bsonType": "array", "items": {"bsonType": "string"}},
                },
            },
            "first_seen": {"bsonType": "date"},
        },
    },
    "incidents": {
        "bsonType": "object",
        "required": ["incident_id", "title", "status", "severity", "detected_at"],
        "properties": {
            "incident_id": {"bsonType": "string"},
            "status": {"enum": ["open", "investigating", "contained", "closed"]},
            "severity": {"enum": ["LOW", "MEDIUM", "HIGH", "CRITICAL"]},
            "detected_at": {"bsonType": "date"},
            "closed_at": {"bsonType": ["date", "null"]},
            "affected_devices": {"bsonType": "array", "items": {"bsonType": "string"}},
            "related_cves": {"bsonType": "array", "items": {"bsonType": "string"}},
            "related_malware": {"bsonType": "array", "items": {"bsonType": "string"}},
            "alert_ids": {"bsonType": "array", "items": {"bsonType": "string"}},
        },
    },
}

# ---------------------------------------------------------------------------
# Índices (sección "Índices y optimizaciones" del documento)
# ---------------------------------------------------------------------------
INDEXES = {
    "users": [
        ([("username", ASCENDING)], {"unique": True}),
    ],
    "devices": [
        ([("mac_address", ASCENDING)], {"unique": True}),
        ([("owner_username", ASCENDING)], {}),
        ([("software.cve_ids", ASCENDING)], {}),                                    # multikey
        ([("criticality", ASCENDING), ("config.last_patch_date", ASCENDING)], {}),  # compuesto
    ],
    "vulnerabilities": [
        ([("cve_id", ASCENDING)], {"unique": True}),
    ],
    "malware": [
        ([("name", ASCENDING)], {"unique": True}),
        ([("indicators.ips", ASCENDING)], {}),
        ([("indicators.hashes", ASCENDING)], {}),
        ([("indicators.domains", ASCENDING)], {}),
    ],
    "incidents": [
        ([("incident_id", ASCENDING)], {"unique": True}),
        ([("detected_at", DESCENDING)], {}),
    ],
}


def create_collections(db):
    """Crea cada colección con su validador; si ya existe, actualiza el validador."""
    for name, schema in VALIDATORS.items():
        try:
            db.create_collection(name, validator={"$jsonSchema": schema})
            print(f"[+] Colección creada: {name}")
        except CollectionInvalid:
            db.command("collMod", name, validator={"$jsonSchema": schema})
            print(f"[=] Colección ya existía, validador actualizado: {name}")


def create_indexes(db):
    for name, idx_list in INDEXES.items():
        for keys, opts in idx_list:
            db[name].create_index(keys, **opts)
    print("[+] Índices creados")


def init_mongo():
    """Crea colecciones, validadores e índices. Se puede ejecutar varias veces."""
    db = get_db()
    get_client().admin.command("ping")  # verifica conexión
    create_collections(db)
    create_indexes(db)
    return db


if __name__ == "__main__":
    init_mongo()