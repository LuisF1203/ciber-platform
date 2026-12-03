"""Consultas DQL de Dgraph (RF-D1 a RF-D8).

Todas reciben los valores del usuario como VARIABLES ($mac, $db...) y no pegados
en el texto de la consulta. pydgraph pide que los valores vayan como texto.
"""
from db.dgraph_db import ejecutar_consulta

# aristas que forman la cadena del movimiento lateral
ARISTAS_MOVIMIENTO = ["connects_to", "links_to", "hosts"]


def armar_filtro(condiciones):
    """
    Filtros opcionales: ["eq(department, $departamento)", ...] -> "@filter(... AND ...)".
    Si no hay condiciones regresa "" (sin filtro).
    Las condiciones siempre usan variables ($...), nunca el texto del usuario.
    """
    if not condiciones:
        return ""
    return "@filter(" + " AND ".join(condiciones) + ")"


# ---------------------------------------------------------------------------
# RF-D1: usuario y servidores directos de un dispositivo
# ---------------------------------------------------------------------------

def get_device_neighborhood(valor, campo="mac_address"):
    """
    Se puede entrar al grafo por MAC (campo="mac_address") o por IP
    (campo="ip_address"), porque a veces la alerta de Cassandra solo trae la IP.
    Los dos predicados tienen índice exact. El campo lo elige el código, nunca el usuario.

    Desde el dispositivo:
      - ~uses        -> camina al revés User --uses--> Device: quién lo usa
      - connects_to  -> sus servidores, con las facetas de la conexión
    Las facetas se renombran (port: port) para que salgan como campos normales
    y no como "connects_to|port".
    """
    query = """query rfd1($valor: string) {
        device(func: eq(CAMPO, $valor)) @filter(type(Device)) {
            hostname
            mac_address
            ip_address
            device_type
            os
            criticality
            users: ~uses {
                username
                full_name
                department
            }
            servers: connects_to @facets(port: port, protocol: protocol, last_seen: last_seen)
                                 (orderasc: hostname) {
                hostname
                ip_address
                role
                criticality
            }
        }
    }""".replace("CAMPO", campo)
    resultado = ejecutar_consulta(query, {"$valor": valor})
    if not resultado["device"]:
        return None
    return resultado["device"][0]


# ---------------------------------------------------------------------------
# RF-D2: servidores y bases de datos alcanzables en máximo N saltos
# ---------------------------------------------------------------------------

def get_device_reach(mac, saltos=3, incluir_grafo=False):
    """
    @recurse repite los mismos predicados en cada nivel:
      Device -connects_to-> Server -links_to-> Server -hosts-> Database
    depth cuenta niveles de NODOS, así que depth = saltos + 1 (el nodo inicial cuenta).
    loop: false evita dar vueltas en ciclos (srv-01 -> srv-09 -> ... -> srv-01).

    Dgraph regresa un árbol anidado; lo aplanamos en dos listas
    (servidores y bases de datos) con el número de saltos al que se encontró cada uno.
    """
    query = f"""query rfd2($mac: string) {{
        reach(func: eq(mac_address, $mac)) @filter(type(Device))
              @recurse(depth: {saltos + 1}, loop: false) {{
            uid
            dgraph.type
            hostname
            ip_address
            role
            criticality
            db_name
            engine
            data_classification
            connects_to
            links_to
            hosts
        }}
    }}"""
    resultado = ejecutar_consulta(query, {"$mac": mac})
    if not resultado["reach"]:
        return None

    # Recorremos el árbol y guardamos cada nodo con su MENOR número de saltos
    encontrados = {}   # uid -> nodo
    aristas = set()

    def recorrer(nodo, salto):
        if salto >= saltos:
            return
        for arista in ARISTAS_MOVIMIENTO:
            for hijo in nodo.get(arista, []):
                uid = hijo["uid"]
                if incluir_grafo:
                    aristas.add((nodo["uid"], uid, arista))
                if uid not in encontrados or salto + 1 < encontrados[uid]["hops"]:
                    datos = {}
                    for campo, valor in hijo.items():
                        if campo not in ARISTAS_MOVIMIENTO and campo != "uid":
                            datos[campo] = valor
                    datos["hops"] = salto + 1
                    encontrados[uid] = datos
                recorrer(hijo, salto + 1)

    origen = resultado["reach"][0]
    recorrer(origen, 0)

    servidores = []
    bases = []
    nodos = []
    if incluir_grafo:
        nodos.append({
            "id": origen["uid"], "type": "Device", "name": origen.get("hostname") or mac,
            "ip_address": origen.get("ip_address"), "mac_address": mac, "hops": 0,
        })
    for uid, nodo in encontrados.items():
        tipo = nodo.pop("dgraph.type")[0]
        if incluir_grafo:
            nodos.append({
                **nodo, "id": uid, "type": tipo, "name": nodo.get("hostname") or nodo.get("db_name"),
            })
        if tipo == "Server":
            servidores.append(nodo)
        elif tipo == "Database":
            bases.append(nodo)

    servidores.sort(key=lambda n: (n["hops"], n["hostname"]))
    bases.sort(key=lambda n: (n["hops"], n["db_name"]))
    alcance = {
        "device": {"hostname": origen.get("hostname"), "ip_address": origen.get("ip_address")},
        "servers": servidores,
        "databases": bases,
    }
    if incluir_grafo:
        alcance["graph"] = {
            "nodes": sorted(nodos, key=lambda nodo: (nodo["hops"], nodo["name"])),
            "edges": [
                {"source": origen_uid, "target": destino_uid, "type": predicado}
                for origen_uid, destino_uid, predicado in sorted(aristas)
            ],
        }
    return alcance


# ---------------------------------------------------------------------------
# RF-D3: ruta más corta de un dispositivo a una base de datos
# ---------------------------------------------------------------------------

def get_shortest_path(mac, db_name):
    """
    1. var: guardamos el UID del dispositivo (src) y de la BD (dst).
    2. shortest: Dgraph busca el camino con menos saltos usando solo
       las aristas que le decimos (connects_to, links_to, hosts).
    3. route: traemos los datos de los nodos de la ruta.

    Dgraph regresa el camino en "_path_" como un objeto anidado
    (uid -> arista -> uid -> arista ...). De ahí sacamos el ORDEN y la arista
    usada en cada paso; "route" solo lo usamos para los nombres.
    """
    query = """query rfd3($mac: string, $db: string) {
        src as var(func: eq(mac_address, $mac)) @filter(type(Device))
        dst as var(func: eq(db_name, $db)) @filter(type(Database))

        path as shortest(from: uid(src), to: uid(dst)) {
            connects_to
            links_to
            hosts
        }

        route(func: uid(path)) {
            uid
            dgraph.type
            hostname
            ip_address
            db_name
            data_classification
        }
    }"""
    resultado = ejecutar_consulta(query, {"$mac": mac, "$db": db_name})

    caminos = resultado.get("_path_", [])
    if not caminos:
        return {"found": False, "hops": None, "path": []}

    # uid -> datos del nodo
    datos_de = {}
    for nodo in resultado["route"]:
        datos_de[nodo["uid"]] = nodo

    # Recorremos el _path_ anidado: en cada nivel hay un uid y UNA arista al siguiente
    pasos = []
    actual = caminos[0]
    arista_usada = None
    while actual is not None:
        nodo = datos_de[actual["uid"]]
        paso = {
            "step": len(pasos),
            "via": arista_usada,                       # None en el primer nodo
            "type": nodo["dgraph.type"][0],
            "name": nodo.get("hostname") or nodo.get("db_name"),
        }
        if "ip_address" in nodo:
            paso["ip_address"] = nodo["ip_address"]
        if "data_classification" in nodo:
            paso["data_classification"] = nodo["data_classification"]
        pasos.append(paso)

        siguiente = None
        for arista in ARISTAS_MOVIMIENTO:
            if arista in actual:
                arista_usada = arista
                siguiente = actual[arista]
                break
        actual = siguiente

    return {"found": True, "hops": len(pasos) - 1, "path": pasos}


# ---------------------------------------------------------------------------
# RF-D4: dispositivos que comparten credencial con el dispositivo
# ---------------------------------------------------------------------------

def get_shared_credentials(mac):
    """
    Credential es un nodo: dos equipos "comparten" una credencial si los dos
    tienen stores_credential hacia el MISMO nodo.
      Device -stores_credential-> Credential -~stores_credential-> otros equipos
    El @filter quita al propio dispositivo de la lista.
    """
    query = """query rfd4($mac: string) {
        device(func: eq(mac_address, $mac)) @filter(type(Device)) {
            hostname
            ip_address
            credentials: stores_credential (orderasc: credential_id) {
                credential_id
                credential_type
                privilege
                compromised
                shared_with: ~stores_credential @filter(NOT eq(mac_address, $mac))
                                                (orderasc: hostname) {
                    type: dgraph.type
                    hostname
                    mac_address
                    ip_address
                }
            }
        }
    }"""
    resultado = ejecutar_consulta(query, {"$mac": mac})
    if not resultado["device"]:
        return None

    dispositivo = resultado["device"][0]
    equipos = set()
    for credencial in dispositivo.get("credentials", []):
        credencial.setdefault("shared_with", [])
        for otro in credencial["shared_with"]:
            otro["type"] = otro["type"][0]          # ["Device"] -> "Device"
            equipos.add(otro["hostname"])
    dispositivo["total_sharing"] = len(equipos)
    return dispositivo


# ---------------------------------------------------------------------------
# RF-D5: usuarios con acceso a un servidor y su nivel de acceso
# ---------------------------------------------------------------------------

def search_servers(patron):
    """
    Paso previo de RF-D5: buscar servidores por patrón de nombre.
    regexp necesita el índice TRIGRAM en hostname (sin él, Dgraph no deja usar regexp).
    Ej. patron "srv-0" -> /srv-0/i -> srv-01 ... srv-09.
    """
    query = """query buscar($re: string) {
        servers(func: regexp(hostname, $re), orderasc: hostname) @filter(type(Server)) {
            hostname
            ip_address
            role
            criticality
            total_users: count(~has_access)
        }
    }"""
    resultado = ejecutar_consulta(query, {"$re": "/" + patron + "/i"})
    return resultado["servers"]


def get_server_users(hostname, departamento=None, nivel=None):
    """
    La arista es User --has_access{access_level}--> Server.
    Desde el servidor caminamos al revés (~has_access) y pedimos la faceta
    access_level, que vive en la arista (el mismo usuario puede tener
    distinto nivel en distintos servidores).
    """
    query = """query rfd5($hostname: string, $departamento: string, $nivel: string) {
        server(func: eq(hostname, $hostname)) @filter(type(Server)) {
            hostname
            ip_address
            role
            criticality
            users: ~has_access @facets(access_level: access_level) FILTRO (orderasc: username) {
                username
                full_name
                department
                privilege_level
            }
        }
    }"""
    # Filtros opcionales por departamento y nivel de privilegio
    # (eq dentro de @filter también necesita índice: department y privilege_level son exact)
    condiciones = []
    if departamento:
        condiciones.append("eq(department, $departamento)")
    if nivel:
        condiciones.append("eq(privilege_level, $nivel)")
    query = query.replace("FILTRO", armar_filtro(condiciones))

    variables = {"$hostname": hostname,
                 "$departamento": departamento or "",
                 "$nivel": nivel or ""}
    resultado = ejecutar_consulta(query, variables)
    if not resultado["server"]:
        return None
    servidor = resultado["server"][0]
    servidor.setdefault("users", [])
    return servidor


# ---------------------------------------------------------------------------
# RF-D6: exposición de las bases de datos de una clasificación
# ---------------------------------------------------------------------------

def get_database_exposure(clasificacion, criticidad=None, tipo_equipo=None):
    """
    Cuatro aristas recorridas AL REVÉS, desde la base de datos hacia afuera:
      Database <-hosts- Server <-connects_to- Device <-uses- User
                        Server <-has_access- User
    Así vemos quién puede llegar a los datos sensibles: por red (equipos que se
    conectan al servidor) y por permisos (usuarios con acceso al servidor).
    """
    query = """query rfd6($clasificacion: string, $criticidad: string, $tipo: string) {
        databases(func: eq(data_classification, $clasificacion), orderasc: db_name)
                  @filter(type(Database)) {
            db_name
            engine
            data_classification
            servers: ~hosts FILTRO_SERVIDOR {
                hostname
                ip_address
                role
                devices: ~connects_to FILTRO_EQUIPO (orderasc: hostname) {
                    hostname
                    mac_address
                    users: ~uses { username }
                }
                users_with_access: ~has_access @facets(access_level: access_level)
                                               (orderasc: username) {
                    username
                    privilege_level
                }
            }
        }
    }"""
    # Filtros opcionales: criticidad del servidor y tipo de equipo (índices exact)
    filtro_servidor = ""
    if criticidad:
        filtro_servidor = armar_filtro(["eq(criticality, $criticidad)"])
    filtro_equipo = ""
    if tipo_equipo:
        filtro_equipo = armar_filtro(["eq(device_type, $tipo)"])
    query = query.replace("FILTRO_SERVIDOR", filtro_servidor).replace("FILTRO_EQUIPO", filtro_equipo)

    variables = {"$clasificacion": clasificacion,
                 "$criticidad": criticidad or "",
                 "$tipo": tipo_equipo or ""}
    resultado = ejecutar_consulta(query, variables)

    # Agregamos conteos para que el resumen se lea rápido
    for base in resultado["databases"]:
        base.setdefault("servers", [])      # con filtro de criticidad puede quedar vacío
        for servidor in base["servers"]:
            servidor.setdefault("devices", [])
            servidor.setdefault("users_with_access", [])
            servidor["total_devices"] = len(servidor["devices"])
            servidor["total_users_with_access"] = len(servidor["users_with_access"])
    return resultado["databases"]


# ---------------------------------------------------------------------------
# RF-D7: dispositivos de una subred ordenados por número de servidores
# ---------------------------------------------------------------------------

def get_subnet_devices(cidr, limite=10):
    """
    1. Bloque var: entramos a la subred (índice exact en cidr), bajamos a sus
       equipos con ~in_subnet y guardamos en n cuántos servidores tiene cada uno.
       count(connects_to) es rápido porque el predicado tiene @count.
    2. Bloque devices: tomamos esos equipos (uid(n)), los ordenamos por val(n)
       de mayor a menor y nos quedamos con los primeros.
    Nota: Dgraph no deja combinar val() con un segundo criterio de orden,
    así que los empates salen en el orden interno de Dgraph.
    """
    query = """query rfd7($cidr: string, $limite: int) {
        subnet(func: eq(cidr, $cidr)) @filter(type(Subnet)) {
            cidr
            name
            zone
            total_devices: count(~in_subnet @filter(type(Device)))
        }
        var(func: eq(cidr, $cidr)) @filter(type(Subnet)) {
            ~in_subnet @filter(type(Device)) {
                n as count(connects_to)
            }
        }
        devices(func: uid(n), orderdesc: val(n), first: $limite) {
            hostname
            mac_address
            ip_address
            criticality
            users: ~uses { username }
            servers: val(n)
        }
    }"""
    resultado = ejecutar_consulta(query, {"$cidr": cidr, "$limite": str(limite)})
    if not resultado["subnet"]:
        return None
    return {"subnet": resultado["subnet"][0], "devices": resultado["devices"]}


# ---------------------------------------------------------------------------
# RF-D8: credenciales comprometidas y su alcance
# ---------------------------------------------------------------------------

def get_compromised_credentials(privilegio=None):
    """
    Entramos por compromised = true (índice bool) y desde cada credencial vemos:
      - owner        <-owns_credential- User      (de quién es)
      - stored_on    <-stores_credential- Device/Server  (dónde está guardada)
      - authenticates_to -> Server                (a qué servidores da acceso)
    """
    query = """query rfd8($privilegio: string) {
        credentials(func: eq(compromised, true), orderasc: credential_id)
                    @filter(type(Credential) FILTRO) {
            credential_id
            credential_type
            privilege
            last_rotated
            owner: ~owns_credential { username full_name department }
            stored_on: ~stores_credential (orderasc: hostname) {
                type: dgraph.type
                hostname
                mac_address
            }
            authenticates_to (orderasc: hostname) {
                hostname
                ip_address
                criticality
            }
        }
    }"""
    # Filtro opcional por privilegio de la credencial (índice exact en privilege)
    if privilegio:
        query = query.replace("FILTRO", "AND eq(privilege, $privilegio)")
    else:
        query = query.replace("FILTRO", "")
    resultado = ejecutar_consulta(query, {"$privilegio": privilegio or ""})

    for credencial in resultado["credentials"]:
        credencial.setdefault("stored_on", [])
        credencial.setdefault("authenticates_to", [])
        for nodo in credencial["stored_on"]:
            nodo["type"] = nodo["type"][0]           # ["Device"] -> "Device"
        # el dueño es uno solo, pero ~owns_credential siempre regresa lista
        dueno = credencial.pop("owner", [])
        credencial["owner"] = dueno[0] if dueno else None
        credencial["total_servers"] = len(credencial["authenticates_to"])
    return resultado["credentials"]
