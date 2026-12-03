"""Consultas y operaciones a la base de datos MongoDB en MQL (MongoDB Query Language)."""
"""Consultas y operaciones a la base de datos MongoDB en MQL (MongoDB Query Language).

Una función por requerimiento (RF-M1 a RF-M8). Todas reciben parámetros y
regresan datos listos para convertirse a JSON (sin _id).
"""
from datetime import datetime

from server.db.mongo_db import get_db


def _db():
    return get_db()


# RF-M1. Ficha completa de un dispositivo por MAC
def get_device_by_mac(mac_address):
    return _db().devices.find_one({"mac_address": mac_address}, {"_id": 0})


# RF-M2. Usuario con todos sus dispositivos asignados (aggregation)
def get_user_with_devices(username):
    pipeline = [
        {"$match": {"username": username}},
        {"$lookup": {"from": "devices", "localField": "username",
                     "foreignField": "owner_username", "as": "devices"}},
        {"$project": {
            "_id": 0, "username": 1, "full_name": 1, "department": 1,
            "privilege_level": 1, "status": 1,
            "total_devices": {"$size": "$devices"},
            "devices": {"$map": {"input": "$devices", "as": "d", "in": {
                "mac_address": "$$d.mac_address", "hostname": "$$d.hostname",
                "device_type": "$$d.device_type", "ip_address": "$$d.ip_address",
                "criticality": "$$d.criticality"}}}}},
    ]
    result = list(_db().users.aggregate(pipeline))
    return result[0] if result else None


# RF-M3. Vulnerabilidades de un dispositivo ordenadas por CVSS (aggregation)
def get_device_vulnerabilities(mac_address):
    pipeline = [
        {"$match": {"mac_address": mac_address}},
        {"$unwind": "$software"},
        {"$unwind": "$software.cve_ids"},
        {"$lookup": {"from": "vulnerabilities", "localField": "software.cve_ids",
                     "foreignField": "cve_id", "as": "vuln"}},
        {"$unwind": "$vuln"},
        {"$project": {
            "_id": 0, "hostname": 1,
            "software": "$software.name", "version": "$software.version",
            "cve_id": "$vuln.cve_id", "cvss_score": "$vuln.cvss_score",
            "severity": "$vuln.severity",
            "exploit_available": "$vuln.exploit_available"}},
        {"$sort": {"cvss_score": -1}},
    ]
    return list(_db().devices.aggregate(pipeline))


# RF-M4. Dispositivos con software afectado por un CVE
def get_devices_by_cve(cve_id):
    return list(_db().devices.find(
        {"software.cve_ids": cve_id},
        {"_id": 0, "mac_address": 1, "hostname": 1, "ip_address": 1,
         "owner_username": 1, "criticality": 1}))


# RF-M5. Dispositivos críticos/altos con parche anterior a una fecha
def get_critical_unpatched_devices(before_date):
    """before_date: datetime (o string 'YYYY-MM-DD')."""
    if isinstance(before_date, str):
        before_date = datetime.strptime(before_date, "%Y-%m-%d")
    return list(_db().devices.find(
        {"criticality": {"$in": ["high", "critical"]},
         "config.last_patch_date": {"$lt": before_date}},
        {"_id": 0, "mac_address": 1, "hostname": 1, "criticality": 1,
         "config.last_patch_date": 1}
    ).sort("config.last_patch_date", 1))


# RF-M6. Malware asociado a un indicador de compromiso (IP, hash o dominio)
def get_malware_by_ioc(ioc):
    return list(_db().malware.find(
        {"$or": [{"indicators.ips": ioc},
                 {"indicators.hashes": ioc},
                 {"indicators.domains": ioc}]},
        {"_id": 0, "name": 1, "family": 1, "malware_type": 1,
         "exploited_cves": 1, "mitre_techniques": 1}))


# RF-M7. Detalle de un incidente con dispositivos, CVE y malware (aggregation)
def get_incident_detail(incident_id):
    pipeline = [
        {"$match": {"incident_id": incident_id}},
        {"$lookup": {"from": "devices", "localField": "affected_devices",
                     "foreignField": "mac_address", "as": "devices"}},
        {"$lookup": {"from": "vulnerabilities", "localField": "related_cves",
                     "foreignField": "cve_id", "as": "vulnerabilities"}},
        {"$lookup": {"from": "malware", "localField": "related_malware",
                     "foreignField": "name", "as": "malware"}},
        {"$project": {
            "_id": 0, "incident_id": 1, "title": 1, "status": 1, "severity": 1,
            "detected_at": 1, "assigned_analyst": 1, "alert_ids": 1,
            "devices.mac_address": 1, "devices.hostname": 1,
            "devices.owner_username": 1, "devices.os": 1,
            "vulnerabilities.cve_id": 1, "vulnerabilities.cvss_score": 1,
            "malware.name": 1, "malware.family": 1}},
    ]
    result = list(_db().incidents.aggregate(pipeline))
    return result[0] if result else None


# RF-M8. Indicadores mensuales de incidentes (aggregation). Requiere MongoDB 5.0+ ($dateDiff)
def get_monthly_incident_stats(year, month):
    start = datetime(year, month, 1)
    end = datetime(year + 1, 1, 1) if month == 12 else datetime(year, month + 1, 1)
    pipeline = [
        {"$match": {"detected_at": {"$gte": start, "$lt": end}}},
        {"$group": {
            "_id": {"severity": "$severity", "status": "$status"},
            "total": {"$sum": 1},
            "avg_resolution_hours": {"$avg": {
                "$cond": [{"$ifNull": ["$closed_at", False]},
                          {"$dateDiff": {"startDate": "$detected_at",
                                         "endDate": "$closed_at", "unit": "hour"}},
                          None]}}}},
        {"$sort": {"_id.severity": 1, "total": -1}},
        {"$project": {"_id": 0, "severity": "$_id.severity", "status": "$_id.status",
                      "total": 1, "avg_resolution_hours": 1}},
    ]
    return list(_db().incidents.aggregate(pipeline))