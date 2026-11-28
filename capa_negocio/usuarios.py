"""Autenticación y gestión de usuarios (roles: administrador / encargado)."""
import hashlib
import hmac
import os

import configuracion as cfg
from capa_datos import base_datos as bd
from capa_datos import repositorio as repo
from . import auditoria
from .reglas import ErrorNegocio, exigir_texto

ITERACIONES = 120_000


def hash_clave(clave):
    """PBKDF2-SHA256 con sal aleatoria: dos usuarios con la misma clave tienen hashes distintos."""
    sal = os.urandom(16)
    h = hashlib.pbkdf2_hmac("sha256", clave.encode("utf-8"), sal, ITERACIONES)
    return f"pbkdf2${sal.hex()}${h.hex()}"


def _es_legado(almacenado):
    return not almacenado.startswith("pbkdf2$")


def verificar_clave(clave, almacenado):
    if _es_legado(almacenado):    # formato del prototipo: SHA-256 simple sin sal
        return hmac.compare_digest(hashlib.sha256(clave.encode("utf-8")).hexdigest(), almacenado)
    try:
        _, sal, h = almacenado.split("$")
        calc = hashlib.pbkdf2_hmac("sha256", clave.encode("utf-8"), bytes.fromhex(sal), ITERACIONES)
    except ValueError:
        return False
    return hmac.compare_digest(calc.hex(), h)


def hay_usuarios():
    return repo.contar_usuarios() > 0


def es_admin(usuario):
    u = repo.obtener_usuario(usuario) if isinstance(usuario, str) else None
    return bool(u and u["rol"] == "administrador")


def exigir_admin(usuario):
    if not es_admin(usuario):
        raise ErrorNegocio("Esta acción solo la puede realizar un administrador")


def validar_clave(clave):
    if not isinstance(clave, str) or clave.strip() == "" or any(ord(c) < 32 or ord(c) == 127 for c in clave):
        raise ErrorNegocio("La contraseña no puede estar vacía ni tener caracteres de control")
    if not (cfg.CLAVE_MIN <= len(clave) <= cfg.CLAVE_MAX):
        raise ErrorNegocio(f"La contraseña debe tener entre {cfg.CLAVE_MIN} y {cfg.CLAVE_MAX} caracteres")


def crear_usuario(nombre, clave, rol, actor=None):
    """El primer usuario del sistema es siempre administrador; los demás los crea un administrador."""
    nombre = exigir_texto(nombre, "Usuario", cfg.LONG_USUARIO).lower()
    validar_clave(clave)
    if not hay_usuarios():
        rol, actor = "administrador", nombre
    else:
        exigir_admin(actor)
        if rol not in cfg.ROLES:
            raise ErrorNegocio("Rol no válido")
    if repo.obtener_usuario(nombre):
        raise ErrorNegocio("Ese usuario ya existe")
    try:
        repo.insertar_usuario(nombre, hash_clave(clave), rol,
                              aud=(actor, "Insertar", "usuarios", f"Usuario '{nombre}' con rol {rol}"))
    except bd.ErrorIntegridad:
        raise ErrorNegocio("Ese usuario ya existe")
    return rol


def iniciar_sesion(nombre, clave):
    """Devuelve (usuario, rol) o None. Registra en la auditoría los inicios exitosos y fallidos."""
    nombre = str(nombre).strip().lower()[:cfg.LONG_USUARIO]
    u = repo.obtener_usuario(nombre)
    if u and isinstance(clave, str) and verificar_clave(clave, u["clave_hash"]):
        if _es_legado(u["clave_hash"]):          # actualiza el hash antiguo al formato seguro
            repo.actualizar_hash(u["nombre"], hash_clave(clave))
        auditoria.registrar(u["nombre"], "Sesión", "usuarios", "Inicio de sesión")
        return u["nombre"], u["rol"]
    auditoria.registrar(nombre or "?", "Sesión", "usuarios", "Intento de inicio de sesión fallido")
    return None


def cerrar_sesion(usuario):
    auditoria.registrar(usuario, "Sesión", "usuarios", "Cierre de sesión")


def listar():
    return repo.listar_usuarios()


def eliminar_usuario(nombre, actor):
    exigir_admin(actor)
    nombre = exigir_texto(nombre, "Usuario", cfg.LONG_USUARIO).lower()
    u = repo.obtener_usuario(nombre)
    if not u:
        raise ErrorNegocio("El usuario no existe")
    if nombre == actor:
        raise ErrorNegocio("No puede eliminar su propio usuario")
    if u["rol"] == "administrador" and repo.contar_administradores() <= 1:
        raise ErrorNegocio("No se puede eliminar al único administrador")
    repo.eliminar_usuario(nombre, aud=(actor, "Eliminar", "usuarios", f"Usuario '{nombre}' ({u['rol']})"))
