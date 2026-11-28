"""Pruebas de robustez: valores extremos, inf/nan, límites, restricciones de la base de datos,
atomicidad de transacciones y fallos de disco. Usa una base temporal.
Ejecutar:  python pruebas_validaciones.py"""
import builtins, io, os, shutil, sys, tempfile
from contextlib import redirect_stdout

import configuracion as cfg
from capa_datos import base_datos as bd
from capa_datos import repositorio as repo
from capa_negocio import inventario as inv
from capa_negocio import migracion
from capa_negocio import usuarios as usr
from capa_negocio import ventas as ve
from capa_negocio.reglas import ErrorNegocio
from capa_presentacion import menus as mn
from capa_presentacion import validaciones as va
import main as principal

ORIGINAL = os.path.join(bd.DATA_DIR, "Productos.txt")
tmp = tempfile.mkdtemp()
bd.DATA_DIR = tmp
usr.ITERACIONES = 1000            # solo en pruebas: acelera el hash de contraseñas


def reiniciar():
    for f in os.listdir(tmp):
        os.remove(os.path.join(tmp, f))
    shutil.copy(ORIGINAL, tmp)
    bd.inicializar()
    migracion.importar_txt_si_corresponde()
    ejecutar(mn.crear_usuario_ui, ["admin", "pulsar2016", "pulsar2016"])


def ejecutar(funcion, entradas, *args):
    """Simula el teclado. Devuelve (resultado, salida, excepción)."""
    it = iter(entradas)
    def falso(prompt=""):
        r = next(it)           # si faltan entradas, StopIteration = el programa quedó en bucle pidiendo datos
        print(prompt + r)
        return r
    original, original_s = builtins.input, va._pedir_secreto
    builtins.input, va._pedir_secreto = falso, falso
    buf, exc, res = io.StringIO(), None, None
    try:
        with redirect_stdout(buf):
            res = funcion(*args)
    except StopIteration:
        exc = "StopIteration"
    except Exception as e:                      # cualquier error técnico = fallo de la prueba
        exc = f"{type(e).__name__}: {e}"
    finally:
        builtins.input, va._pedir_secreto = original, original_s
    return res, buf.getvalue(), exc


fallos = []
def verificar(nombre, condicion, detalle=""):
    print(("  OK   " if condicion else "  FALLA"), nombre, detalle if not condicion else "")
    if not condicion:
        fallos.append(nombre)


def n_prod():
    return len(repo.listar_productos())


def prod(cod):
    return repo.obtener_producto(cod)


reiniciar()
# ---------- 1. Valores numéricos peligrosos en los PRECIOS ----------
print("[1] Precios: inf, nan, notación científica, negativos y topes")
base = ["T-1", "Nombre", "Cat", "Marca", "Moto", "1"]          # hasta la unidad
for malo in ["inf", "-inf", "Infinity", "nan", "NaN", "1e999", "1e308", "9" * 400, "1_000", "٣٠", "２０", "0", "-5",
             "abc", "", "  ", "12,5,3", "1.2.3", "50000.01", "999999"]:
    for pos, campo in [(0, "compra"), (1, "venta"), (2, "mecánico")]:
        reiniciar()
        seq = base[:]
        for i, v in enumerate(["10", "20", "20"]):
            if i == pos:
                seq += [malo]
            seq += [v]
        seq += ["5", "U1", "Prov"]
        r, out, exc = ejecutar(mn.agregar_producto_ui, seq, "admin")
        ps = repo.listar_productos()
        ok = exc is None and r is True and len(ps) == 51 and all(
            0 < p["p_compra"] <= cfg.PRECIO_MAXIMO and 0 < p["p_venta"] <= cfg.PRECIO_MAXIMO for p in ps)
        verificar(f"precio {campo} = {malo[:12]!r} rechazado y reintentado", ok, f"exc={exc} r={r}")

reiniciar()
r, out, exc = ejecutar(mn.agregar_producto_ui, base + ["50000", "50000", "50000", "5", "U1", "Prov"], "admin")
verificar("precio exactamente en el tope (50000) se acepta", exc is None and r is True)

# ---------- 2. Stock / cantidades ----------
print("[2] Stock inicial y cantidades")
for malo in ["inf", "nan", "1e999", "10001", "99999999999999", "-1", "2.5", "abc"]:
    reiniciar()
    r, out, exc = ejecutar(mn.agregar_producto_ui, base + ["10", "20", "20", malo, "5", "U1", "Prov"], "admin")
    stock = prod("T-1")["stock"] if prod("T-1") else None
    verificar(f"stock {malo!r} rechazado (unidad) y luego 5", exc is None and r is True and stock == 5.0, f"exc={exc} stock={stock}")
reiniciar()
r, out, exc = ejecutar(mn.agregar_producto_ui, ["L-1", "Aceite", "Lub", "M", "Mo", "4", "10", "20", "20", "inf", "12.5", "U1", "P"], "admin")
verificar("litro: stock inf rechazado, 12.5 aceptado", exc is None and r is True and prod("L-1")["stock"] == 12.5)
reiniciar()
r, out, exc = ejecutar(mn.agregar_producto_ui, base + ["10", "20", "20", "0", "U1", "Prov"], "admin")
verificar("stock inicial 0 permitido (producto por encargo)", exc is None and r is True)
reiniciar()
r, out, exc = ejecutar(mn.agregar_producto_ui, base + ["10", "20", "20", "10000", "U1", "Prov"], "admin")
verificar("stock exactamente en el tope (10000) se acepta", exc is None and r is True and prod("T-1")["stock"] == 10000)

# ---------- 3. Textos, códigos y campos vacíos ----------
print("[3] Textos, códigos y campos vacíos")
reiniciar()
r, out, exc = ejecutar(mn.agregar_producto_ui, ["T|9", "T:9", "T;9", "FIN", "fin", "T 9", "A" * 16, "-X", "", "   ", "t-9",
                                                "Nom|bre", "", "  ", "Nombre", "", "Cat", "Marca", " ", "Moto", "1", "10", "20", "20", "5", "", "U1", "", "Prov"], "admin")
verificar("códigos con | : ; espacio, FIN, largos, '-X' o VACÍOS rechazados; nombre/marca/ubicación/proveedor vacíos rechazados",
          exc is None and r is True and prod("T-9") is not None and n_prod() == 51, f"exc={exc}")
reiniciar()
r, out, exc = ejecutar(mn.agregar_producto_ui, ["T-1", "x" * 61, "N" * 60, "C", "M", "Mo", "1", "10", "20", "20", "5", "U1", "P"], "admin")
verificar("nombre de 61 caracteres rechazado; 60 aceptado", exc is None and r is True and "Máximo 60" in out)
reiniciar()
r, out, exc = ejecutar(mn.agregar_producto_ui, ["T-1", "Nom\x07bre", "Nombre", "C", "M", "Mo", "1", "10", "20", "20", "5", "U1", "P"], "admin")
verificar("caracteres de control rechazados", exc is None and r is True and "control" in out)
reiniciar()
r, out, exc = ejecutar(mn.agregar_producto_ui, ["T-1", "N", "C", "M", "Mo", "1", "10", "20", "20", "5", "U" * 21, "U1", "P"], "admin")
verificar("ubicación de 21 caracteres rechazada", exc is None and r is True and "Máximo 20" in out)
reiniciar()
r, out, exc = ejecutar(mn.iniciar_sesion_ui, ["", "  ", "admin", "", "   ", "pulsar2016"])
verificar("usuario y contraseña vacíos rechazados al iniciar sesión", exc is None and r == ("admin", "administrador") and out.count("vacío") + out.count("vacía") >= 3, f"exc={exc}")
reiniciar()
r, out, exc = ejecutar(mn.realizar_venta_ui, ["", "Cliente", "", "987654321", "", "1", "", "CUB-001", "1", "FIN", "0", "1"], "admin")
verificar("venta: cliente y código vacíos rechazados", exc is None and r is not None and out.count("vacío") == 2)

# ---------- 4. Coherencia de precios ----------
print("[4] Coherencia de precios")
reiniciar()
r, out, exc = ejecutar(mn.agregar_producto_ui, base + ["100", "50", "50"], "admin")
verificar("venta < compra rechazado", r is False and n_prod() == 50)
reiniciar()
r, out, exc = ejecutar(mn.agregar_producto_ui, base + ["100", "150", "90"], "admin")
verificar("mecánico < compra rechazado", r is False and n_prod() == 50)
reiniciar()
r, out, exc = ejecutar(mn.agregar_producto_ui, base + ["100", "150", "160"], "admin")
verificar("mecánico > venta público rechazado", r is False and n_prod() == 50)

# ---------- 5. Modificar precio ----------
print("[5] Modificar precio")
for malo in ["inf", "nan", "1e999", "50001", "0", "-3", "abc", "", "10"]:   # 10 < compra de CAS-001 (95)
    reiniciar()
    r, out, exc = ejecutar(mn.modificar_producto_ui, ["cas-001", "1", malo, "150"], "admin")
    pv = prod("CAS-001")["p_venta"]
    ok = exc is None and (pv == 150.0 if malo != "10" else (r is False and pv == 139.0))
    verificar(f"modificar precio {malo!r}", ok, f"exc={exc} pventa={pv}")
reiniciar()
r, out, exc = ejecutar(mn.modificar_producto_ui, ["cas-001", "3", "1001", "-1", "abc", "5"], "admin")
verificar("stock mínimo: 1001, -1 y abc rechazados; 5 aceptado", exc is None and r is True and prod("CAS-001")["stock_min"] == 5)

# ---------- 6. Registrar compra ----------
print("[6] Registrar compra")
for malo in ["inf", "nan", "1e999", "0", "-2", "10001", "2.5", ""]:
    reiniciar()
    r, out, exc = ejecutar(mn.registrar_compra_ui, ["CAS-001", malo, "3", "100"], "admin")
    st = prod("CAS-001")["stock"]
    verificar(f"compra cantidad {malo!r}", exc is None and r is True and st == 17.0, f"exc={exc} stock={st}")
reiniciar()
r, out, exc = ejecutar(mn.registrar_compra_ui, ["CAS-001", "9990", "100"], "admin")
verificar("compra que haría pasar el stock total de 10000 se rechaza", exc is None and r is False)
reiniciar()
r, out, exc = ejecutar(mn.registrar_compra_ui, ["CAS-001", "1", "inf", "1e999", "100"], "admin")
verificar("costo inf/1e999 rechazado", exc is None and r is True and prod("CAS-001")["p_compra"] == 100.0)
reiniciar()
r, out, exc = ejecutar(mn.registrar_compra_ui, ["CAS-001", "1", "200"], "admin")
verificar("costo mayor al precio de venta genera advertencia", exc is None and "ADVERTENCIA" in out)

# ---------- 7. Ventas ----------
print("[7] Ventas")
cab = ["Cliente", "987654321", "", "1"]
for malo in ["inf", "nan", "1e999", "10001", "99999999999999999999", "0", "-1", "2.5", ""]:
    reiniciar()
    r, out, exc = ejecutar(mn.realizar_venta_ui, cab + ["CAS-001", malo, "1", "FIN", "0", "1"], "admin")
    st = prod("CAS-001")["stock"]
    verificar(f"venta cantidad {malo!r} (unidad)", exc is None and r is not None and st == 13.0, f"exc={exc} stock={st}")
for malo in ["inf", "nan", "1e999", "10001", "0", "-1"]:
    reiniciar()
    r, out, exc = ejecutar(mn.realizar_venta_ui, cab + ["ACE-002", malo, "1.5", "FIN", "0", "1"], "admin")
    st = prod("ACE-002")["stock"]
    verificar(f"venta litros {malo!r}", exc is None and r is not None and st == 34.5, f"exc={exc} stock={st}")
for malo in ["inf", "nan", "1e999", "26", "-1", "25.01", ""]:
    reiniciar()
    r, out, exc = ejecutar(mn.realizar_venta_ui, cab + ["CUB-001", "1", "FIN", malo, "10", "1"], "admin")
    verificar(f"descuento {malo!r}", exc is None and r is not None, f"exc={exc}")
reiniciar()
r, out, exc = ejecutar(mn.realizar_venta_ui, ["Cliente", "٩٨٧٦٥٤٣٢١", "²²²²²²²²²", "987654321", "", "1", "CUB-001", "1", "FIN", "0", "1"], "admin")
verificar("teléfono con dígitos no ASCII rechazado", exc is None and r is not None and out.count("empezar con 9") == 2)
reiniciar()
r, out, exc = ejecutar(mn.realizar_venta_ui, ["Cl|iente", "Cliente", "987654321", "a@b", "a@b.com", "1", "CUB-001", "1", "FIN", "0", "1"], "admin")
verificar("cliente con '|' y correo sin punto rechazados", exc is None and r is not None and "Correo no válido" in out)
reiniciar()
seq = cab[:]
for _ in range(cfg.MAX_ITEMS_BOLETA):
    seq += ["LUB-002", "1", "s"]                    # stock 0 → pedido por encargo, así se llena la boleta
seq += ["0", "1"]
r, out, exc = ejecutar(mn.realizar_venta_ui, seq, "admin")
verificar("máximo 50 productos por boleta", exc is None and r is not None and "máximo de 50" in out)
reiniciar()
r, out, exc = ejecutar(mn.realizar_venta_ui, cab + ["CAS-005", "2", "CAS-005", "2", "n", "FIN", "0", "1"], "admin")
verificar("líneas repetidas del mismo producto no superan el stock (stock 3: 2 + 2 → solo se vende 2)",
          exc is None and r is not None and "disponible: 1" in out and prod("CAS-005")["stock"] == 1.0)
reiniciar()
repo.actualizar_campo("CAS-001", "p_venta", 50000.0)
with bd.transaccion() as con:
    con.execute("UPDATE productos SET stock = 10000 WHERE codigo = 'CAS-001'")
r, out, exc = ejecutar(mn.realizar_venta_ui, cab + ["CAS-001", "10", "CAS-001", "1", "FIN", "0", "1"], "admin")
verificar("total de boleta limitado a S/ 500,000", exc is None and r is not None and "500,000.00" in out and prod("CAS-001")["stock"] == 9990)

# ---------- 8. Inyección SQL y textos hostiles ----------
print("[8] Inyección SQL")
reiniciar()
malicioso = "'; DROP TABLE productos; --"
r, out, exc = ejecutar(mn.realizar_venta_ui, [malicioso, "987654321", "", "1", "CUB-001", "1", "FIN", "0", "1"], "admin")
verificar("cliente con SQL malicioso se guarda como texto y las tablas siguen intactas",
          exc is None and r is not None and n_prod() == 50 and repo.listar_ventas()[0]["cliente"] == malicioso)
r, out, exc = ejecutar(mn.buscar_ui, ["2", malicioso], "admin", "administrador")
verificar("búsqueda con SQL malicioso no falla ni borra datos", exc is None and n_prod() == 50)
r, out, exc = ejecutar(mn.iniciar_sesion_ui, ["admin' OR '1'='1", "x", "admin", "' OR '1'='1", "a", "b"])
verificar("login con inyección SQL no concede acceso", exc is None and r is None)

# ---------- 9. Restricciones de la base de datos (última barrera) ----------
print("[9] Restricciones CHECK / PK / FK de la base de datos")
reiniciar()
ok_base = ("X-1", "n", "c", "m", "mo", "unidad", 10.0, 20.0, 15.0, 5.0, 2, "A1", "p")
cols = ",".join(repo.CAMPOS_PRODUCTO)
def insertar_directo(valores):
    with bd.transaccion() as con:
        con.execute(f"INSERT INTO productos ({cols}) VALUES ({','.join('?' * 13)})", valores)
def variante(i, valor):
    v = list(ok_base)
    v[i] = valor
    return tuple(v)
casos_malos = {"precio inf": variante(6, float("inf")), "precio nan": variante(7, float("nan")),
               "precio negativo": variante(8, -1.0), "precio > tope": variante(6, 50000.01),
               "stock negativo": variante(9, -1.0), "stock > tope": variante(9, 10001.0),
               "unidad inválida": variante(5, "docena"), "código vacío": variante(0, ""),
               "nombre de 61": variante(1, "x" * 61), "stock_min 1001": variante(10, 1001),
               "código repetido": variante(0, "CAS-001")}
for nombre, valores in casos_malos.items():
    try:
        insertar_directo(valores)
        rechazado = False
    except bd.ErrorIntegridad:
        rechazado = True
    verificar(f"BD rechaza: {nombre}", rechazado and n_prod() == 50)
insertar_directo(ok_base)
verificar("BD acepta un producto válido", n_prod() == 51)
for nombre, sql in {"descuento 30%": "INSERT INTO ventas (fecha,cliente,telefono,correo,tipo,subtotal,descuento_pct,total,medio,usuario) VALUES ('f','c','t','-',1,10,30,7,'Efectivo','admin')",
                    "detalle sin venta (FK)": "INSERT INTO detalle_venta (venta_id,codigo,nombre,cantidad,precio) VALUES (999,'X','n',1,1)",
                    "fiado con estado inválido": "INSERT INTO fiados VALUES (1,'c','t',1,'f','debe')",
                    "acción de auditoría inválida": "INSERT INTO auditoria (usuario,accion,entidad,detalle,fecha_hora) VALUES ('a','Hackear','x','y','z')"}.items():
    try:
        with bd.transaccion() as con:
            con.execute(sql)
        rechazado = False
    except bd.ErrorIntegridad:
        rechazado = True
    verificar(f"BD rechaza: {nombre}", rechazado)

# ---------- 10. Atomicidad y fallos de la base de datos ----------
print("[10] Atomicidad y fallos de disco")
reiniciar()
with bd.transaccion() as con:        # fuerza un fallo DENTRO de la transacción de venta, después de descontar stock
    con.execute("CREATE TRIGGER falla_fiado BEFORE INSERT ON fiados BEGIN SELECT RAISE(ABORT, 'fallo simulado'); END")
r, out, exc = ejecutar(mn.realizar_venta_ui, cab + ["CAS-001", "1", "FIN", "0", "5"], "admin")
verificar("venta a crédito que falla a mitad: se revierte TODO (venta, detalle, stock)",
          exc is None and r is None and prod("CAS-001")["stock"] == 14.0 and len(repo.listar_ventas()) == 0
          and "No se hicieron cambios" in out)
with bd.transaccion() as con:
    con.execute("DROP TRIGGER falla_fiado")

reiniciar()
def falla(*a, **k):
    raise bd.ErrorBD("disk I/O error")
guardados = {n: getattr(repo, n) for n in ("insertar_producto", "actualizar_campo", "registrar_venta", "aplicar_compra", "eliminar_producto")}
for n in guardados:
    setattr(repo, n, falla)
_, out, exc = ejecutar(lambda: mn._seguro(mn.agregar_producto_ui, "admin"), base + ["10", "20", "20", "5", "U1", "Prov"])
verificar("agregar con fallo de disco: no se cae y no guarda", exc is None and "No se hicieron cambios" in out and n_prod() == 50)
_, out, exc = ejecutar(lambda: mn._seguro(mn.modificar_producto_ui, "admin"), ["CAS-001", "1", "150"])
verificar("modificar con fallo de disco: no se cae y el precio sigue igual", exc is None and "No se hicieron cambios" in out and prod("CAS-001")["p_venta"] == 139.0)
_, out, exc = ejecutar(lambda: mn._seguro(mn.realizar_venta_ui, "admin"), cab + ["CAS-001", "1", "FIN", "0", "1"])
verificar("venta con fallo de disco: no se cae y el stock no cambia", exc is None and "No se hicieron cambios" in out and prod("CAS-001")["stock"] == 14.0)
_, out, exc = ejecutar(lambda: mn._seguro(mn.registrar_compra_ui, "admin"), ["CAS-001", "1", "100"])
verificar("compra con fallo de disco: no se cae y el stock no cambia", exc is None and prod("CAS-001")["stock"] == 14.0)
for n, f in guardados.items():
    setattr(repo, n, f)

reiniciar()
original_conn = bd.transaccion
r_exc = None
class Roto:
    def __enter__(self):
        raise bd.ErrorBD("unable to open database file")
    def __exit__(self, *a):
        return False
bd.transaccion = lambda: Roto()
_, out, exc = ejecutar(principal.main, [])
bd.transaccion = original_conn
verificar("base de datos inaccesible al arrancar: mensaje claro, sin traceback", exc is None and "Error de base de datos" in out, f"exc={exc}")

# ---------- 11. Permisos en la capa de negocio ----------
print("[11] Permisos")
reiniciar()
ejecutar(mn.crear_usuario_ui, ["almacen", "clave123", "clave123", "2"], "admin")
for nombre, f in {"agregar": lambda: inv.agregar_producto({}, "almacen"), "modificar": lambda: inv.modificar_campo("CAS-001", "p_venta", 150, "almacen"),
                  "eliminar": lambda: inv.eliminar_producto("CAS-001", "almacen"), "compra": lambda: inv.registrar_compra("CAS-001", 1, 10, "almacen"),
                  "usuario inexistente": lambda: inv.eliminar_producto("CAS-001", "fantasma"), "actor None": lambda: usr.crear_usuario("x", "abcd", "encargado", None)}.items():
    try:
        f()
        bloqueado = False
    except ErrorNegocio:
        bloqueado = True
    verificar(f"{nombre}: solo administrador", bloqueado)
verificar("nada se modificó", n_prod() == 50 and prod("CAS-001")["p_venta"] == 139.0)

# ---------- 12. Teclado: Ctrl+D / Ctrl+C ----------
print("[12] Ctrl+C / Ctrl+D")
def _raiser(exc_type):
    def f(prompt=""):
        raise exc_type()
    return f
for tipo in (EOFError, KeyboardInterrupt):
    original, builtins.input = builtins.input, _raiser(tipo)
    buf = io.StringIO()
    try:
        with redirect_stdout(buf):
            principal.main()
        exc = None
    except BaseException as e:
        exc = type(e).__name__
    finally:
        builtins.input = original
    verificar(f"{tipo.__name__} cierra el programa limpiamente", exc is None and "Saliendo" in buf.getvalue(), f"exc={exc}")

print()
print("TODO OK" if not fallos else f"{len(fallos)} FALLO(S): {fallos}")
shutil.rmtree(tmp, ignore_errors=True)
sys.exit(1 if fallos else 0)
