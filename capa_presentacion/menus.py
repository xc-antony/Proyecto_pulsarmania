"""Capa de presentación: menús y flujos de consola. No contiene SQL ni reglas de negocio:
pide datos, llama a la capa de negocio y muestra el resultado."""
import configuracion as cfg
from capa_datos import base_datos as bd
from capa_negocio import auditoria as aud
from capa_negocio import exportacion as exp
from capa_negocio import inventario as inv
from capa_negocio import usuarios as usr
from capa_negocio import ventas as ve
from capa_negocio.reglas import ErrorNegocio, StockInsuficiente
from . import validaciones as va
from . import vistas


# ------------------------------------------------------------------ usuarios y sesión
def crear_usuario_ui(actor=None):
    nombre = va.leer_texto("Nombre de usuario: ", max_largo=cfg.LONG_USUARIO).lower()
    clave = va.leer_clave("Contraseña: ", confirmar=True)
    rol = "administrador"
    if usr.hay_usuarios():
        print("Rol: 1) administrador  2) encargado de almacén")
        rol = cfg.ROLES[va.leer_opcion("Opción: ", 1, 2) - 1]
    try:
        rol = usr.crear_usuario(nombre, clave, rol, actor)
    except ErrorNegocio as e:
        print(f"Error: {e}")
        return False
    print(f"Usuario creado con rol: {rol}")
    return True


def eliminar_usuario_ui(actor):
    for u in usr.listar():
        print(f"  {u['nombre']:<20}{u['rol']}")
    nombre = va.leer_texto("Usuario a eliminar: ", max_largo=cfg.LONG_USUARIO)
    if not va.confirmar(f"¿Eliminar al usuario '{nombre.lower()}'?"):
        print("Operación cancelada")
        return False
    try:
        usr.eliminar_usuario(nombre, actor)
    except ErrorNegocio as e:
        print(f"Error: {e}")
        return False
    print("Usuario eliminado")
    return True


def iniciar_sesion_ui():
    """Devuelve (usuario, rol) o None tras MAX_INTENTOS_LOGIN intentos fallidos."""
    for intento in range(1, cfg.MAX_INTENTOS_LOGIN + 1):
        nombre = va.leer_texto("Usuario: ", max_largo=cfg.LONG_USUARIO)
        clave = va.leer_clave("Contraseña: ")
        sesion = usr.iniciar_sesion(nombre, clave)
        if sesion:
            print(f"Inicio de sesión exitoso. Rol: {sesion[1]}")
            return sesion
        print(f"Error: Usuario o contraseña incorrectos (intento {intento} de {cfg.MAX_INTENTOS_LOGIN})")
    print("Demasiados intentos fallidos. Volviendo al menú inicial.")
    return None


def menu_inicial():
    """Nada del sistema es accesible sin iniciar sesión."""
    while True:
        print("\n=== PULSARMANIA CAJAMARCA ===\n1. Iniciar sesión\n2. Crear usuario\n0. Salir")
        op = va.leer_opcion("Opción: ", 0, 2)
        if op == 0:
            return None
        if op == 2:
            if usr.hay_usuarios():
                print("Para crear usuarios, inicie sesión como administrador.")
            else:
                crear_usuario_ui()
        else:
            sesion = iniciar_sesion_ui()
            if sesion:
                return sesion


# ------------------------------------------------------------------ inventario
def ver_inventario_ui(rol):
    print("Ordenar por: 1) Código  2) Nombre  3) Menor stock  4) Precio de venta")
    op = va.leer_opcion("Opción: ", 1, 4)
    campo = {1: "codigo", 2: "nombre", 3: "stock", 4: "p_venta"}[op]
    vistas.mostrar_tabla(inv.ordenar(inv.listar(), campo), rol)


def buscar_ui(usuario, rol):
    print("Buscar por: 1) Código  2) Nombre / marca / moto")
    try:
        if va.leer_opcion("Opción: ", 1, 2) == 1:
            p = inv.buscar_por_codigo(va.leer_texto("Código: ", max_largo=cfg.LONG_CODIGO), usuario)
            vistas.mostrar_tabla([p] if p else [], rol)
        else:
            vistas.mostrar_tabla(inv.buscar_por_texto(va.leer_texto("Texto a buscar: "), usuario), rol)
    except ErrorNegocio as e:
        print(f"Error: {e}")


def agregar_producto_ui(usuario):
    """Registra un producto nuevo: ningún campo puede quedar vacío y todo tiene tope."""
    codigo = va.leer_codigo("Código del fabricante: ")
    if inv.buscar_binario(inv.ordenar(inv.listar(), "codigo"), codigo) != -1:
        print("Error: Ya existe un producto con ese código")
        return False
    d = {"codigo": codigo, "nombre": va.leer_texto("Nombre: "), "categoria": va.leer_texto("Categoría: "),
         "marca": va.leer_texto("Marca: "), "moto": va.leer_texto("Moto compatible (o 'Universal'): ")}
    print("Unidad: 1) unidad  2) par  3) juego  4) litro")
    d["unidad"] = cfg.UNIDADES[va.leer_opcion("Opción: ", 1, 4) - 1]
    print(f"(Los precios van de 0.01 a {cfg.PRECIO_MAXIMO:,.2f} soles)")
    d["p_compra"] = va.leer_precio("Precio de compra S/: ")
    d["p_venta"] = va.leer_precio("Precio de venta S/: ")
    try:
        inv.validar_precios(d["p_compra"], d["p_venta"])
        d["p_mec"] = va.leer_precio("Precio para mecánicos S/: ")
        inv.validar_precios(d["p_compra"], d["p_venta"], d["p_mec"])
        d["stock"] = va.leer_cantidad("Stock inicial: ", d["unidad"], minimo_cero=True)
        d["ubicacion"] = va.leer_texto("Ubicación en almacén: ", max_largo=cfg.LONG_UBICACION)
        d["proveedor"] = va.leer_texto("Proveedor: ")
        inv.agregar_producto(d, usuario)
    except ErrorNegocio as e:
        print(f"Error: {e}")
        return False
    print("Producto agregado correctamente")
    return True


def modificar_producto_ui(usuario):
    try:
        prod = inv.obtener(va.leer_texto("Código a modificar: ", max_largo=cfg.LONG_CODIGO))
        print(f"Producto: {prod['nombre']} | P.venta: {prod['p_venta']:.2f} | P.mec: {prod['p_mec']:.2f} "
              f"| Stock mín.: {prod['stock_min']} | Stock: {inv.formato_cantidad(prod)}")
        print("Modificar: 1) Precio de venta  2) Precio para mecánicos  3) Stock mínimo")
        op = va.leer_opcion("Opción: ", 1, 3)
        if op == 3:
            valor = va.leer_entero_positivo("Nuevo stock mínimo: ", maximo=cfg.STOCK_MINIMO_MAXIMO, minimo=0)
            campo = "stock_min"
        else:
            campo = "p_venta" if op == 1 else "p_mec"
            valor = va.leer_precio("Nuevo precio S/: ")
        inv.modificar_campo(prod["codigo"], campo, valor, usuario)
    except ErrorNegocio as e:
        print(f"Error: {e}")
        return False
    print("Producto modificado")
    return True


def eliminar_producto_ui(usuario):
    try:
        prod = inv.obtener(va.leer_texto("Código a eliminar: ", max_largo=cfg.LONG_CODIGO))
        print(f"Producto: {prod['nombre']} | Stock: {inv.formato_cantidad(prod)}")
        if not va.confirmar("¿Eliminar este producto definitivamente?"):
            print("Operación cancelada")
            return False
        inv.eliminar_producto(prod["codigo"], usuario)
    except ErrorNegocio as e:
        print(f"Error: {e}")
        return False
    print("Producto eliminado")
    return True


def registrar_compra_ui(usuario):
    try:
        prod = inv.obtener(va.leer_texto("Código del producto comprado: ", max_largo=cfg.LONG_CODIGO))
        cant = va.leer_cantidad("Cantidad recibida: ", prod["unidad"])
        if prod["stock"] + cant > cfg.CANTIDAD_MAXIMA:
            print(f"Error: El stock total no puede superar {cfg.CANTIDAD_MAXIMA} "
                  f"(actual: {inv.formato_cantidad(prod)})")
            return False
        costo = va.leer_precio("Costo unitario S/: ")
        r = inv.registrar_compra(prod["codigo"], cant, costo, usuario)
    except ErrorNegocio as e:
        print(f"Error: {e}")
        return False
    print(f"Compra registrada. Nuevo stock de {r['producto']['nombre']}: {inv.formato_cantidad(r['producto'])}")
    if r["advertencia"]:
        print(f"ADVERTENCIA: el nuevo costo ({r['costo']:.2f}) supera un precio de venta. "
              f"Use la opción 'Modificar producto' para evitar vender con pérdida")
    return True


# ------------------------------------------------------------------ ventas
def realizar_venta_ui(usuario):
    """Venta con varios productos en una sola boleta."""
    print("--- REALIZAR VENTA ---")
    cliente = va.leer_texto("Nombre del cliente: ")
    telefono = va.leer_telefono("Teléfono (9 dígitos): ")
    correo = va.leer_correo("Correo (Enter para omitir): ")
    print("Tipo de cliente: 1) Público general  2) Mecánico/Taller")
    tipo = va.leer_opcion("Opción: ", 1, 2)
    productos = inv.ordenar(inv.listar(), "codigo")
    items = []
    while True:
        if len(items) >= cfg.MAX_ITEMS_BOLETA:
            print(f"Se alcanzó el máximo de {cfg.MAX_ITEMS_BOLETA} productos por boleta")
            break
        codigo = va.leer_texto("Código del producto (FIN para terminar): ", max_largo=cfg.LONG_CODIGO).upper()
        if codigo == "FIN":
            break
        pos = inv.buscar_binario(productos, codigo)
        if pos == -1:
            print("Error: El producto no existe")
            continue
        prod = productos[pos]
        cant = (va.leer_decimal_positivo("Cantidad (litros): ") if prod["unidad"] == "litro"
                else va.leer_entero_positivo("Cantidad: "))
        try:
            try:
                ve.agregar_item(items, prod, cant, tipo)
            except StockInsuficiente as e:
                print(e)
                if not va.confirmar("¿Registrar como PEDIDO POR ENCARGO?"):
                    continue
                ve.agregar_item(items, prod, cant, tipo, encargo=True)
        except ErrorNegocio as e:
            print(f"Error: {e}")
    if not items:
        print("Venta cancelada: no se agregaron productos")
        return None
    pct = va.leer_descuento()
    for i, m in enumerate(ve.MEDIOS, 1):
        print(f"  {i}) {m}")
    medio = ve.MEDIOS[va.leer_opcion("Medio de pago: ", 1, len(ve.MEDIOS)) - 1]
    try:
        venta = ve.confirmar_venta(cliente, telefono, correo, tipo, items, pct, medio, usuario)
    except ErrorNegocio as e:
        print(f"Error: {e}")
        return None
    for a in venta["alertas"]:
        print(a)
    vistas.imprimir_boleta(venta)
    return venta["id"]


def historial_ui(usuario):
    try:
        ventas = ve.historial_por_cliente(va.leer_texto("Nombre del cliente a buscar: "), usuario)
    except ErrorNegocio as e:
        print(f"Error: {e}")
        return 0
    if not ventas:
        print("No hay ventas registradas para ese cliente")
        return 0
    for v in ventas:
        print(f"N°{v['id']:05d} | {v['fecha']} | {v['cliente']} | S/ {v['total']:.2f} | {v['medio']}")
    print(f"Ventas encontradas: {len(ventas)} | Total comprado: S/ {sum(v['total'] for v in ventas):.2f}")
    return len(ventas)


def fiados_ui(usuario):
    """Lista deudas pendientes y permite marcar una como pagada."""
    pendientes = ve.fiados_pendientes()
    if not pendientes:
        print("No hay deudas pendientes")
        return 0
    for f in pendientes:
        print(f"Venta N°{f['venta_id']:05d} | {f['cliente']} | Tel {f['telefono']} | S/ {f['monto']:.2f} | {f['fecha']}")
    print(f"Deuda total pendiente: S/ {sum(f['monto'] for f in pendientes):.2f}")
    if va.confirmar("¿Registrar pago de alguna deuda?"):
        try:
            ve.pagar_fiado(va.leer_entero_positivo("N° de venta pagada: "), usuario)
            print("Deuda marcada como pagada")
        except ErrorNegocio as e:
            print(f"Error: {e}")
    return len(pendientes)


def reportes_ui(rol):
    cods, cants = ve.mas_vendidos()
    print("MÁS VENDIDOS:")
    for c, n in zip(cods[:5], cants[:5]):
        print(f"  {c:<10} {n:g} und")
    print("PRODUCTOS POR REPONER (stock <= stock mínimo):")
    vistas.mostrar_tabla(inv.productos_por_reponer(), rol)
    return cods, cants


# ------------------------------------------------------------------ exportación y auditoría
def exportar_ui(usuario, rol):
    disponibles = exp.datasets_disponibles(rol)
    print("Datos a exportar:")
    for i, (_, etiqueta) in enumerate(disponibles, 1):
        print(f"  {i}) {etiqueta}")
    dataset = disponibles[va.leer_opcion("Opción: ", 1, len(disponibles)) - 1][0]
    print("Formato: " + "  ".join(f"{i}) {f.upper()}" for i, f in enumerate(exp.FORMATOS, 1)))
    formato = exp.FORMATOS[va.leer_opcion("Opción: ", 1, len(exp.FORMATOS)) - 1]
    try:
        ruta, n = exp.exportar(dataset, formato, rol, usuario)
    except ErrorNegocio as e:
        print(f"Error: {e}")
        return None
    print(f"Exportados {n} registro(s) en: {ruta}")
    return ruta


def auditoria_ui():
    print("Filtrar por acción: 0) Todas  " + "  ".join(f"{i}) {a}" for i, a in enumerate(cfg.ACCIONES, 1)))
    op = va.leer_opcion("Opción: ", 0, len(cfg.ACCIONES))
    registros = aud.listar(cfg.ACCIONES[op - 1] if op else None)
    vistas.mostrar_auditoria(registros)
    return registros


# ------------------------------------------------------------------ menú principal
def _seguro(funcion, *args):
    """Ejecuta una acción del menú sin que un fallo de disco o de la base de datos cierre el programa."""
    try:
        return funcion(*args)
    except bd.ErrorBD as e:
        print(f"Error: No se pudo completar la operación en la base de datos ({e}). No se hicieron cambios")
    except bd.ErrorIntegridad as e:
        print(f"Error: Los datos no cumplen las restricciones de la base de datos ({e}). No se hicieron cambios")
    except ErrorNegocio as e:
        print(f"Error: {e}")
    return None


def menu_principal(usuario, rol):
    es_admin = rol == "administrador"
    while True:
        print(f"\n=== MENÚ PRINCIPAL ({usuario} - {rol}) ===")
        print("1. Ver inventario\n2. Buscar producto\n3. Realizar venta\n4. Historial de ventas (por cliente)")
        print("5. Control de fiados\n6. Reportes (más vendidos / por reponer)\n7. Exportar datos")
        if es_admin:
            print("8. Agregar producto\n9. Modificar producto\n10. Eliminar producto")
            print("11. Registrar compra a proveedor\n12. Crear usuario\n13. Eliminar usuario")
            print("14. Auditoría (historial de cambios)")
        print("0. Cerrar sesión")
        op = va.leer_opcion("Opción: ", 0, 14 if es_admin else 7)
        if op == 0:
            _seguro(usr.cerrar_sesion, usuario)
            return
        acciones = {
            1: (ver_inventario_ui, rol), 2: (buscar_ui, usuario, rol), 3: (realizar_venta_ui, usuario),
            4: (historial_ui, usuario), 5: (fiados_ui, usuario), 6: (reportes_ui, rol),
            7: (exportar_ui, usuario, rol), 8: (agregar_producto_ui, usuario), 9: (modificar_producto_ui, usuario),
            10: (eliminar_producto_ui, usuario), 11: (registrar_compra_ui, usuario),
            12: (crear_usuario_ui, usuario), 13: (eliminar_usuario_ui, usuario), 14: (auditoria_ui,),
        }
        _seguro(*acciones[op])


def ejecutar():
    while True:
        sesion = _seguro(menu_inicial)
        if sesion is None:
            print("Saliendo del sistema...")
            return
        menu_principal(*sesion)
