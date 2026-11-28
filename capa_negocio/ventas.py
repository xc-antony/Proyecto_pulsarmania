"""Ventas: boleta con varios productos, historial por cliente, fiados y reportes."""
from datetime import datetime

import configuracion as cfg
from capa_datos import base_datos as bd
from capa_datos import repositorio as repo
from . import auditoria
from .reglas import (ErrorNegocio, StockInsuficiente, es_correo_valido, es_telefono_valido, exigir_cantidad,
                     exigir_entero, exigir_porcentaje, exigir_texto)

MEDIOS = list(cfg.MEDIOS_PAGO)


def calcular_totales(subtotal, descuento_pct):
    """Nuevo RUS: no se calcula IGV. Total = subtotal - descuento."""
    descuento = round(subtotal * descuento_pct / 100, 2)
    return descuento, round(subtotal - descuento, 2)


def subtotal_items(items):
    return round(sum(i["precio"] * i["cant"] for i in items), 2)


def agregar_item(items, producto, cantidad, tipo, encargo=False):
    """Agrega una línea a la boleta. Lanza StockInsuficiente si no alcanza y no es por encargo."""
    if len(items) >= cfg.MAX_ITEMS_BOLETA:
        raise ErrorNegocio(f"Se alcanzó el máximo de {cfg.MAX_ITEMS_BOLETA} productos por boleta")
    if tipo not in (1, 2):
        raise ErrorNegocio("Tipo de cliente no válido")
    cant = exigir_cantidad(cantidad, producto["unidad"], "Cantidad")
    # Descontar lo que ya está en el carrito de este mismo producto (evita sobreventa)
    en_carrito = sum(i["cant"] for i in items if i["codigo"] == producto["codigo"] and not i["encargo"])
    disponible = round(producto["stock"] - en_carrito, 2)
    if cant > disponible and not encargo:
        raise StockInsuficiente(max(disponible, 0))
    precio = producto["p_mec"] if tipo == 2 else producto["p_venta"]
    if subtotal_items(items) + precio * cant > cfg.TOTAL_MAXIMO_BOLETA:
        raise ErrorNegocio(f"El total de la boleta no puede superar S/ {cfg.TOTAL_MAXIMO_BOLETA:,.2f}")
    items.append({"codigo": producto["codigo"], "nombre": producto["nombre"], "cant": cant,
                  "precio": precio, "encargo": bool(encargo)})


def confirmar_venta(cliente, telefono, correo, tipo, items, pct, medio, usuario):
    """Valida todo de nuevo y registra la venta en una sola transacción. Devuelve la venta."""
    if not items:
        raise ErrorNegocio("No se agregaron productos")
    if len(items) > cfg.MAX_ITEMS_BOLETA:
        raise ErrorNegocio(f"Máximo {cfg.MAX_ITEMS_BOLETA} productos por boleta")
    cliente = exigir_texto(cliente, "Cliente")
    if not es_telefono_valido(telefono):
        raise ErrorNegocio("El teléfono debe tener 9 dígitos y empezar con 9")
    if correo != "-" and not es_correo_valido(correo):
        raise ErrorNegocio("Correo no válido")
    if tipo not in (1, 2):
        raise ErrorNegocio("Tipo de cliente no válido")
    if medio not in MEDIOS:
        raise ErrorNegocio("Medio de pago no válido")
    pct = exigir_porcentaje(pct)
    if repo.obtener_usuario(usuario) is None:
        raise ErrorNegocio("Usuario vendedor no válido")
    subtotal = subtotal_items(items)
    if subtotal > cfg.TOTAL_MAXIMO_BOLETA:
        raise ErrorNegocio(f"El total de la boleta no puede superar S/ {cfg.TOTAL_MAXIMO_BOLETA:,.2f}")
    descuento, total = calcular_totales(subtotal, pct)
    venta = {"fecha": datetime.now().strftime("%Y-%m-%d %H:%M"), "cliente": cliente, "telefono": telefono,
             "correo": correo, "tipo": tipo, "subtotal": subtotal, "pct": pct, "descuento": descuento,
             "total": total, "medio": medio, "usuario": usuario, "items": items}
    try:
        venta["id"] = repo.registrar_venta(venta, items)
    except bd.ErrorIntegridad:
        raise ErrorNegocio("No se pudo registrar la venta (stock insuficiente, producto inexistente o datos fuera de rango). No se hicieron cambios")
    venta["alertas"] = []
    for it in items:
        if not it["encargo"]:
            p = repo.obtener_producto(it["codigo"])
            if p and p["stock"] <= p["stock_min"]:
                msg = f"ALERTA: stock bajo de {p['nombre']} ({p['stock']:g} und)"
                if msg not in venta["alertas"]:
                    venta["alertas"].append(msg)
    return venta


def historial_por_cliente(nombre, usuario):
    """Ventas de un cliente (coincidencia parcial, sin distinguir mayúsculas)."""
    nombre = exigir_texto(nombre, "Nombre del cliente").lower()
    res = [v for v in repo.listar_ventas() if nombre in v["cliente"].lower()]
    auditoria.registrar(usuario, "Buscar", "ventas", f"Cliente '{nombre}': {len(res)} venta(s)")
    return res


def fiados_pendientes():
    return repo.listar_fiados(solo_pendientes=True)


def pagar_fiado(venta_id, usuario):
    venta_id = exigir_entero(venta_id, "N° de venta", 1, 10**9)
    if not repo.marcar_fiado_pagado(venta_id, aud=(usuario, "Modificar", "fiados",
                                                    f"Venta N°{venta_id:05d} marcada como pagada")):
        raise ErrorNegocio("No hay deuda pendiente con ese número")


def mas_vendidos():
    """Cuenta unidades vendidas por código usando dos arreglos paralelos."""
    codigos, cantidades = [], []
    for d in repo.listar_detalle_vendido():
        if d["codigo"] in codigos:
            cantidades[codigos.index(d["codigo"])] += d["cantidad"]
        else:
            codigos.append(d["codigo"])
            cantidades.append(d["cantidad"])
    for i in range(len(codigos) - 1):          # orden descendente por cantidad (burbuja)
        for j in range(len(codigos) - 1 - i):
            if cantidades[j] < cantidades[j + 1]:
                cantidades[j], cantidades[j + 1] = cantidades[j + 1], cantidades[j]
                codigos[j], codigos[j + 1] = codigos[j + 1], codigos[j]
    return codigos, cantidades
