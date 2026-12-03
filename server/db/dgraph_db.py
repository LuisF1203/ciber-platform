"""Conexión a Dgraph.
El esquema está en data/schema/dgraph_schema.dql y lo aplica el seeder."""
import json
import os

import pydgraph

# 9080 es el puerto gRPC, que es el que usa pydgraph (8080 es HTTP).
DGRAPH_HOST = os.getenv("DGRAPH_HOST", "localhost")
DGRAPH_PORT = int(os.getenv("DGRAPH_PORT", "9080"))

# la conexión se crea una sola vez y se reutiliza (igual que en cassandra_db.py)
_stub = None
_client = None


def get_client():
    global _stub, _client

    if _client is None:
        _stub = pydgraph.DgraphClientStub(f"{DGRAPH_HOST}:{DGRAPH_PORT}")
        client = pydgraph.DgraphClient(_stub)
        # Crear el stub NO se conecta todavía; check_version sí habla con Dgraph.
        # Si Dgraph está apagado truena aquí (y app.py lo regresa como error 500).
        try:
            client.check_version()
        except Exception:
            _stub.close()
            _stub = None
            raise
        _client = client

    return _client


def close():
    global _stub, _client

    if _stub is not None:
        _stub.close()

    _stub = None
    _client = None


def ejecutar_consulta(query, variables=None):
    """Ejecuta una consulta DQL de solo lectura y regresa el resultado como diccionario.

    Las variables se escriben $nombre en el DQL y se pasan como diccionario
    con valores de texto, ej. {"$mac": "AA:BB:CC:00:11:22"}.
    Así no pegamos texto del usuario directo en la consulta.
    """
    txn = get_client().txn(read_only=True)
    try:
        respuesta = txn.query(query, variables=variables)
        return json.loads(respuesta.json)
    finally:
        txn.discard()


def version():
    """Versión de Dgraph (la usa el endpoint de health)."""
    return get_client().check_version()
