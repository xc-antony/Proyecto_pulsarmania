"""Capa de datos: conexión a SQLite, esquema y manejo de errores de base de datos.

SQLite viene incluido con Python (sin instalar nada). Si el negocio crece, solo esta capa
(base_datos.py y repositorio.py) debe cambiar para usar MySQL, PostgreSQL o SQL Server."""
import os
import sqlite3
from contextlib import contextmanager

import configuracion as cfg

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(RAIZ, "datos")
NOMBRE_DB = "pulsarmania.db"


class ErrorBD(Exception):
    """Fallo de la base de datos o del disco (lleno, bloqueado, sin permisos...)."""


class ErrorIntegridad(Exception):
    """Se violó una restricción: clave repetida, CHECK de límites o clave foránea."""


def ruta_db():
    return os.path.join(DATA_DIR, NOMBRE_DB)


@contextmanager
def transaccion():
    """Abre una conexión; si todo sale bien confirma (commit), si no deshace (rollback)."""
    con = None
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        con = sqlite3.connect(ruta_db(), timeout=10)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys = ON")
        yield con
        con.commit()
    except sqlite3.IntegrityError as e:
        if con:
            con.rollback()
        raise ErrorIntegridad(str(e)) from e
    except (sqlite3.Error, OSError) as e:
        if con:
            con.rollback()
        raise ErrorBD(str(e)) from e
    except BaseException:
        if con:
            con.rollback()
        raise
    finally:
        if con:
            con.close()


def _esquema():
    acciones = ",".join(f"'{a}'" for a in cfg.ACCIONES)
    roles = ",".join(f"'{r}'" for r in cfg.ROLES)
    unidades = ",".join(f"'{u}'" for u in cfg.UNIDADES)
    T, P, C = cfg.LONG_TEXTO, cfg.PRECIO_MAXIMO, cfg.CANTIDAD_MAXIMA
    return f"""
CREATE TABLE IF NOT EXISTS usuarios (
    nombre      TEXT PRIMARY KEY CHECK (length(nombre) BETWEEN 1 AND {cfg.LONG_USUARIO}),
    clave_hash  TEXT NOT NULL CHECK (length(clave_hash) > 0),
    rol         TEXT NOT NULL CHECK (rol IN ({roles}))
);
CREATE TABLE IF NOT EXISTS productos (
    codigo     TEXT PRIMARY KEY CHECK (length(codigo) BETWEEN 1 AND {cfg.LONG_CODIGO}),
    nombre     TEXT NOT NULL CHECK (length(nombre)    BETWEEN 1 AND {T}),
    categoria  TEXT NOT NULL CHECK (length(categoria) BETWEEN 1 AND {T}),
    marca      TEXT NOT NULL CHECK (length(marca)     BETWEEN 1 AND {T}),
    moto       TEXT NOT NULL CHECK (length(moto)      BETWEEN 1 AND {T}),
    unidad     TEXT NOT NULL CHECK (unidad IN ({unidades})),
    p_compra   REAL NOT NULL CHECK (p_compra > 0 AND p_compra <= {P}),
    p_venta    REAL NOT NULL CHECK (p_venta  > 0 AND p_venta  <= {P}),
    p_mec      REAL NOT NULL CHECK (p_mec    > 0 AND p_mec    <= {P}),
    stock      REAL NOT NULL CHECK (stock >= 0 AND stock <= {C}),
    stock_min  INTEGER NOT NULL DEFAULT {cfg.STOCK_MINIMO_DEFECTO}
               CHECK (stock_min BETWEEN 0 AND {cfg.STOCK_MINIMO_MAXIMO}),
    ubicacion  TEXT NOT NULL CHECK (length(ubicacion) BETWEEN 1 AND {cfg.LONG_UBICACION}),
    proveedor  TEXT NOT NULL CHECK (length(proveedor) BETWEEN 1 AND {T})
);
CREATE TABLE IF NOT EXISTS ventas (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha          TEXT NOT NULL,
    cliente        TEXT NOT NULL CHECK (length(cliente) BETWEEN 1 AND {T}),
    telefono       TEXT NOT NULL,
    correo         TEXT NOT NULL,
    tipo           INTEGER NOT NULL CHECK (tipo IN (1, 2)),
    subtotal       REAL NOT NULL CHECK (subtotal >= 0 AND subtotal <= {cfg.TOTAL_MAXIMO_BOLETA}),
    descuento_pct  REAL NOT NULL CHECK (descuento_pct BETWEEN 0 AND {cfg.DESCUENTO_MAXIMO}),
    total          REAL NOT NULL CHECK (total >= 0),
    medio          TEXT NOT NULL,
    usuario        TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS detalle_venta (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    venta_id  INTEGER NOT NULL REFERENCES ventas(id) ON DELETE CASCADE,
    codigo    TEXT NOT NULL,
    nombre    TEXT NOT NULL,
    cantidad  REAL NOT NULL CHECK (cantidad > 0 AND cantidad <= {C}),
    precio    REAL NOT NULL CHECK (precio > 0 AND precio <= {P}),
    encargo   INTEGER NOT NULL DEFAULT 0 CHECK (encargo IN (0, 1))
);
CREATE TABLE IF NOT EXISTS fiados (
    venta_id  INTEGER PRIMARY KEY REFERENCES ventas(id) ON DELETE CASCADE,
    cliente   TEXT NOT NULL,
    telefono  TEXT NOT NULL,
    monto     REAL NOT NULL CHECK (monto >= 0),
    fecha     TEXT NOT NULL,
    estado    TEXT NOT NULL CHECK (estado IN ('pendiente', 'pagado'))
);
CREATE TABLE IF NOT EXISTS compras (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha      TEXT NOT NULL,
    codigo     TEXT NOT NULL,
    cantidad   REAL NOT NULL CHECK (cantidad > 0 AND cantidad <= {C}),
    costo      REAL NOT NULL CHECK (costo > 0 AND costo <= {P}),
    proveedor  TEXT NOT NULL,
    usuario    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS auditoria (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario     TEXT NOT NULL,
    accion      TEXT NOT NULL CHECK (accion IN ({acciones})),
    entidad     TEXT NOT NULL,
    detalle     TEXT NOT NULL,
    fecha_hora  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS meta (clave TEXT PRIMARY KEY, valor TEXT NOT NULL);

-- El historial de cambios no se puede alterar ni borrar (ni desde el programa ni a mano con SQL)
CREATE TRIGGER IF NOT EXISTS auditoria_sin_update BEFORE UPDATE ON auditoria
BEGIN SELECT RAISE(ABORT, 'La auditoría no se puede modificar'); END;
CREATE TRIGGER IF NOT EXISTS auditoria_sin_delete BEFORE DELETE ON auditoria
BEGIN SELECT RAISE(ABORT, 'La auditoría no se puede eliminar'); END;
"""


def inicializar():
    """Crea las tablas si no existen (se puede llamar en cada arranque)."""
    with transaccion() as con:
        con.executescript(_esquema())
