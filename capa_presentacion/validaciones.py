"""Capa de presentación: lectura de datos del teclado con validación y reintento.
Nunca acepta vacíos y siempre aplica topes. Las reglas finales las vuelve a validar la capa de negocio."""
import getpass
import math
import re

import configuracion as cfg
from capa_negocio import reglas

# Solo dígitos ASCII, con punto o coma decimal opcional (rechaza inf, nan, 1e999, 1_000, etc.)
_PATRON_DECIMAL = re.compile(r"^[0-9]+([.,][0-9]+)?$")
_PATRON_ENTERO = re.compile(r"^[0-9]+$")
_PATRON_NEGATIVO = re.compile(r"^-[0-9]+([.,][0-9]+)?$")

_pedir_secreto = getpass.getpass     # las pruebas lo reemplazan para simular el teclado


def leer_texto(mensaje, max_largo=cfg.LONG_TEXTO):
    """Pide un texto no vacío, sin '|' ni caracteres de control, con largo limitado."""
    while True:
        valor = input(mensaje).strip()
        if valor == "":
            print("Error: El campo no puede estar vacío")
        elif reglas.hay_caracteres_prohibidos(valor):
            print("Error: No se permite el carácter '|' ni caracteres de control")
        elif len(valor) > max_largo:
            print(f"Error: Máximo {max_largo} caracteres (ingresó {len(valor)})")
        else:
            return valor


def leer_clave(mensaje, confirmar=False):
    """Contraseña oculta (no se muestra al escribir). Si confirmar=True debe repetirse igual."""
    while True:
        clave = _pedir_secreto(mensaje)
        if clave.strip() == "":
            print("Error: La contraseña no puede estar vacía")
        elif len(clave) > cfg.CLAVE_MAX:
            print(f"Error: Máximo {cfg.CLAVE_MAX} caracteres")
        elif confirmar and len(clave) < cfg.CLAVE_MIN:
            print(f"Error: La contraseña debe tener al menos {cfg.CLAVE_MIN} caracteres")
        elif any(ord(c) < 32 or ord(c) == 127 for c in clave):
            print("Error: No se permiten caracteres de control")
        elif confirmar and _pedir_secreto("Repita la contraseña: ") != clave:
            print("Error: Las contraseñas no coinciden")
        else:
            return clave


def leer_codigo(mensaje):
    """Código de producto: letras, números, guion, punto o guion bajo (se guarda en mayúsculas)."""
    while True:
        valor = input(mensaje).strip().upper()
        try:
            return reglas.exigir_codigo(valor)
        except reglas.ErrorNegocio as e:
            print(f"Error: {e}")


def leer_entero_positivo(mensaje, maximo=cfg.CANTIDAD_MAXIMA, minimo=1):
    """Pide un entero entre minimo y maximo. Solo acepta dígitos."""
    while True:
        texto = input(mensaje).strip()
        if _PATRON_NEGATIVO.match(texto):
            print("Error: El valor tiene que ser mayor que 0")
            continue
        if not _PATRON_ENTERO.match(texto):
            print("Error: Ingrese un número entero válido")
            continue
        if len(texto) > 12:                      # evita números gigantes antes de convertir
            print(f"Error: El valor máximo permitido es {maximo:g}")
            continue
        valor = int(texto)
        if valor < minimo:
            print("Error: El valor tiene que ser mayor que 0" if minimo >= 1
                  else f"Error: El valor mínimo es {minimo}")
        elif valor > maximo:
            print(f"Error: El valor máximo permitido es {maximo:g}")
        else:
            return valor


def leer_decimal_positivo(mensaje, maximo=cfg.CANTIDAD_MAXIMA, minimo_exclusivo=True, decimales=2):
    """Pide un decimal finito entre 0 (excluido por defecto) y maximo.
    Rechaza inf, nan y notación científica. Redondea a 'decimales'."""
    while True:
        texto = input(mensaje).strip()
        if _PATRON_NEGATIVO.match(texto):
            print("Error: El valor tiene que ser mayor que 0" if minimo_exclusivo
                  else "Error: El valor no puede ser negativo")
            continue
        if not _PATRON_DECIMAL.match(texto):
            print("Error: Ingrese un número válido (ejemplo: 25.50)")
            continue
        if len(texto) > 15:
            print(f"Error: El valor máximo permitido es {maximo:g}")
            continue
        valor = round(float(texto.replace(",", ".")), decimales)
        if not math.isfinite(valor):             # defensa extra
            print("Error: Ingrese un número válido (ejemplo: 25.50)")
        elif (valor <= 0) if minimo_exclusivo else (valor < 0):
            print("Error: El valor tiene que ser mayor que 0" if minimo_exclusivo
                  else "Error: El valor no puede ser negativo")
        elif valor > maximo:
            print(f"Error: El valor máximo permitido es {maximo:g}")
        else:
            return valor


def leer_precio(mensaje):
    """Precio en soles: mayor que 0 y hasta PRECIO_MAXIMO, con 2 decimales."""
    return leer_decimal_positivo(mensaje, maximo=cfg.PRECIO_MAXIMO, decimales=2)


def leer_cantidad(mensaje, unidad, minimo_cero=False):
    """Litros admiten 2 decimales; unidad/par/juego solo enteros. Siempre con tope."""
    if unidad == "litro":
        return leer_decimal_positivo(mensaje, maximo=cfg.CANTIDAD_MAXIMA, minimo_exclusivo=not minimo_cero)
    return float(leer_entero_positivo(mensaje, maximo=cfg.CANTIDAD_MAXIMA, minimo=0 if minimo_cero else 1))


def leer_opcion(mensaje, minimo, maximo):
    """Pide una opción de menú dentro de un rango."""
    while True:
        texto = input(mensaje).strip()
        if not _PATRON_ENTERO.match(texto) or len(texto) > 6:
            print("Error: Ingrese un número entero válido")
            continue
        valor = int(texto)
        if minimo <= valor <= maximo:
            return valor
        print(f"Error: Opción fuera de rango ({minimo}-{maximo})")


def leer_descuento():
    """Pide un descuento en % entre 0 y DESCUENTO_MAXIMO."""
    while True:
        texto = input(f"Descuento % (0-{cfg.DESCUENTO_MAXIMO}): ").strip()
        if not _PATRON_DECIMAL.match(texto) or len(texto) > 8:
            print("Error: Ingrese un número válido")
            continue
        pct = float(texto.replace(",", "."))
        if 0 <= pct <= cfg.DESCUENTO_MAXIMO:
            return pct
        print(f"Error: El descuento máximo autorizado es {cfg.DESCUENTO_MAXIMO}%")


def leer_telefono(mensaje):
    """Teléfono peruano: 9 dígitos ASCII que empiezan con 9."""
    while True:
        tel = input(mensaje).strip()
        if reglas.es_telefono_valido(tel):
            return tel
        print("Error: El teléfono debe tener 9 dígitos y empezar con 9")


def leer_correo(mensaje):
    """Correo opcional: Enter lo deja como '-'."""
    while True:
        correo = input(mensaje).strip()
        if correo == "":
            return "-"
        if reglas.es_correo_valido(correo):
            return correo
        print("Error: Correo no válido (ejemplo: nombre@gmail.com)")


def confirmar(mensaje):
    """Pregunta s/n; cualquier otra respuesta cuenta como 'no'."""
    return input(mensaje + " (s/n): ").strip().lower() == "s"
