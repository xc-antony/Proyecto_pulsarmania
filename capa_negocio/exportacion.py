"""Exportación de datos a CSV, JSON, TXT, BIN y PDF (solo biblioteca estándar de Python)."""
import csv
import io
import json
import os
import zlib
from datetime import datetime

from capa_datos import base_datos as bd
from capa_datos import repositorio as repo
from . import auditoria
from .reglas import ErrorNegocio

EXPORT_DIR = os.path.join(bd.RAIZ, "exportaciones")
FORMATOS = ("csv", "json", "txt", "bin", "pdf")
MAGIC_BIN = b"PMBIN1\n"          # cabecera del formato binario propio (JSON comprimido con zlib)

DATASETS = {
    "productos": "Productos (inventario)",
    "ventas": "Ventas (boletas)",
    "fiados": "Fiados (deudas)",
    "compras": "Compras a proveedores",
    "auditoria": "Auditoría (historial de cambios)",
}
SOLO_ADMIN = ("compras", "auditoria")


def datasets_disponibles(rol):
    return [(k, v) for k, v in DATASETS.items() if rol == "administrador" or k not in SOLO_ADMIN]


def obtener_dataset(nombre, rol):
    """Devuelve (columnas, filas). El encargado no recibe costos ni proveedores."""
    if nombre not in DATASETS or (nombre in SOLO_ADMIN and rol != "administrador"):
        raise ErrorNegocio("No tiene permiso para exportar esos datos")
    if nombre == "productos":
        cols = ["codigo", "nombre", "categoria", "marca", "moto", "unidad", "p_venta", "p_mec", "stock",
                "stock_min", "ubicacion"]
        if rol == "administrador":
            cols += ["p_compra", "proveedor"]
        datos = repo.listar_productos()
    elif nombre == "ventas":
        cols = ["id", "fecha", "cliente", "telefono", "correo", "tipo", "detalle", "subtotal",
                "descuento_pct", "total", "medio", "usuario"]
        datos = repo.listar_ventas()
    elif nombre == "fiados":
        cols = ["venta_id", "cliente", "telefono", "monto", "fecha", "estado"]
        datos = repo.listar_fiados()
    elif nombre == "compras":
        cols = ["id", "fecha", "codigo", "cantidad", "costo", "proveedor", "usuario"]
        datos = repo.listar_compras()
    else:
        cols = ["usuario", "accion", "fecha_hora", "entidad", "detalle"]
        datos = repo.listar_auditoria()
        datos.reverse()                      # cronológico (la consulta devuelve lo más reciente primero)
    return cols, [[d[c] for c in cols] for d in datos]


# ------------------------------------------------------------------ escritores
def _celda_segura(v):
    """Evita 'inyección de fórmulas' al abrir el CSV en Excel (texto que empieza con = + - @)."""
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@"):
        return "'" + v
    return v


def _a_csv(dataset, titulo, cols, filas):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow(cols)
    for f in filas:
        w.writerow([_celda_segura(v) for v in f])
    return buf.getvalue().encode("utf-8-sig")          # BOM: Excel muestra bien las tildes


def _carga(dataset, titulo, cols, filas):
    return {"sistema": "Pulsarmania Cajamarca", "dataset": dataset, "titulo": titulo,
            "generado": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "columnas": cols,
            "registros": [dict(zip(cols, f)) for f in filas]}


def _a_json(dataset, titulo, cols, filas):
    return json.dumps(_carga(dataset, titulo, cols, filas), ensure_ascii=False, indent=2).encode("utf-8")


def _a_txt(dataset, titulo, cols, filas):
    celdas = [[("" if v is None else f"{v:g}" if isinstance(v, float) else str(v)) for v in f] for f in filas]
    anchos = [max([len(c)] + [len(f[i]) for f in celdas]) for i, c in enumerate(cols)]
    linea = lambda vals: " | ".join(v.ljust(a) for v, a in zip(vals, anchos)).rstrip()
    sal = [f"PULSARMANIA CAJAMARCA - {titulo}", f"Generado: {datetime.now():%Y-%m-%d %H:%M:%S}",
           f"Registros: {len(filas)}", "", linea([c.upper() for c in cols]), "-+-".join("-" * a for a in anchos)]
    sal += [linea(f) for f in celdas]
    return ("\n".join(sal) + "\n").encode("utf-8")


def _a_bin(dataset, titulo, cols, filas):
    crudo = json.dumps(_carga(dataset, titulo, cols, filas), ensure_ascii=False).encode("utf-8")
    return MAGIC_BIN + zlib.compress(crudo, 9)


def leer_bin(ruta):
    """Lee un archivo .bin exportado y devuelve su contenido (dict)."""
    with open(ruta, "rb") as f:
        datos = f.read()
    if not datos.startswith(MAGIC_BIN):
        raise ErrorNegocio("El archivo no es un .bin de Pulsarmania")
    try:
        return json.loads(zlib.decompress(datos[len(MAGIC_BIN):]).decode("utf-8"))
    except (zlib.error, ValueError):
        raise ErrorNegocio("El archivo .bin está dañado")


# ---- PDF mínimo escrito a mano (A4 horizontal, fuente Courier para alinear columnas)
_ANCHO_PAG, _ALTO_PAG, _MARGEN = 842, 595, 30
_TAM, _INTERLINEADO = 8, 10
_CHARS_LINEA = int((_ANCHO_PAG - 2 * _MARGEN) / (0.6 * _TAM))      # 162 caracteres por línea
_LINEAS_PAG = int((_ALTO_PAG - 2 * _MARGEN - 40) / _INTERLINEADO)


def _limpio(t):
    return "".join(c if ord(c) >= 32 and ord(c) != 127 else " " for c in str(t))


def _esc(t):
    return t.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _a_pdf(dataset, titulo, cols, filas):
    celdas = [[_limpio("" if v is None else f"{v:g}" if isinstance(v, float) else v) for v in f] for f in filas]
    anchos = [max([len(c)] + [len(f[i]) for f in celdas]) for i, c in enumerate(cols)]
    while sum(anchos) + 2 * (len(cols) - 1) > _CHARS_LINEA:        # reduce la columna más ancha
        i = anchos.index(max(anchos))
        if anchos[i] <= 6:
            break
        anchos[i] -= 1

    def fila(vals):
        return "  ".join((v if len(v) <= a else v[:max(a - 2, 1)] + "..").ljust(a) for v, a in zip(vals, anchos))

    cab, sep = fila([c.upper() for c in cols]), "-" * min(_CHARS_LINEA, sum(anchos) + 2 * (len(cols) - 1))
    por_pag = _LINEAS_PAG - 2
    bloques = [celdas[i:i + por_pag] for i in range(0, len(celdas), por_pag)] or [[]]
    paginas = []
    for n, bloque in enumerate(bloques, 1):
        lineas = [cab, sep] + [fila(f) for f in bloque]
        flujo = [f"BT /F2 12 Tf {_MARGEN} {_ALTO_PAG - _MARGEN} Td ({_esc('PULSARMANIA CAJAMARCA - ' + titulo)}) Tj ET",
                 f"BT /F1 8 Tf {_MARGEN} {_ALTO_PAG - _MARGEN - 14} Td "
                 f"({_esc(f'Generado: {datetime.now():%Y-%m-%d %H:%M}   Registros: {len(filas)}   Pagina {n} de {len(bloques)}')}) Tj ET",
                 f"BT /F1 {_TAM} Tf {_INTERLINEADO} TL {_MARGEN} {_ALTO_PAG - _MARGEN - 38} Td"]
        flujo += [f"({_esc(l)}) Tj T*" for l in lineas]
        flujo.append("ET")
        paginas.append("\n".join(flujo).encode("latin-1", "replace"))
    objs = {1: b"<< /Type /Catalog /Pages 2 0 R >>",
            3: b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding >>",
            4: b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier-Bold /Encoding /WinAnsiEncoding >>"}
    kids = " ".join(f"{5 + 2 * i} 0 R" for i in range(len(paginas)))
    objs[2] = f"<< /Type /Pages /Kids [{kids}] /Count {len(paginas)} >>".encode()
    for i, flujo in enumerate(paginas):
        objs[5 + 2 * i] = (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {_ANCHO_PAG} {_ALTO_PAG}] "
                           f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {6 + 2 * i} 0 R >>").encode()
        objs[6 + 2 * i] = b"<< /Length %d >>\nstream\n" % len(flujo) + flujo + b"\nendstream"
    sal = bytearray(b"%PDF-1.4\n")
    offsets = {}
    for num in sorted(objs):
        offsets[num] = len(sal)
        sal += f"{num} 0 obj\n".encode() + objs[num] + b"\nendobj\n"
    xref = len(sal)
    sal += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    for num in sorted(objs):
        sal += f"{offsets[num]:010d} 00000 n \n".encode()
    sal += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(sal)


ESCRITORES = {"csv": _a_csv, "json": _a_json, "txt": _a_txt, "bin": _a_bin, "pdf": _a_pdf}


def _ruta_libre(directorio, base, ext):
    ruta, n = os.path.join(directorio, f"{base}.{ext}"), 1
    while os.path.exists(ruta):
        n += 1
        ruta = os.path.join(directorio, f"{base}_{n}.{ext}")
    return ruta


def exportar(dataset, formato, rol, usuario, directorio=None):
    """Genera el archivo en la carpeta 'exportaciones' y devuelve (ruta, cantidad_de_registros)."""
    if formato not in FORMATOS:
        raise ErrorNegocio("Formato de exportación no válido")
    cols, filas = obtener_dataset(dataset, rol)
    if not filas:
        raise ErrorNegocio("No hay datos para exportar")
    contenido = ESCRITORES[formato](dataset, DATASETS[dataset], cols, filas)
    directorio = directorio or EXPORT_DIR
    try:
        os.makedirs(directorio, exist_ok=True)
        ruta = _ruta_libre(directorio, f"{dataset}_{datetime.now():%Y%m%d_%H%M%S}", formato)
        temporal = ruta + ".tmp"                          # escritura segura: temporal y luego reemplazo
        with open(temporal, "wb") as f:
            f.write(contenido)
        os.replace(temporal, ruta)
    except OSError as e:
        raise ErrorNegocio(f"No se pudo escribir el archivo ({e.strerror or e})")
    auditoria.registrar(usuario, "Exportar", dataset, f"{len(filas)} registro(s) a {formato.upper()}: {os.path.basename(ruta)}")
    return ruta, len(filas)
