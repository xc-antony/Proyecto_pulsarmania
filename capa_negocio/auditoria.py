"""Auditoría: historial de cambios (usuario, acción, fecha y hora)."""
import configuracion as cfg
from capa_datos import repositorio as repo
from .reglas import ErrorNegocio


def registrar(usuario, accion, entidad, detalle):
    if accion not in cfg.ACCIONES:
        raise ErrorNegocio(f"Acción de auditoría desconocida: {accion}")
    repo.registrar_auditoria(str(usuario)[:cfg.LONG_USUARIO], accion, entidad, str(detalle)[:200])


def listar(accion=None, limite=cfg.FILAS_AUDITORIA_PANTALLA):
    if accion is not None and accion not in cfg.ACCIONES:
        raise ErrorNegocio(f"Acción de auditoría desconocida: {accion}")
    return repo.listar_auditoria(accion, limite)
