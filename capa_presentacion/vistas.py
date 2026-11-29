"""Capa de presentación: cómo se muestran los datos en pantalla (tablas y boleta)."""
from capa_negocio import inventario as inv


def mostrar_tabla(lista, rol):
    """Muestra productos. Costos y proveedor solo los ve el administrador."""
    if not lista:
        print("No hay productos para mostrar.")
        return
    cab = f"{'CÓDIGO':<16}{'PRODUCTO':<30}{'MARCA':<10}{'P.VENTA':>8}{'P.MEC':>8}{'STOCK':>7}  UBIC"
    if rol == "administrador":
        cab += f"  {'P.COMPRA':>8}  PROVEEDOR"
    print(cab)
    print("-" * len(cab))
    for p in lista:
        fila = (f"{p['codigo']:<16}{p['nombre'][:29]:<30}{p['marca'][:9]:<10}{p['p_venta']:>8.2f}"
                f"{p['p_mec']:>8.2f}{inv.formato_cantidad(p):>7}  {p['ubicacion']}")
        if rol == "administrador":
            fila += f"  {p['p_compra']:>8.2f}  {p['proveedor']}"
        print(fila)
    print(f"Total de productos: {len(lista)}")


def mostrar_auditoria(registros):
    if not registros:
        print("No hay registros de auditoría.")
        return
    print(f"{'USUARIO':<14}{'ACCIÓN':<10}{'FECHA Y HORA':<21}DETALLE")
    print("-" * 80)
    for r in registros:
        print(f"{r['usuario'][:13]:<14}{r['accion']:<10}{r['fecha_hora']:<21}{r['detalle'][:60]}")
    print(f"Registros mostrados: {len(registros)}")


def imprimir_boleta(v):
    print("=" * 46)
    print("          PULSARMANIA CAJAMARCA")
    print("     Jr. España A8 - Cajamarca  (Nuevo RUS)")
    print(f"   BOLETA DE VENTA / TICKET N° {v['id']:05d}")
    print("=" * 46)
    print(f"Fecha: {v['fecha']}   Atendió: {v['usuario']}")
    print(f"Cliente: {v['cliente']}")
    print("-" * 46)
    for it in v["items"]:
        marca = " (POR ENCARGO)" if it["encargo"] else ""
        print(f"{it['cant']:>5g} x {it['nombre'][:24]:<24}{it['precio'] * it['cant']:>9.2f}{marca}")
    print("-" * 46)
    print(f"{'Subtotal':<36}{v['subtotal']:>10.2f}")
    print(f"{'Descuento ' + format(v['pct'], 'g') + '%':<36}{(-v['descuento'] if v['descuento'] else 0.0):>10.2f}")
    print(f"{'TOTAL S/':<36}{v['total']:>10.2f}")
    print(f"Medio de pago: {v['medio']}")
    print("=" * 46)
