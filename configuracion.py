"""Constantes y límites compartidos por todas las capas (solo datos, sin lógica)."""

# --- Límites de datos (se validan en la interfaz, en la lógica de negocio y en la base de datos) ---
DESCUENTO_MAXIMO = 25            # % máximo autorizado por el dueño
PRECIO_MAXIMO = 50000.00         # S/ máximo para cualquier precio o costo
CANTIDAD_MAXIMA = 10000          # máximo por stock, compra o venta (unidades o litros)
STOCK_MINIMO_DEFECTO = 2         # umbral de reposición de un producto nuevo
STOCK_MINIMO_MAXIMO = 1000
LONG_TEXTO = 60                  # nombre, categoría, marca, moto, proveedor, cliente
LONG_CODIGO = 15
LONG_UBICACION = 20
LONG_USUARIO = 30
CLAVE_MIN, CLAVE_MAX = 4, 64
MAX_ITEMS_BOLETA = 50            # líneas máximas por boleta
TOTAL_MAXIMO_BOLETA = 500000.00  # S/ máximo por boleta
MAX_INTENTOS_LOGIN = 3
FILAS_AUDITORIA_PANTALLA = 40

# --- Catálogos ---
UNIDADES = ("unidad", "par", "juego", "litro")
ROLES = ("administrador", "encargado")
ACCIONES = ("Insertar", "Modificar", "Eliminar", "Buscar", "Sesión", "Exportar")
MEDIOS_PAGO = ("Efectivo", "Yape/Plin", "Tarjeta", "Transferencia", "Crédito (fiado)")
PALABRAS_RESERVADAS = {"FIN"}    # no se pueden usar como código de producto
