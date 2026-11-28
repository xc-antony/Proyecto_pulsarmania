"""Importación única de los archivos .txt del prototipo (Productos.txt, Usuarios.txt) a la base de datos."""
import math
import os

import configuracion as cfg
from capa_datos import base_datos as bd
from capa_datos import repositorio as repo
from . import reglas as rg

SEP = "|"


def _leer(nombre):
    ruta = os.path.join(bd.DATA_DIR, nombre)
    if not os.path.isfile(ruta):
        return None
    with open(ruta, "r", encoding="utf-8") as f:
        return [l.rstrip("\n") for l in f if l.strip()]


def _producto_desde_linea(linea):
    c = linea.split(SEP)
    if len(c) != 13:
        raise rg.ErrorNegocio("campos incompletos")
    unidad = c[5]
    if unidad not in cfg.UNIDADES:
        raise rg.ErrorNegocio("unidad desconocida")
    p = {"codigo": rg.exigir_codigo(c[0]), "nombre": rg.exigir_texto(c[1], "Nombre"),
         "categoria": rg.exigir_texto(c[2], "Categoría"), "marca": rg.exigir_texto(c[3], "Marca"),
         "moto": rg.exigir_texto(c[4], "Moto"), "unidad": unidad,
         "p_compra": rg.exigir_precio(c[6]), "p_venta": rg.exigir_precio(c[7]), "p_mec": rg.exigir_precio(c[8]),
         "stock": rg.exigir_cantidad(c[9], unidad, "Stock", permitir_cero=True),
         "stock_min": rg.exigir_entero(c[10], "Stock mínimo", 0, cfg.STOCK_MINIMO_MAXIMO),
         "ubicacion": rg.exigir_texto(c[11], "Ubicación", cfg.LONG_UBICACION).upper(),
         "proveedor": rg.exigir_texto(c[12], "Proveedor")}
    if not all(math.isfinite(p[k]) for k in ("p_compra", "p_venta", "p_mec", "stock")):
        raise rg.ErrorNegocio("número no finito")
    rg_ok = p["p_compra"] <= p["p_mec"] <= p["p_venta"]
    if not rg_ok:
        raise rg.ErrorNegocio("precios incoherentes")
    return p


def importar_txt_si_corresponde():
    """Devuelve None si no hay nada que importar, o un dict con el resumen de la importación."""
    if repo.obtener_meta("migracion_txt"):
        return None
    lineas_prod, lineas_usr = _leer("Productos.txt"), _leer("Usuarios.txt")
    if lineas_prod is None and lineas_usr is None:
        return None
    productos, omitidas = [], 0
    for l in lineas_prod or []:
        try:
            productos.append(_producto_desde_linea(l))
        except rg.ErrorNegocio:
            omitidas += 1
    usuarios = []
    for l in lineas_usr or []:
        c = l.split(SEP)
        if len(c) == 3 and c[0].strip() and c[1].strip() and c[2] in cfg.ROLES:
            usuarios.append((c[0].strip().lower(), c[1].strip(), c[2]))
        else:
            omitidas += 1
    n_prod = repo.insertar_lote_productos(productos)
    n_usr = repo.insertar_lote_usuarios(usuarios)
    repo.guardar_meta("migracion_txt", repo.ahora(),
                      aud=("sistema", "Insertar", "migración",
                           f"Importados desde .txt: {n_prod} producto(s), {n_usr} usuario(s), {omitidas} omitida(s)"))
    return {"productos": n_prod, "usuarios": n_usr, "omitidas": omitidas}
