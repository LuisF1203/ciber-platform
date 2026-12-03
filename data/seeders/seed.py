"""Carga los datos en las bases de datos.
Uso: python seed.py            (todos)
     python seed.py cassandra  (solo Cassandra)
     python seed.py mongo      (solo MongoDB)
     python seed.py dgraph     (solo Dgraph)"""
import sys

import cassandra_seeder
import dgraph_seeder
import mongo_seeder

SEEDERS = {
    "cassandra": cassandra_seeder.seed,
    "mongo": mongo_seeder.seed_mongo,
    "dgraph": dgraph_seeder.seed,
}


def main():
    # sys.argv[0] es el nombre del script, los demás son los argumentos
    if len(sys.argv) > 1:
        elegidos = sys.argv[1:]
    else:
        elegidos = list(SEEDERS)

    for nombre in elegidos:
        if nombre not in SEEDERS:
            print(f"Seeder desconocido: {nombre}. Opciones: {', '.join(SEEDERS)}")
            sys.exit(1)
        SEEDERS[nombre]()


if __name__ == "__main__":
    main()
