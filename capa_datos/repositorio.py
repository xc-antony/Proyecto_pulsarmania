"""Capa de datos: consultas SQL. Sin reglas de negocio ni print/input.

Las funciones de escritura aceptan `aud=(usuario, accion, entidad, detalle)`; el registro de
auditoría se guarda en la MISMA transacción que el cambio (o se guardan ambos o ninguno)."""
from datetime import datetime

from . import base_datos as bd

CAMPOS_PRODUCTO = ("codigo", "nombre", "categoria", "marca", "moto", "unidad", "p_compra", "p_venta",
                   "p_mec", "stock", "stock_min", "ubicacion", "proveedor")
CAMPOS_EDITABLES = ("p_venta", "p_mec", "stock_min")


def ahora():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _auditar(con, aud):
    if aud:
        usuario, accion, entidad, detalle = aud
        con.execute("INSERT INTO auditoria (usuario, accion, entidad, detalle, fecha_hora) VALUES (?,?,?,?,?)",
                    (usuario, accion, entidad, detalle, ahora()))


def _filas(cursor):
    return [dict(r) for r in cursor.fetchall()]


# ---------------------------------------------------------------- auditoría
def registrar_auditoria(usuario, accion, entidad, detalle):
    with bd.transaccion() as con:
        _auditar(con, (usuario, accion, entidad, detalle))


def listar_auditoria(accion=None, limite=None):
    sql, params = "SELECT usuario, accion, entidad, detalle, fecha_hora FROM auditoria", []
    if accion:
        sql += " WHERE accion = ?"
        params.append(accion)
    sql += " ORDER BY id DESC LIMIT ?"
    params.append(limite if limite else -1)
    with bd.transaccion() as con:
        return _filas(con.execute(sql, params))


# ---------------------------------------------------------------- meta
def obtener_meta(clave):
    with bd.transaccion() as con:
        r = con.execute("SELECT valor FROM meta WHERE clave = ?", (clave,)).fetchone()
        return r["valor"] if r else None


def guardar_meta(clave, valor, aud=None):
    with bd.transaccion() as con:
        con.execute("INSERT OR REPLACE INTO meta (clave, valor) VALUES (?, ?)", (clave, valor))
        _auditar(con, aud)


# ---------------------------------------------------------------- usuarios
def contar_usuarios():
    with bd.transaccion() as con:
        return con.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0]


def contar_administradores():
    with bd.transaccion() as con:
        return con.execute("SELECT COUNT(*) FROM usuarios WHERE rol = 'administrador'").fetchone()[0]


def obtener_usuario(nombre):
    with bd.transaccion() as con:
        r = con.execute("SELECT nombre, clave_hash, rol FROM usuarios WHERE nombre = ?", (nombre,)).fetchone()
        return dict(r) if r else None


def listar_usuarios():
    with bd.transaccion() as con:
        return _filas(con.execute("SELECT nombre, rol FROM usuarios ORDER BY nombre"))


def insertar_usuario(nombre, clave_hash, rol, aud=None):
    with bd.transaccion() as con:
        con.execute("INSERT INTO usuarios (nombre, clave_hash, rol) VALUES (?,?,?)", (nombre, clave_hash, rol))
        _auditar(con, aud)


def actualizar_hash(nombre, clave_hash):
    with bd.transaccion() as con:
        con.execute("UPDATE usuarios SET clave_hash = ? WHERE nombre = ?", (clave_hash, nombre))


def eliminar_usuario(nombre, aud=None):
    with bd.transaccion() as con:
        n = con.execute("DELETE FROM usuarios WHERE nombre = ?", (nombre,)).rowcount
        if n:
            _auditar(con, aud)
        return n


# ---------------------------------------------------------------- productos
def listar_productos():
    with bd.transaccion() as con:
        return _filas(con.execute("SELECT * FROM productos ORDER BY codigo"))


def obtener_producto(codigo):
    with bd.transaccion() as con:
        r = con.execute("SELECT * FROM productos WHERE codigo = ?", (codigo,)).fetchone()
        return dict(r) if r else None


def insertar_producto(p, aud=None):
    cols = ", ".join(CAMPOS_PRODUCTO)
    marcas = ", ".join("?" for _ in CAMPOS_PRODUCTO)
    with bd.transaccion() as con:
        con.execute(f"INSERT INTO productos ({cols}) VALUES ({marcas})", [p[c] for c in CAMPOS_PRODUCTO])
        _auditar(con, aud)


def insertar_lote_productos(lista):
    """Importación inicial: ignora códigos repetidos. Devuelve cuántos se insertaron."""
    cols = ", ".join(CAMPOS_PRODUCTO)
    marcas = ", ".join("?" for _ in CAMPOS_PRODUCTO)
    nuevos = 0
    with bd.transaccion() as con:
        for p in lista:
            nuevos += con.execute(f"INSERT OR IGNORE INTO productos ({cols}) VALUES ({marcas})",
                                  [p[c] for c in CAMPOS_PRODUCTO]).rowcount
    return nuevos


def insertar_lote_usuarios(lista):
    nuevos = 0
    with bd.transaccion() as con:
        for nombre, clave_hash, rol in lista:
            nuevos += con.execute("INSERT OR IGNORE INTO usuarios (nombre, clave_hash, rol) VALUES (?,?,?)",
                                  (nombre, clave_hash, rol)).rowcount
    return nuevos


def actualizar_campo(codigo, campo, valor, aud=None):
    if campo not in CAMPOS_EDITABLES:
        raise ValueError(f"Campo no editable: {campo}")
    with bd.transaccion() as con:
        n = con.execute(f"UPDATE productos SET {campo} = ? WHERE codigo = ?", (valor, codigo)).rowcount
        if n:
            _auditar(con, aud)
        return n


def eliminar_producto(codigo, aud=None):
    with bd.transaccion() as con:
        n = con.execute("DELETE FROM productos WHERE codigo = ?", (codigo,)).rowcount
        if n:
            _auditar(con, aud)
        return n


# ---------------------------------------------------------------- compras
def aplicar_compra(codigo, cantidad, costo, proveedor, usuario, aud=None):
    """Suma stock, actualiza el costo y registra la compra, todo en una transacción."""
    with bd.transaccion() as con:
        n = con.execute("UPDATE productos SET stock = round(stock + ?, 2), p_compra = ? WHERE codigo = ?",
                        (cantidad, costo, codigo)).rowcount
        if n == 0:
            raise bd.ErrorIntegridad("El producto ya no existe")
        con.execute("INSERT INTO compras (fecha, codigo, cantidad, costo, proveedor, usuario) VALUES (?,?,?,?,?,?)",
                    (ahora(), codigo, cantidad, costo, proveedor, usuario))
        _auditar(con, aud)


def listar_compras():
    with bd.transaccion() as con:
        return _filas(con.execute(
            "SELECT id, fecha, codigo, cantidad, costo, proveedor, usuario FROM compras ORDER BY id"))


# ---------------------------------------------------------------- ventas
def registrar_venta(v, items):
    """Inserta venta + detalle + fiado, descuenta stock y audita: TODO o NADA.
    Si el stock quedaría negativo, el CHECK de la tabla aborta y se deshace todo."""
    with bd.transaccion() as con:
        cur = con.execute(
            "INSERT INTO ventas (fecha, cliente, telefono, correo, tipo, subtotal, descuento_pct, total, medio, usuario) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            (v["fecha"], v["cliente"], v["telefono"], v["correo"], v["tipo"], v["subtotal"],
             v["pct"], v["total"], v["medio"], v["usuario"]))
        vid = cur.lastrowid
        for it in items:
            con.execute("INSERT INTO detalle_venta (venta_id, codigo, nombre, cantidad, precio, encargo) "
                        "VALUES (?,?,?,?,?,?)",
                        (vid, it["codigo"], it["nombre"], it["cant"], it["precio"], 1 if it["encargo"] else 0))
            if not it["encargo"]:
                n = con.execute("UPDATE productos SET stock = round(stock - ?, 2) WHERE codigo = ?",
                                (it["cant"], it["codigo"])).rowcount
                if n == 0:
                    raise bd.ErrorIntegridad(f"El producto {it['codigo']} ya no existe")
        if v["medio"].startswith("Crédito"):
            con.execute("INSERT INTO fiados (venta_id, cliente, telefono, monto, fecha, estado) "
                        "VALUES (?,?,?,?,?,'pendiente')", (vid, v["cliente"], v["telefono"], v["total"], v["fecha"]))
        _auditar(con, (v["usuario"], "Insertar", "ventas",
                       f"Venta N°{vid:05d} | {v['cliente']} | S/ {v['total']:.2f} | {v['medio']}"))
        return vid


def listar_ventas():
    """Ventas con su detalle resumido en una cadena (codigo:cantidad:precio:S/E;...)."""
    with bd.transaccion() as con:
        ventas = _filas(con.execute("SELECT * FROM ventas ORDER BY id"))
        detalle = {}
        for d in con.execute("SELECT venta_id, codigo, cantidad, precio, encargo FROM detalle_venta ORDER BY id"):
            detalle.setdefault(d["venta_id"], []).append(
                f"{d['codigo']}:{d['cantidad']:g}:{d['precio']:.2f}:{'E' if d['encargo'] else 'S'}")
        for v in ventas:
            v["detalle"] = ";".join(detalle.get(v["id"], []))
        return ventas


def listar_detalle_vendido():
    with bd.transaccion() as con:
        return _filas(con.execute("SELECT codigo, cantidad FROM detalle_venta ORDER BY id"))


# ---------------------------------------------------------------- fiados
def listar_fiados(solo_pendientes=False):
    sql = "SELECT venta_id, cliente, telefono, monto, fecha, estado FROM fiados"
    if solo_pendientes:
        sql += " WHERE estado = 'pendiente'"
    with bd.transaccion() as con:
        return _filas(con.execute(sql + " ORDER BY venta_id"))


def marcar_fiado_pagado(venta_id, aud=None):
    with bd.transaccion() as con:
        n = con.execute("UPDATE fiados SET estado = 'pagado' WHERE venta_id = ? AND estado = 'pendiente'",
                        (venta_id,)).rowcount
        if n:
            _auditar(con, aud)
        return n
