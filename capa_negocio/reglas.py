"""Reglas de negocio reutilizables: validación de datos con límites y errores propios.
La lógica de negocio valida SIEMPRE, aunque la interfaz ya haya validado (defensa en profundidad)."""
import math
import re

import configuracion as cfg

_PATRON_CODIGO = re.compile(r"^[A-Z0-9][A-Z0-9\-_.]*$")
_PATRON_NUMERO = re.compile(r"^[0-9]+([.,][0-9]+)?$")


class ErrorNegocio(Exception):
    """Una regla de negocio no se cumple. El mensaje se puede mostrar tal cual al usuario."""


class StockInsuficiente(ErrorNegocio):
    def __init__(self, disponible):
        super().__init__(f"Stock insuficiente (disponible: {disponible:g})")
        self.disponible = disponible


def hay_caracteres_prohibidos(texto):
    """'|' separa campos en TXT; los caracteres de control rompen archivos y pantallas."""
    return "|" in texto or any(ord(c) < 32 or ord(c) == 127 for c in texto)


def exigir_texto(valor, campo, max_largo=cfg.LONG_TEXTO):
    if not isinstance(valor, str) or valor.strip() == "":
        raise ErrorNegocio(f"{campo}: no puede estar vacío")
    valor = valor.strip()
    if hay_caracteres_prohibidos(valor):
        raise ErrorNegocio(f"{campo}: no se permite el carácter '|' ni caracteres de control")
    if len(valor) > max_largo:
        raise ErrorNegocio(f"{campo}: máximo {max_largo} caracteres (ingresó {len(valor)})")
    return valor


def exigir_codigo(valor):
    if not isinstance(valor, str) or valor.strip() == "":
        raise ErrorNegocio("Código: no puede estar vacío")
    valor = valor.strip().upper()
    if len(valor) > cfg.LONG_CODIGO:
        raise ErrorNegocio(f"Código: máximo {cfg.LONG_CODIGO} caracteres")
    if not _PATRON_CODIGO.match(valor):
        raise ErrorNegocio("Código no válido (use letras, números, '-', '_' o '.', sin espacios)")
    if valor in cfg.PALABRAS_RESERVADAS:
        raise ErrorNegocio(f"'{valor}' es una palabra reservada del sistema")
    return valor


def _a_numero(valor, campo):
    """Convierte a float rechazando bool, inf, nan, notación científica y dígitos no ASCII."""
    if isinstance(valor, bool):
        raise ErrorNegocio(f"{campo}: número no válido")
    if isinstance(valor, str):
        if not _PATRON_NUMERO.match(valor.strip()) or len(valor.strip()) > 15:
            raise ErrorNegocio(f"{campo}: número no válido")
        valor = valor.strip().replace(",", ".")
    try:
        n = float(valor)
    except (TypeError, ValueError, OverflowError):
        raise ErrorNegocio(f"{campo}: número no válido")
    if not math.isfinite(n):
        raise ErrorNegocio(f"{campo}: número no válido")
    return n


def exigir_precio(valor, campo="Precio"):
    n = round(_a_numero(valor, campo), 2)
    if n <= 0 or n > cfg.PRECIO_MAXIMO:
        raise ErrorNegocio(f"{campo}: debe estar entre 0.01 y {cfg.PRECIO_MAXIMO:,.2f} soles")
    return n


def exigir_cantidad(valor, unidad, campo="Cantidad", permitir_cero=False):
    """Litros admiten 2 decimales; unidad/par/juego solo enteros. Siempre con tope."""
    n = _a_numero(valor, campo)
    if unidad != "litro":
        if n != int(n):
            raise ErrorNegocio(f"{campo}: debe ser un número entero para productos por {unidad}")
        n = float(int(n))
    n = round(n, 2)
    if n < 0 or (n == 0 and not permitir_cero):
        raise ErrorNegocio(f"{campo}: tiene que ser mayor que 0")
    if n > cfg.CANTIDAD_MAXIMA:
        raise ErrorNegocio(f"{campo}: el máximo permitido es {cfg.CANTIDAD_MAXIMA}")
    return n


def exigir_entero(valor, campo, minimo, maximo):
    n = _a_numero(valor, campo)
    if n != int(n) or not (minimo <= n <= maximo):
        raise ErrorNegocio(f"{campo}: debe ser un entero entre {minimo} y {maximo}")
    return int(n)


def exigir_porcentaje(valor):
    n = _a_numero(valor, "Descuento")
    if not (0 <= n <= cfg.DESCUENTO_MAXIMO):
        raise ErrorNegocio(f"El descuento máximo autorizado es {cfg.DESCUENTO_MAXIMO}%")
    return n


def es_telefono_valido(tel):
    """Teléfono peruano: 9 dígitos ASCII que empiezan con 9."""
    return isinstance(tel, str) and len(tel) == 9 and tel.isascii() and tel.isdigit() and tel[0] == "9"


def es_correo_valido(correo):
    if not isinstance(correo, str):
        return False
    partes = correo.split("@")
    return (len(correo) <= 80 and len(partes) == 2 and partes[0] != "" and "." in partes[1]
            and not partes[1].startswith(".") and not partes[1].endswith(".")
            and " " not in correo and not hay_caracteres_prohibidos(correo))
