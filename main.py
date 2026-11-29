"""Pulsarmania Cajamarca - Sistema de ventas e inventario (consola).

Flujo: Base de datos (SQLite)  ->  Aplicación (autenticación, 3 capas, auditoría)  ->  Exportación.
Ejecutar:  python main.py"""
from capa_datos import base_datos as bd
from capa_negocio import migracion
from capa_presentacion import menus


def main():
    """Ctrl+C / Ctrl+D cierran el programa sin mostrar un error técnico."""
    try:
        bd.inicializar()
        resumen = migracion.importar_txt_si_corresponde()
        if resumen:
            print(f"Datos del prototipo importados a la base de datos: {resumen['productos']} producto(s), "
                  f"{resumen['usuarios']} usuario(s), {resumen['omitidas']} línea(s) omitida(s).")
        menus.ejecutar()
    except (KeyboardInterrupt, EOFError):
        print("\nEntrada cancelada. Saliendo del sistema...")
    except bd.ErrorBD as e:
        print(f"\nError de base de datos: {e}. Verifique la carpeta 'datos' y los permisos.")


if __name__ == "__main__":
    main()
