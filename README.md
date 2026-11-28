# Pulsarmania Cajamarca - Sistema de ventas e inventario

Proyecto final de Fundamentos de Programación (CIIN1205P). Python 3.10+ **sin librerías externas**.
Sigue el flujo del diagrama `docs/Flujo_proyecto_final.png`: **Base de datos → Aplicación → Exportación**.

## Ejecutar
    python main.py                    # sistema
    python pruebas.py                 # 40 casos funcionales
    python pruebas_validaciones.py    # ~165 comprobaciones de robustez

Primer arranque: si existen `datos/Productos.txt` y `datos/Usuarios.txt` del prototipo, se **importan una sola vez**
a la base de datos (las líneas dañadas se omiten y se avisa). Si no hay usuarios, el menú inicial permite crear el
primer administrador. Los usuarios del prototipo (hash SHA-256) siguen funcionando y se actualizan a PBKDF2 al iniciar sesión.

## Cómo cumple el diagrama
| Parte del diagrama | Dónde está |
|---|---|
| **Base de datos** (SQL Server, MySQL, PostgreSQL, SQLite) | **SQLite** (`datos/pulsarmania.db`), incluida en Python. Tablas con claves, `CHECK` de límites y claves foráneas: `capa_datos/base_datos.py`. Solo `capa_datos/` conoce SQL, así que cambiar de motor solo afecta esa capa. |
| **Autenticación** (usuario / contraseña / iniciar sesión) | `capa_negocio/usuarios.py`: contraseña con PBKDF2-SHA256 + sal, 3 intentos, roles *administrador* y *encargado*, permisos verificados también en la capa de negocio. |
| **Arquitectura** (MVC ó 3 capas) | **3 capas**: `capa_presentacion/` (menús, validación de teclado) → `capa_negocio/` (reglas) → `capa_datos/` (SQL). Las capas solo se llaman hacia abajo. |
| **Auditoría** (usuario, acción, fecha y hora) | Tabla `auditoria`: **Insertar, Modificar, Eliminar, Buscar** (+ Sesión y Exportar). Se guarda en la *misma transacción* que el cambio y la BD impide modificarla o borrarla (triggers). Menú 14. |
| **Control de versiones** (Git / GitHub) | Repositorio Git con etiquetas `v1.0` (prototipo .txt), `v1.1` (SQLite + 3 capas + auditoría + exportación), `v1.2` (pruebas y documentación). Ver abajo cómo subirlo a GitHub. |
| **Exportación** (CSV, JSON, TXT, BIN, PDF) | `capa_negocio/exportacion.py`, menú 7. Salen en `exportaciones/`. El BIN es un formato propio (JSON comprimido con zlib) con `leer_bin()`; el PDF se genera sin librerías. |

## Estructura
    main.py                      arranque
    configuracion.py             límites y catálogos (un solo lugar)
    capa_presentacion/           menus.py · validaciones.py · vistas.py
    capa_negocio/                reglas.py · usuarios.py · inventario.py · ventas.py
                                 auditoria.py · exportacion.py · migracion.py
    capa_datos/                  base_datos.py (esquema, transacciones) · repositorio.py (SQL)
    datos/                       pulsarmania.db (se crea sola) + .txt del prototipo
    docs/                        diagrama del proyecto

## Validaciones y límites (`configuracion.py`)
Ningún campo de texto, código, número, usuario o contraseña acepta **vacíos**. Se rechazan `inf`, `nan`, notación
científica, dígitos no ASCII, `|` y caracteres de control. Los topes se validan en la pantalla, en la capa de negocio
y otra vez en la base de datos (`CHECK`), así que ninguna capa depende de las otras.

| Dato | Límite |
|---|---|
| Precios y costos | S/ 0.01 a 50,000.00 (coherencia: compra ≤ mecánico ≤ venta) |
| Stock, compra, venta por línea | 0 a 10,000 (unidad/par/juego enteros; litros con 2 decimales) |
| Total de una boleta | S/ 500,000.00, máximo 50 productos |
| Descuento | 0 a 25 % |
| Textos / código / ubicación / usuario | 60 / 15 (letras, números, `- _ .`) / 20 / 30 caracteres |
| Contraseña | 4 a 64 caracteres, se escribe oculta y se confirma al crearla |
| Stock mínimo | 0 a 1,000 |

## Roles
- **Administrador**: todo (agregar, modificar, eliminar productos, compras, usuarios, auditoría).
- **Encargado**: inventario, ventas, fiados, reportes y exportar (sin costos ni proveedores).

## Subir a GitHub
    git remote add origin https://github.com/<usuario>/pulsarmania.git
    git push -u origin main --tags
