"""
main.py — Punto de entrada del Directorio Telefónico MLF.

Funciones:
  1. Crear la única instancia de QApplication.
  2. Configurar app.setQuitOnLastWindowClosed(False) → la app NO termina al cerrar
     la ventana; solo termina cuando QApplication.quit() es llamado explícitamente.
  3. Leer config.ini y establecer la conexión a la BD.
  4. Crear la ventana principal sin mostrarla (arranca oculta en la bandeja).
  5. Iniciar el loop de eventos de Qt.
"""

import sys
import os

from PyQt6.QtWidgets import QApplication, QMessageBox

# Asegura que los imports relativos funcionen aunque se ejecute desde cualquier directorio
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PyQt6.QtGui import QIcon
from db import load_config
from db.factory import get_repository
from ui.main_window import MainWindow

_BASE = os.path.dirname(os.path.abspath(__file__))
_ICO  = os.path.join(_BASE, "assets", "rosamlf.ico")
_PNG  = os.path.join(_BASE, "assets", "rosamlf.png")

def main():
    # ── 1. QApplication: debe existir UNA sola instancia en todo el proceso ──
    app = QApplication.instance() or QApplication(sys.argv)

    # ── 2. CRÍTICO: evita que la app se cierre al ocultar la ventana ─────────
    # Sin esta línea, hide() en closeEvent() cerraría el proceso.
    app.setQuitOnLastWindowClosed(False)

    # Icono en la barra de tareas de Windows
    for _path in (_ICO, _PNG):
        if os.path.exists(_path):
            app.setWindowIcon(QIcon(_path))
            break

    # ── 3. Carga configuración de BD ──────────────────────────────────────────
    config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.ini")

    if not os.path.exists(config_path):
        # Primera ejecución sin config.ini → avisa al usuario y ofrece continuar
        QMessageBox.warning(
            None,
            "Configuración no encontrada",
            f"No se encontró el archivo config.ini en:\n{config_path}\n\n"
            "La aplicación se iniciará sin conexión a la base de datos.\n"
            "Crea el archivo config.ini con las credenciales de la BD.",
        )
        repo = None
    else:
        try:
            config = load_config(config_path)
            repo = get_repository(config)
        except Exception as exc:
            # Error de conexión: la app inicia de todos modos pero sin BD
            QMessageBox.critical(
                None,
                "Error de conexión",
                f"No se pudo conectar a la base de datos:\n\n{exc}\n\n"
                "La aplicación se iniciará en modo sin conexión.",
            )
            repo = None

    # ── 4. Crea la ventana principal (NO se llama .show() → arranca en bandeja) ──
    window = MainWindow(repo)

    # ── 5. Inicia el loop de eventos de Qt ───────────────────────────────────
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
