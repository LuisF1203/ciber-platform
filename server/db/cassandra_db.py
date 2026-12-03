"""Conexión a Cassandra."""
import os

from cassandra.cluster import Cluster
from cassandra.query import dict_factory

CASSANDRA_HOSTS = os.getenv("CASSANDRA_HOSTS", "127.0.0.1").split(",")
CASSANDRA_PORT = int(os.getenv("CASSANDRA_PORT", "9042"))
CASSANDRA_KEYSPACE = os.getenv("CASSANDRA_KEYSPACE", "ciber_platform")

# la conexión se crea una sola vez y se reutiliza
_cluster = None
_session = None


def get_session():
    global _cluster, _session

    if _session is None:
        _cluster = Cluster(CASSANDRA_HOSTS, port=CASSANDRA_PORT)
        _session = _cluster.connect(CASSANDRA_KEYSPACE)
        _session.row_factory = dict_factory   # cada fila como diccionario

    return _session


def close():
    global _cluster, _session

    if _cluster is not None:
        _cluster.shutdown()

    _cluster = None
    _session = None
