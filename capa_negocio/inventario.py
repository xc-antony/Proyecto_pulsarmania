"""Inventario: ordenar, buscar, agregar, modificar, eliminar y reponer productos."""
import configuracion as cfg
from capa_datos import base_datos as bd
from capa_datos import repositorio as repo
from . import auditoria
from .reglas import (ErrorNegocio, exigir_cantidad, exigir_codigo, exigir_entero, exigir_precio, exigir_texto)
from .usuarios import exigir_admin


def listar():
    return repo.listar_productos()


def ordenar(productos, campo, descendente=False):
    """Ordenamiento por selección (algoritmo manual, sin sorted())."""
    lista = productos[:]
    n = len(lista)
    for i in range(n - 1):
        elegido = i
        for j in range(i + 1, n):
            a, b = lista[j][campo], lista[elegido][campo]
            if isinstance(a, str):
                a, b = a.lower(), b.lower()
            if (a > b) if descendente else (a < b):
                elegido = j
        lista[i], lista[elegido] = lista[elegido], lista[i]
    return lista


def buscar_binario(productos_ordenados, codigo):
    """Búsqueda binaria por código (la lista debe estar ordenada por código)."""
    bajo, alto = 0, len(productos_ordenados) - 1
    codigo = codigo.strip().upper()
    while bajo <= alto:
        medio = (bajo + alto) // 2
        actual = productos_ordenados[medio]["codigo"].upper()
        if actual == codigo:
            return medio
        if actual < codigo:
            bajo = medio + 1
        else:
            alto = medio - 1
    return -1


def buscar_texto(productos, texto):
    """Búsqueda lineal por nombre, marca o moto compatible (cadenas)."""
    texto = texto.strip().lower()
    return [p for p in productos
            if texto in p["nombre"].lower() or texto in p["marca"].lower() or texto in p["moto"].lower()]


def formato_cantidad(p):
    return f"{p['stock']:.1f}" if p["unidad"] == "litro" else f"{int(p['stock'])}"


def buscar_por_codigo(codigo, usuario):
    codigo = exigir_texto(codigo, "Código", cfg.LONG_CODIGO)
    orden = ordenar(listar(), "codigo")
    pos = buscar_binario(orden, codigo)
    auditoria.registrar(usuario, "Buscar", "productos", f"Código '{codigo}': {1 if pos != -1 else 0} resultado(s)")
    return orden[pos] if pos != -1 else None


def buscar_por_texto(texto, usuario):
    texto = exigir_texto(texto, "Texto a buscar")
    res = buscar_texto(listar(), texto)
    auditoria.registrar(usuario, "Buscar", "productos", f"Texto '{texto}': {len(res)} resultado(s)")
    return res


def obtener(codigo):
    """Producto por código (búsqueda binaria) o ErrorNegocio si no existe."""
    codigo = exigir_texto(codigo, "Código", cfg.LONG_CODIGO)
    orden = ordenar(listar(), "codigo")
    pos = buscar_binario(orden, codigo)
    if pos == -1:
        raise ErrorNegocio("El producto no existe")
    return orden[pos]


def productos_por_reponer():
    return [p for p in listar() if p["stock"] <= p["stock_min"]]


def validar_precios(p_compra, p_venta=None, p_mec=None):
    """Coherencia: compra <= mecánico <= venta público."""
    if p_venta is not None and p_venta < p_compra:
        raise ErrorNegocio("El precio de venta no puede ser menor al de compra")
    if p_mec is not None:
        if p_mec < p_compra:
            raise ErrorNegocio("El precio para mecánicos no puede ser menor al de compra")
        if p_venta is not None and p_mec > p_venta:
            raise ErrorNegocio("El precio para mecánicos no puede ser mayor al precio de venta público")


def agregar_producto(datos, usuario):
    exigir_admin(usuario)
    unidad = datos.get("unidad")
    if unidad not in cfg.UNIDADES:
        raise ErrorNegocio("Unidad no válida")
    p = {
        "codigo": exigir_codigo(datos.get("codigo")),
        "nombre": exigir_texto(datos.get("nombre"), "Nombre"),
        "categoria": exigir_texto(datos.get("categoria"), "Categoría"),
        "marca": exigir_texto(datos.get("marca"), "Marca"),
        "moto": exigir_texto(datos.get("moto"), "Moto compatible"),
        "unidad": unidad,
        "p_compra": exigir_precio(datos.get("p_compra"), "Precio de compra"),
        "p_venta": exigir_precio(datos.get("p_venta"), "Precio de venta"),
        "p_mec": exigir_precio(datos.get("p_mec"), "Precio para mecánicos"),
        "stock": exigir_cantidad(datos.get("stock"), unidad, "Stock inicial", permitir_cero=True),
        "stock_min": exigir_entero(datos.get("stock_min", cfg.STOCK_MINIMO_DEFECTO), "Stock mínimo",
                                   0, cfg.STOCK_MINIMO_MAXIMO),
        "ubicacion": exigir_texto(datos.get("ubicacion"), "Ubicación", cfg.LONG_UBICACION).upper(),
        "proveedor": exigir_texto(datos.get("proveedor"), "Proveedor"),
    }
    validar_precios(p["p_compra"], p["p_venta"], p["p_mec"])
    if buscar_binario(ordenar(listar(), "codigo"), p["codigo"]) != -1:
        raise ErrorNegocio("Ya existe un producto con ese código")
    try:
        repo.insertar_producto(p, aud=(usuario, "Insertar", "productos",
                                       f"{p['codigo']} - {p['nombre']} (stock {p['stock']:g}, "
                                       f"P.venta S/ {p['p_venta']:.2f})"))
    except bd.ErrorIntegridad:
        raise ErrorNegocio("No se pudo guardar el producto (código repetido o datos fuera de rango)")
    return p


def modificar_campo(codigo, campo, valor, usuario):
    """Modifica p_venta, p_mec o stock_min de un producto existente."""
    exigir_admin(usuario)
    prod = obtener(codigo)
    if campo == "stock_min":
        valor = exigir_entero(valor, "Stock mínimo", 0, cfg.STOCK_MINIMO_MAXIMO)
    elif campo == "p_venta":
        valor = exigir_precio(valor, "Precio de venta")
        if valor < prod["p_compra"]:
            raise ErrorNegocio("El precio de venta no puede ser menor al de compra")
        if valor < prod["p_mec"]:
            raise ErrorNegocio(f"El precio de venta no puede ser menor al precio para mecánicos ({prod['p_mec']:.2f})")
    elif campo == "p_mec":
        valor = exigir_precio(valor, "Precio para mecánicos")
        validar_precios(prod["p_compra"], prod["p_venta"], valor)
    else:
        raise ErrorNegocio("Campo no modificable")
    try:
        repo.actualizar_campo(prod["codigo"], campo, valor,
                              aud=(usuario, "Modificar", "productos",
                                   f"{prod['codigo']} {campo}: {prod[campo]:g} -> {valor:g}"))
    except bd.ErrorIntegridad:
        raise ErrorNegocio("No se pudo modificar el producto (valor fuera de rango)")
    return obtener(prod["codigo"])


def eliminar_producto(codigo, usuario):
    exigir_admin(usuario)
    prod = obtener(codigo)
    repo.eliminar_producto(prod["codigo"], aud=(usuario, "Eliminar", "productos",
                                                f"{prod['codigo']} - {prod['nombre']} (stock {formato_cantidad(prod)})"))
    return prod


def registrar_compra(codigo, cantidad, costo, usuario):
    """Compra a proveedor: aumenta el stock, actualiza el costo y deja registro en 'compras'."""
    exigir_admin(usuario)
    prod = obtener(codigo)
    cant = exigir_cantidad(cantidad, prod["unidad"], "Cantidad recibida")
    if prod["stock"] + cant > cfg.CANTIDAD_MAXIMA:
        raise ErrorNegocio(f"El stock total no puede superar {cfg.CANTIDAD_MAXIMA} "
                           f"(actual: {formato_cantidad(prod)})")
    costo = exigir_precio(costo, "Costo unitario")
    try:
        repo.aplicar_compra(prod["codigo"], cant, costo, prod["proveedor"], usuario,
                            aud=(usuario, "Modificar", "productos",
                                 f"Compra {prod['codigo']}: +{cant:g} a S/ {costo:.2f} "
                                 f"(stock {formato_cantidad(prod)} -> {prod['stock'] + cant:g})"))
    except bd.ErrorIntegridad:
        raise ErrorNegocio("No se pudo registrar la compra (datos fuera de rango)")
    nuevo = obtener(prod["codigo"])
    return {"producto": nuevo, "advertencia": costo > nuevo["p_venta"] or costo > nuevo["p_mec"], "costo": costo}
