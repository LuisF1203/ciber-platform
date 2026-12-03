"""Punto de entrada principal del servidor backend.

Ejecutar desde la raíz del proyecto:
    python -m server.app
"""
from wsgiref.simple_server import make_server

import falcon

from server.db.mongo_db import init_mongo
from server.db.services.mongo_service import resources as mongo_resources

# Cuando estén listos los demás servicios, se registran igual:
# from server.db.services.cassandra_service import resources as cassandra_resources
# from server.db.services.dgraph_service import resources as dgraph_resources

PORT = 8001


def create_app():
    app = falcon.App()
    mongo_resources.add_routes(app)
    # cassandra_resources.add_routes(app)
    # dgraph_resources.add_routes(app)
    return app


app = create_app()

if __name__ == "__main__":
    init_mongo()  # crea colecciones, validadores e índices si no existen
    print(f"Servidor en http://localhost:{PORT}")
    make_server("0.0.0.0", PORT, app).serve_forever()