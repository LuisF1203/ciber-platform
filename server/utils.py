"""Funciones para leer y validar los parámetros de la URL.
Si algo viene mal se lanza HTTPBadRequest (error 400)."""
import ipaddress
from datetime import date, datetime, time, timedelta

import falcon

SEVERIDADES = ["LOW", "MEDIUM", "HIGH", "CRITICAL"]


def parametro(req, nombre, obligatorio=False):
    valor = req.get_param(nombre)
    if obligatorio and not valor:
        raise falcon.HTTPBadRequest(description=f"Falta el parámetro '{nombre}'.")
    return valor


def validar_mac(valor):
    # formato AA:BB:CC:00:11:22
    error = falcon.HTTPBadRequest(description=f"MAC inválida: '{valor}'. Formato esperado: AA:BB:CC:00:11:22")

    partes = valor.split(":")
    if len(partes) != 6:
        raise error
    for parte in partes:
        if len(parte) != 2:
            raise error
        try:
            int(parte, 16)   # revisa que sea hexadecimal
        except ValueError:
            raise error

    return valor.upper()


def validar_ip(valor):
    try:
        return str(ipaddress.ip_address(valor))
    except ValueError:
        raise falcon.HTTPBadRequest(description=f"IP inválida: '{valor}'.")


def validar_fecha(valor):
    try:
        return date.fromisoformat(valor)
    except (TypeError, ValueError):
        raise falcon.HTTPBadRequest(description=f"Fecha inválida: '{valor}'. Formato esperado: YYYY-MM-DD")


def validar_mes(valor):
    # formato YYYY-MM
    error = falcon.HTTPBadRequest(description=f"Mes inválido: '{valor}'. Formato esperado: YYYY-MM")

    partes = valor.split("-")
    if len(partes) != 2 or len(partes[0]) != 4 or len(partes[1]) != 2:
        raise error
    try:
        mes = int(partes[1])
        int(partes[0])
    except ValueError:
        raise error
    if mes < 1 or mes > 12:
        raise error

    return valor


def validar_fecha_hora(valor):
    try:
        return datetime.fromisoformat(valor)
    except (TypeError, ValueError):
        raise falcon.HTTPBadRequest(description=f"Fecha y hora inválida: '{valor}'. Formato esperado: YYYY-MM-DDTHH:MM")


def validar_entero(valor, nombre, minimo=None):
    try:
        numero = int(valor)
    except (TypeError, ValueError):
        raise falcon.HTTPBadRequest(description=f"'{nombre}' debe ser un número entero.")
    if minimo is not None and numero < minimo:
        raise falcon.HTTPBadRequest(description=f"'{nombre}' debe ser mayor o igual a {minimo}.")
    return numero


def validar_severidad(valor):
    valor = valor.upper()
    if valor not in SEVERIDADES:
        raise falcon.HTTPBadRequest(description=f"Severidad inválida: '{valor}'. Opciones: LOW, MEDIUM, HIGH, CRITICAL")
    return valor


def rango_de_horas(dia, inicio=None, fin=None):
    # si no hay inicio o fin se toma el día completo
    try:
        if inicio:
            dt_inicio = datetime.combine(dia, time.fromisoformat(inicio))
        else:
            dt_inicio = datetime.combine(dia, time.min)

        if fin:
            dt_fin = datetime.combine(dia, time.fromisoformat(fin))
        else:
            dt_fin = datetime.combine(dia + timedelta(days=1), time.min)
    except ValueError:
        raise falcon.HTTPBadRequest(description="Las horas 'start' y 'end' deben tener formato HH:MM.")

    if dt_inicio >= dt_fin:
        raise falcon.HTTPBadRequest(description="'start' debe ser menor que 'end'.")
    return dt_inicio, dt_fin
