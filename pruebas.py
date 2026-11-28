"""Casos de prueba funcionales. Usan una base de datos temporal (no tocan datos/ reales).
Ejecutar:  python pruebas.py"""
import builtins, io, json, os, shutil, sqlite3, sys, tempfile, zlib
from contextlib import redirect_stdout

import configuracion as cfg
from capa_datos import base_datos as bd
from capa_datos import repositorio as repo
from capa_negocio import auditoria as aud
from capa_negocio import exportacion as exp
from capa_negocio import inventario as inv
from capa_negocio import migracion
from capa_negocio import usuarios as usr
from capa_negocio import ventas as ve
from capa_negocio.reglas import ErrorNegocio
from capa_presentacion import menus as mn
from capa_presentacion import validaciones as va
import main as principal

RAIZ_DATOS = bd.DATA_DIR
tmp = tempfile.mkdtemp()
bd.DATA_DIR = tmp
exp.EXPORT_DIR = os.path.join(tmp, "exportaciones")
shutil.copy(os.path.join(RAIZ_DATOS, "Productos.txt"), tmp)      # solo los productos del prototipo


def ejecutar(funcion, entradas, *args):
    """Simula el teclado (input y getpass). Devuelve (resultado, salida)."""
    it = iter(entradas)
    def falso(prompt=""):
        r = next(it)
        print(prompt + r)
        return r
    def falso_secreto(prompt=""):
        r = next(it)
        print(prompt + "*" * len(r))
        return r
    original, original_s = builtins.input, va._pedir_secreto
    builtins.input, va._pedir_secreto = falso, falso_secreto
    buf = io.StringIO()
    try:
        with redirect_stdout(buf):
            res = funcion(*args)
    finally:
        builtins.input, va._pedir_secreto = original, original_s
    return res, buf.getvalue()


def stock_de(cod):
    return repo.obtener_producto(cod)["stock"]


resultados = []
def caso(cid, tipo, entrada, esperado, funcion, entradas, verificar, *args):
    try:
        res, out = ejecutar(funcion, entradas, *args)
        ok, obtenido = verificar(res, out)
    except Exception as e:                       # cualquier error técnico = fallo
        ok, obtenido = False, f"{type(e).__name__}: {e}"
    resultados.append({"id": cid, "tipo": tipo, "entrada": entrada, "esperado": esperado,
                       "obtenido": obtenido, "estado": "Pasó" if ok else "Falló"})
    print(cid, "Pasó" if ok else "FALLÓ", "-", obtenido)


def n_prod():
    return len(repo.listar_productos())


# ---------------------------------------------------------------- preparación
bd.inicializar()
resumen = migracion.importar_txt_si_corresponde()
caso("CP-00", "Normal", "Importar Productos.txt a la base de datos", "50 productos importados, 0 omitidas",
     lambda: resumen, [], lambda r, o: (r["productos"] == 50 and r["omitidas"] == 0 and n_prod() == 50,
                                        f"{r['productos']} productos importados, {r['omitidas']} omitidas"))
caso("CP-00b", "Normal", "Segundo arranque no vuelve a importar", "Devuelve None",
     migracion.importar_txt_si_corresponde, [], lambda r, o: (r is None and n_prod() == 50, "No se reimporta"))
ejecutar(mn.crear_usuario_ui, ["admin", "pulsar2016", "pulsar2016"])               # primer usuario = administrador
ejecutar(mn.crear_usuario_ui, ["almacen", "clave123", "clave123", "2"], "admin")
P = None

caso("CP-01", "Normal", "Venta de 1 casco, público, efectivo", "Total S/ 139.00; stock 14 → 13",
     mn.realizar_venta_ui, ["Luis Torres", "987654321", "", "1", "CAS-001", "1", "FIN", "0", "1"],
     lambda r, o: (stock_de("CAS-001") == 13 and "TOTAL S/" in o and "139.00" in o,
                   f"Total S/ 139.00; stock {stock_de('CAS-001'):g}"), "admin")

caso("CP-02", "Normal", "3 productos en una boleta (casco, 2 guantes, cargador), Yape", "Total S/ 352.00",
     mn.realizar_venta_ui, ["María Quispe", "976543210", "maria@gmail.com", "1", "CAS-003", "1", "GUA-001", "2",
                            "CAR-001", "1", "FIN", "0", "2"],
     lambda r, o: ("352.00" in o, "Total S/ 352.00" if "352.00" in o else "Total incorrecto"), "admin")

caso("CP-03", "Normal", "Aceite 10W-40 por litro: 1.5 L", "Total S/ 58.50; stock 36 → 34.5",
     mn.realizar_venta_ui, ["Juan Pérez", "965432109", "", "1", "ACE-002", "1.5", "FIN", "0", "1"],
     lambda r, o: (stock_de("ACE-002") == 34.5 and "58.50" in o,
                   f"Total S/ 58.50; stock {stock_de('ACE-002'):g}"), "almacen")

caso("CP-04", "Normal", "Mecánico: 4 L aceite + 2 puños, precio mecánico, crédito", "Total S/ 130.00 y deuda pendiente",
     mn.realizar_venta_ui, ["Taller Díaz", "954321098", "", "2", "ACE-001", "4", "PUN-001", "2", "FIN", "0", "5"],
     lambda r, o: ("130.00" in o and any(f["monto"] == 130.0 for f in ve.fiados_pendientes()),
                   "Total S/ 130.00; deuda pendiente registrada"), "admin")

caso("CP-05", "Normal", "Buscar por moto compatible: «NS200»", "3 productos encontrados",
     lambda: mn.vistas.mostrar_tabla(inv.buscar_texto(inv.listar(), "NS200"), "administrador"), [],
     lambda r, o: ("Total de productos: 3" in o, "3 productos encontrados" if "Total de productos: 3" in o else "Resultado distinto"))

caso("CP-06", "Límite", "Descuento exacto de 25% a cliente frecuente (casco S/ 155)", "Total S/ 116.25",
     mn.realizar_venta_ui, ["Rosa Vargas", "943210987", "", "1", "CAS-007", "1", "FIN", "25", "1"],
     lambda r, o: ("116.25" in o, "Total S/ 116.25" if "116.25" in o else "Total incorrecto"), "admin")

caso("CP-07", "Inválido", "Descuento de 30% (supera el máximo)", "Rechaza 30% y pide un valor ≤ 25",
     mn.realizar_venta_ui, ["Pedro Lima", "932109876", "", "1", "CUB-001", "1", "FIN", "30", "20", "1"],
     lambda r, o: ("máximo autorizado es 25%" in o and "28.00" in o, "Error mostrado; con 20% total S/ 28.00"), "admin")

caso("CP-08", "Límite", "Producto agotado (stock 0) → pedido por encargo", "Ofrece encargo; no descuenta stock",
     mn.realizar_venta_ui, ["Carlos Ruiz", "921098765", "", "1", "LUB-002", "1", "s", "FIN", "0", "3"],
     lambda r, o: (stock_de("LUB-002") == 0 and "POR ENCARGO" in o, "Boleta marcada POR ENCARGO; stock sigue en 0"), "admin")

caso("CP-09", "Inválido", "Agregar producto con código repetido cas-001", "Rechaza el registro",
     mn.agregar_producto_ui, ["cas-001"], lambda r, o: (r is False and n_prod() == 50, "Error: Ya existe un producto con ese código"), "admin")

caso("CP-10", "Inválido", "Dato mal escrito: teléfono «12345» y cantidad «abc», «-2»", "Rechaza y vuelve a pedir",
     mn.realizar_venta_ui, ["Ana Soto", "12345", "912345678", "", "1", "PUN-001", "abc", "-2", "2", "FIN", "0", "1"],
     lambda r, o: ("9 dígitos" in o and "número entero válido" in o and "mayor que 0" in o and "36.00" in o,
                   "3 errores rechazados; luego venta correcta S/ 36.00"), "admin")

caso("CP-11", "Inválido", "Iniciar sesión con contraseña incorrecta (3 intentos)", "Acceso denegado",
     mn.iniciar_sesion_ui, ["admin", "xxxx", "admin", "yyyy", "admin", "zzzz"],
     lambda r, o: (r is None and o.count("incorrectos") == 3 and "Demasiados intentos" in o, "3 intentos fallidos y bloqueo del acceso"))

caso("CP-12", "Límite", "Casco CAS-008 (stock 2): ingresar 2 + 2 en la misma venta", "Segunda línea rechazada (stock insuficiente)",
     mn.realizar_venta_ui, ["Eva Rojas", "911223344", "", "1", "CAS-008", "2", "CAS-008", "2", "n", "FIN", "0", "1"],
     lambda r, o: (stock_de("CAS-008") == 0 and "disponible: 0" in o, f"Stock final de CAS-008: {stock_de('CAS-008'):g}"), "admin")

caso("CP-13", "Normal", "Historial de ventas por cliente: «Taller»", "Encuentra 1 venta (S/ 130.00)",
     mn.historial_ui, ["Taller"], lambda r, o: (r == 1 and "130.00" in o, "1 venta encontrada: S/ 130.00"), "admin")

caso("CP-14", "Normal", "Reporte de productos más vendidos (arreglos paralelos)", "Lista ordenada de mayor a menor",
     mn.reportes_ui, [], lambda r, o: (r[1][0] == max(r[1]) and r[1] == sorted(r[1], reverse=True),
                                       f"Primero: {r[0][0]} ({r[1][0]:g} und), orden descendente"), "administrador")

# ---------------------------------------------------------------- autenticación y permisos
caso("CP-15", "Normal", "Inicio de sesión correcto", "Devuelve (admin, administrador)",
     mn.iniciar_sesion_ui, ["ADMIN", "pulsar2016"], lambda r, o: (r == ("admin", "administrador"), f"Sesión: {r}"))

caso("CP-16", "Inválido", "Contraseñas que no coinciden / demasiado corta al crear usuario", "Pide de nuevo; luego crea",
     mn.crear_usuario_ui, ["vendedor1", "abc", "abcd", "abcX", "abcd1", "abcd1", "2"],
     lambda r, o: (r is True and "al menos 4" in o and "no coinciden" in o and usr.iniciar_sesion("vendedor1", "abcd1") is not None,
                   "Rechazó clave corta y no coincidente; creó el usuario"), "admin")


def _encargado_intenta():
    errores = 0
    for f in (lambda: inv.agregar_producto({"codigo": "X-1"}, "almacen"),
              lambda: inv.modificar_campo("CAS-001", "p_venta", 150, "almacen"),
              lambda: inv.eliminar_producto("CAS-001", "almacen"),
              lambda: inv.registrar_compra("CAS-001", 1, 10, "almacen"),
              lambda: usr.crear_usuario("otro", "abcd", "administrador", "almacen"),
              lambda: exp.exportar("auditoria", "csv", "encargado", "almacen")):
        try:
            f()
        except ErrorNegocio:
            errores += 1
    return errores
caso("CP-17", "Inválido", "Encargado intenta agregar/modificar/eliminar/comprar/crear usuario/exportar auditoría",
     "Las 6 acciones se rechazan en la capa de negocio", _encargado_intenta, [],
     lambda r, o: (r == 6 and n_prod() == 50, f"{r} de 6 acciones rechazadas"))

caso("CP-18", "Normal", "El hash de la clave no es texto plano y usa sal", "Dos hashes distintos de la misma clave",
     lambda: (usr.hash_clave("clave"), usr.hash_clave("clave")), [],
     lambda r, o: (r[0] != r[1] and "clave" not in r[0] and usr.verificar_clave("clave", r[0]) and not usr.verificar_clave("otra", r[0]),
                   "Hash PBKDF2 con sal verificado"))

# ---------------------------------------------------------------- CRUD con auditoría
caso("CP-19", "Normal", "Agregar producto válido", "Se inserta y queda auditado",
     mn.agregar_producto_ui, ["TST-001", "Producto de prueba", "Accesorios", "Genérico", "Universal", "1", "10", "20", "15", "7", "z9", "Prov"],
     lambda r, o: (r is True and n_prod() == 51 and inv.obtener("tst-001")["ubicacion"] == "Z9", "51 productos; ubicación en mayúsculas"), "admin")

caso("CP-20", "Normal", "Modificar precio de venta de TST-001 a 25", "P.venta = 25",
     mn.modificar_producto_ui, ["TST-001", "1", "25"], lambda r, o: (r is True and inv.obtener("TST-001")["p_venta"] == 25.0, "P.venta = 25.00"), "admin")

caso("CP-21", "Inválido", "Precio de venta menor al precio para mecánicos (15)", "Rechaza el cambio",
     mn.modificar_producto_ui, ["TST-001", "1", "12"], lambda r, o: (r is False and inv.obtener("TST-001")["p_venta"] == 25.0, "Rechazado; sigue en 25.00"), "admin")

caso("CP-22", "Normal", "Registrar compra: +3 unidades a S/ 11", "Stock 7 → 10 y costo 11",
     mn.registrar_compra_ui, ["TST-001", "3", "11"],
     lambda r, o: (r is True and stock_de("TST-001") == 10 and repo.obtener_producto("TST-001")["p_compra"] == 11.0 and len(repo.listar_compras()) == 1,
                   "Stock 10, costo 11.00, compra registrada"), "admin")

caso("CP-23", "Normal", "Buscar por código y por texto", "Dos búsquedas auditadas",
     mn.buscar_ui, ["1", "tst-001"], lambda r, o: ("TST-001" in o, "Producto encontrado"), "admin", "administrador")
ejecutar(mn.buscar_ui, ["2", "pulsar"], "admin", "administrador")

r1, o1 = ejecutar(mn.eliminar_producto_ui, ["TST-001", "n"], "admin")
ok1 = r1 is False and n_prod() == 51
r2, o2 = ejecutar(mn.eliminar_producto_ui, ["TST-001", "s"], "admin")
ok2 = r2 is True and n_prod() == 50
resultados.append({"id": "CP-24", "tipo": "Límite", "entrada": "Eliminar producto: responde 'n' y luego 's'",
                   "esperado": "Primero cancela, luego elimina", "obtenido": f"cancelado={ok1}, eliminado={ok2}",
                   "estado": "Pasó" if ok1 and ok2 else "Falló"})
print("CP-24", "Pasó" if ok1 and ok2 else "FALLÓ")

caso("CP-25", "Normal", "Eliminar usuario (no puede eliminarse a sí mismo ni al único admin)", "Elimina vendedor1; rechaza admin",
     lambda: (ejecutar(mn.eliminar_usuario_ui, ["vendedor1", "s"], "admin")[0], ejecutar(mn.eliminar_usuario_ui, ["admin", "s"], "admin")[0]), [],
     lambda r, o: (r == (True, False) and usr.iniciar_sesion("vendedor1", "abcd1") is None, "vendedor1 eliminado; admin protegido"))

# ---------------------------------------------------------------- auditoría
def _verifica_auditoria():
    todas = aud.listar(limite=None)
    acciones = {r["accion"] for r in todas}
    usuarios_aud = {r["usuario"] for r in todas}
    return acciones, usuarios_aud, todas
caso("CP-26", "Normal", "El historial registra Insertar, Modificar, Eliminar, Buscar y Sesión con usuario y fecha/hora", "Todas las acciones presentes",
     _verifica_auditoria, [],
     lambda r, o: ({"Insertar", "Modificar", "Eliminar", "Buscar", "Sesión"} <= r[0] and "admin" in r[1]
                   and all(len(x["fecha_hora"]) == 19 for x in r[2]), f"Acciones: {sorted(r[0])}; {len(r[2])} registros"))


def _auditoria_inmutable():
    n = 0
    for sql in ("UPDATE auditoria SET usuario = 'x'", "DELETE FROM auditoria"):
        try:
            with bd.transaccion() as con:
                con.execute(sql)
        except bd.ErrorIntegridad:
            n += 1
    return n
caso("CP-27", "Inválido", "Intentar modificar o borrar el historial con SQL", "Ambos intentos bloqueados",
     _auditoria_inmutable, [], lambda r, o: (r == 2, f"{r} de 2 intentos bloqueados"))

caso("CP-28", "Normal", "Pantalla de auditoría filtrada por acción 'Eliminar'", "Solo muestra eliminaciones",
     mn.auditoria_ui, ["3"], lambda r, o: (len(r) >= 2 and all(x["accion"] == "Eliminar" for x in r), f"{len(r)} registros 'Eliminar'"))

# ---------------------------------------------------------------- exportación
def _exportar_todo():
    out = {}
    for fmt in exp.FORMATOS:
        ruta, n = exp.exportar("productos", fmt, "administrador", "admin")
        out[fmt] = (ruta, n)
    return out
caso("CP-29", "Normal", "Exportar productos a CSV, JSON, TXT, BIN y PDF", "5 archivos creados con 50 registros",
     _exportar_todo, [], lambda r, o: (len(r) == 5 and all(os.path.getsize(v[0]) > 0 and v[1] == 50 for v in r.values()),
                                       "Archivos: " + ", ".join(os.path.basename(v[0]) for v in r.values())))
carpeta = exp.EXPORT_DIR


def _contenido(fmt):
    ruta = next(os.path.join(carpeta, f) for f in sorted(os.listdir(carpeta)) if f.startswith("productos_") and f.endswith("." + fmt))
    return ruta
def _verifica_formatos():
    csv_t = open(_contenido("csv"), encoding="utf-8-sig").read().splitlines()
    js = json.load(open(_contenido("json"), encoding="utf-8"))
    txt = open(_contenido("txt"), encoding="utf-8").read()
    bn = exp.leer_bin(_contenido("bin"))
    pdf = open(_contenido("pdf"), "rb").read()
    return csv_t, js, txt, bn, pdf
caso("CP-30", "Normal", "Leer de vuelta cada archivo exportado", "Contenido íntegro y estructura válida",
     _verifica_formatos, [],
     lambda r, o: (len(r[0]) == 51 and r[0][0].startswith("codigo,nombre") and len(r[1]["registros"]) == 50
                   and "PULSARMANIA" in r[2] and r[3]["registros"] == r[1]["registros"] and r[3]["dataset"] == "productos"
                   and r[4].startswith(b"%PDF-1.4") and r[4].rstrip().endswith(b"%%EOF") and b"/Count 2" in r[4],
                   "CSV 51 líneas, JSON y BIN iguales (50 registros), PDF de 2 páginas"))


def _pdf_valido():
    import subprocess
    ruta = _contenido("pdf")
    txt = subprocess.run(["pdftotext", "-layout", ruta, "-"], capture_output=True, text=True).stdout
    return txt
caso("CP-31", "Normal", "El PDF se abre con un lector externo (pdftotext)", "Texto legible con tildes",
     _pdf_valido, [], lambda r, o: ("CAS-001" in r and "Pagina 2 de 2" in r and "Protección" in r, "pdftotext leyó el PDF correctamente"))

def _rol_encargado():
    ruta, n = exp.exportar("productos", "csv", "encargado", "almacen")
    cab = open(ruta, encoding="utf-8-sig").readline()
    return cab, [k for k, _ in exp.datasets_disponibles("encargado")]
caso("CP-32", "Normal", "Encargado exporta productos", "Sin precio de compra ni proveedor; sin acceso a auditoría",
     _rol_encargado, [], lambda r, o: ("p_compra" not in r[0] and "proveedor" not in r[0] and "auditoria" not in r[1], "Columnas sensibles ocultas"))


def _csv_inyeccion():
    with bd.transaccion() as con:
        con.execute("INSERT INTO fiados (venta_id, cliente, telefono, monto, fecha, estado) SELECT id, '=HYPERLINK(1)', telefono, 1, fecha, 'pagado' FROM ventas WHERE id NOT IN (SELECT venta_id FROM fiados) LIMIT 1")
    ruta, _ = exp.exportar("fiados", "csv", "administrador", "admin")
    return open(ruta, encoding="utf-8-sig").read()
caso("CP-33", "Inválido", "Cliente con texto que empieza con '=' exportado a CSV", "Se neutraliza para Excel",
     _csv_inyeccion, [], lambda r, o: ("'=HYPERLINK" in r, "Celda precedida por apóstrofe"))

errores = 0
for args in (("compras_x", "csv"), ("productos", "xlsx")):
    try:
        exp.exportar(args[0], args[1], "administrador", "admin")
    except ErrorNegocio:
        errores += 1
with bd.transaccion() as con:
    con.execute("DELETE FROM compras")
try:
    exp.exportar("compras", "csv", "administrador", "admin")
except ErrorNegocio:
    errores += 1
resultados.append({"id": "CP-34", "tipo": "Inválido", "entrada": "Dataset inexistente, formato inválido y dataset vacío",
                   "esperado": "Rechaza las 3", "obtenido": f"{errores} de 3 rechazadas", "estado": "Pasó" if errores == 3 else "Falló"})
print("CP-34", "Pasó" if errores == 3 else "FALLÓ", f"- {errores} de 3 rechazadas")

# ---------------------------------------------------------------- límites de boleta
def _tope_boleta():
    items = []
    prod = dict(inv.obtener("CAS-001"), stock=10000.0, p_venta=50000.0)
    ve.agregar_item(items, prod, 10, 1)                 # 500,000 exactos: permitido
    try:
        ve.agregar_item(items, prod, 1, 1)
    except ErrorNegocio as e:
        return str(e)
    return None
caso("CP-35", "Límite", "Boleta que supera el total máximo (S/ 500,000)", "Rechaza la línea que lo supera",
     _tope_boleta, [], lambda r, o: (r is not None and "500,000.00" in r, r))

# ---------------------------------------------------------------- migración desde el prototipo
def _migracion_usuarios():
    antes = bd.DATA_DIR
    nuevo = tempfile.mkdtemp()
    bd.DATA_DIR = nuevo
    try:
        shutil.copy(os.path.join(RAIZ_DATOS, "Usuarios.txt"), nuevo)
        with open(os.path.join(nuevo, "Productos.txt"), "w", encoding="utf-8") as f:
            f.write("OK-1|Prod|Cat|Marca|Moto|unidad|10|20|15|5|2|A1|Prov\n")
            f.write("MAL-1|x|c|m|mo|unidad|inf|10|10|nan|2|A1|p\n")
            f.write("MAL-2|x|c|m|mo|unidad|10|10|10|-5|2|A1|p\n")
            f.write("MAL-3|incompleta|c\n")
            f.write("MAL-4|x|c|m|mo|unidad|10|10|50|5|2|A1|p\n")      # mecánico > venta
        bd.inicializar()
        resumen = migracion.importar_txt_si_corresponde()
        leg = repo.obtener_usuario("1212")
        return resumen, leg["clave_hash"][:7], n_prod()
    finally:
        bd.DATA_DIR = antes
caso("CP-36", "Inválido", "Importar .txt con líneas dañadas (inf, nan, negativos, incompletas) y usuario del prototipo", "Importa solo lo válido",
     _migracion_usuarios, [], lambda r, o: (r[0]["productos"] == 1 and r[0]["omitidas"] == 4 and r[0]["usuarios"] == 1 and r[2] == 1,
                                            f"{r[0]['productos']} importado, {r[0]['omitidas']} omitidas, usuario legado importado"))

# usuario legado: la clave original (SHA-256 simple) sigue funcionando y se actualiza a PBKDF2
def _legado():
    import hashlib
    with bd.transaccion() as con:
        con.execute("INSERT INTO usuarios VALUES ('viejo', ?, 'encargado')", (hashlib.sha256(b"claveVieja").hexdigest(),))
    s = usr.iniciar_sesion("viejo", "claveVieja")
    return s, repo.obtener_usuario("viejo")["clave_hash"].startswith("pbkdf2$")
caso("CP-37", "Normal", "Usuario del prototipo (hash SHA-256) inicia sesión", "Entra y su hash se actualiza a PBKDF2",
     _legado, [], lambda r, o: (r[0] == ("viejo", "encargado") and r[1], "Login legado OK; hash actualizado"))

# ---------------------------------------------------------------- arranque completo
caso("CP-38", "Normal", "Flujo completo por menús: login, ver inventario, exportar CSV, cerrar sesión, salir",
     "Todo sin errores técnicos", principal.main,
     ["1", "admin", "pulsar2016", "1", "1", "7", "1", "1", "0", "0"],
     lambda r, o: ("Inicio de sesión exitoso" in o and "Exportados 50 registro(s)" in o and "Saliendo del sistema" in o, "Menús, exportación y salida correctos"))

fallos = [r for r in resultados if r["estado"] != "Pasó"]
print()
print(f"{len(resultados) - len(fallos)} de {len(resultados)} casos pasaron")
json.dump(resultados, open(os.path.join(tmp, "resultados.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
shutil.rmtree(tmp, ignore_errors=True)
sys.exit(1 if fallos else 0)
