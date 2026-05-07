"""
ui/main_window.py — Ventana principal del Directorio Telefónico MLF.

Funciones de este módulo:
  1. Registrar la fuente Raveo SemiBold en el sistema de fuentes de Qt.
  2. Cargar la interfaz desde el archivo .ui (Qt Designer).
  3. Reasignar por código todos los recursos (logo, ícono SVG, fuente)
     que el .ui referenciaba con rutas absolutas locales.
  4. Configurar la tabla de resultados con anchos fijos por columna.
  5. Implementar búsqueda reactiva con debounce (QTimer) + hilo secundario (SearchWorker).
  6. Gestionar el ícono en la bandeja del sistema (QSystemTrayIcon).
  7. Controlar el ciclo de vida de la ventana (X → ocultar, no cerrar).
"""

import os

from PyQt6.QtWidgets import (
    QMainWindow, QSystemTrayIcon, QMenu, QApplication,
    QTableWidgetItem, QHeaderView, QStyle,
)
from PyQt6.QtCore import Qt, QTimer, QSize, pyqtSlot
from PyQt6.QtGui import QIcon, QPixmap, QFontDatabase, QFont
from PyQt6 import uic

from search.worker import SearchWorker


# Rutas absolutas a los recursos del proyecto.
_HERE    = os.path.dirname(os.path.abspath(__file__))  # carpeta ui/
_ASSETS  = os.path.join(_HERE, "..", "assets")          # carpeta assets/

_UI_FILE      = os.path.join(_HERE,   "ventana_de_busqueda_1.ui")
_ICON_ICO     = os.path.join(_ASSETS, "rosamlf.ico")
_ICON_PNG     = os.path.join(_ASSETS, "rosamlf.png")
_LOGO_PNG     = os.path.join(_ASSETS, "mlf_logo.png")
_SVG_BORRADOR = os.path.join(_ASSETS, "borrador.png")
_FONT_RAVEO   = os.path.join(_ASSETS, "Raveo SemiBold.ttf")

# ---------------------------------------------------------------------------
# Anchos fijos de columna en pixeles.
# Para ajustarlos, modifica estos valores y reinicia la app.
# ---------------------------------------------------------------------------
COLUMN_WIDTHS = {
    0: 500,   # Personal
    1: 200,   # Unidad / Departamento
    2: 100,   # Extension
}


# ---------------------------------------------------------------------------
# Funciones auxiliares de recursos
# ---------------------------------------------------------------------------

def _load_font() -> str | None:
    """
    Registra Raveo SemiBold.ttf en el catalogo interno de Qt y devuelve su nombre
    de familia. Funciona aunque la fuente NO este instalada en el sistema
    operativo; Qt la carga en memoria para uso exclusivo de la app.
    Devuelve None si el archivo no existe o no puede leerse.
    """
    if not os.path.exists(_FONT_RAVEO):
        return None
    font_id = QFontDatabase.addApplicationFont(_FONT_RAVEO)
    if font_id == -1:
        return None
    families = QFontDatabase.applicationFontFamilies(font_id)
    return families[0] if families else None


def _icon_from_svg(svg_path: str, size: int = 25) -> QIcon:
    """
    Renderiza un PNG como QIcon escalado a size x size px.
    Devuelve un QIcon vacio si el archivo no existe o esta corrupto.
    """
    pixmap = QPixmap(svg_path)
    if pixmap.isNull():
        return QIcon()
    scaled = pixmap.scaled(
        size, size,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    return QIcon(scaled)


# ---------------------------------------------------------------------------
# Ventana principal
# ---------------------------------------------------------------------------

class MainWindow(QMainWindow):
    """Ventana principal del directorio telefonico MLF."""

    def __init__(self, repo):
        super().__init__()
        self.repo    = repo   # repositorio de BD; None si no hay conexion
        self._worker = None   # SearchWorker activo (para cancelacion limpia)

        # 1. Registra la fuente ANTES de cargar el .ui
        # Si se registra despues, los widgets ya habran sido instanciados con
        # el fallback del sistema y no aplicaran Raveo SemiBold.
        self._font_family = _load_font()

        # 2. Carga la interfaz desde el archivo .ui
        # uic.loadUi inyecta todos los widgets como atributos de self
        # Las rutas de recursos del .ui son ignoradas por Qt; se reasignan en los pasos siguientes.
        uic.loadUi(_UI_FILE, self)

        # 3. Recursos visuales
        self._setup_window_icon()   # icono de la barra de titulo
        self._setup_logo()          # logo MLF superior izquierdo
        self._setup_btn_limpiar()   # icono SVG del boton borrador
        self._apply_font()          # fuente Raveo SemiBold a todos los widgets

        # 4. Logica funcional
        self._setup_table()
        self._setup_search()
        self._setup_tray()

    # =========================================================================
    # Recursos visuales
    # =========================================================================

    def _setup_window_icon(self):
        """Asigna el icono a la barra de titulo de la ventana."""
        for path in (_ICON_ICO, _ICON_PNG):
            if os.path.exists(path):
                self.setWindowIcon(QIcon(path))
                break

    def _setup_logo(self):
        """
        Carga mlf_logo.png en el QLabel 'label' (esquina superior izquierda).
        """
        if not os.path.exists(_LOGO_PNG):
            return
        pixmap = QPixmap(_LOGO_PNG)
        if not pixmap.isNull():
            self.label.setPixmap(pixmap)

    def _setup_btn_limpiar(self):
        """
        Asigna el icono SVG al boton borrador (btn_limpiar).
        """
        if os.path.exists(_SVG_BORRADOR):
            self.btn_limpiar.setIcon(_icon_from_svg(_SVG_BORRADOR, 25))
            self.btn_limpiar.setIconSize(QSize(25, 25))

    def _apply_font(self):
        """
        Aplica Raveo Variable a los widgets que la declaran en el .ui.
        """
        if not self._font_family:
            return   # fuente no disponible; se mantiene el fallback del sistema

        # (widget, tamano en pt, negrita)
        widgets_font = [
            (self.txt_buscar,       12, False),   # campo de busqueda
            (self.tabla_resultados, 12, False),   # cuerpo de la tabla
            (self.label_2,          20, False),   # titulo "DIRECTORIO TELEFONICO"
        ]
        for widget, pt, bold in widgets_font:
            font = QFont(self._font_family, pt)
            font.setBold(bold)
            widget.setFont(font)

        # Cabeceras de la tabla en negrita para diferenciarlas del contenido
        header_font = QFont(self._font_family, 12)
        header_font.setBold(True)
        self.tabla_resultados.horizontalHeader().setFont(header_font)

    # =========================================================================
    # Tabla de resultados
    # =========================================================================

    def _setup_table(self):
        """
        Configura QTableWidget con anchos fijos por columna definidos en
        COLUMN_WIDTHS (al inicio del modulo).

        ResizeMode.Fixed impide que el usuario arrastre los bordes de columna.
        Para cambiar los anchos, edita COLUMN_WIDTHS y reinicia la app.
        """
        tabla = self.tabla_resultados

        for col, width in COLUMN_WIDTHS.items():
            # Fixed: Qt respeta exactamente el ancho indicado; el usuario no
            # puede modificarlo arrastrando el separador de la cabecera.
            tabla.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeMode.Fixed)
            tabla.setColumnWidth(col, width)

        # Sin estiramiento automatico: la ultima columna respeta su ancho fijo
        tabla.horizontalHeader().setStretchLastSection(False)

        # Oculta la cabecera vertical (numeros de fila) — mas limpio visualmente
        tabla.verticalHeader().setVisible(False)


        # Seleccion por fila completa para facilitar la lectura 
        tabla.setSelectionBehavior(
            tabla.SelectionBehavior.SelectRows  # type: ignore[attr-defined]
        )

        tabla.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        tabla.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)


    # =========================================================================
    # Busqueda reactiva
    # =========================================================================

    def _setup_search(self):
        """
        La consulta a BD solo se ejecuta cuando el usuario 
        deja de escribir durante 300 ms,
        """
        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(300)
        self._search_timer.timeout.connect(self._run_search)

        # Cada pulsacion de tecla reinicia el timer
        self.txt_buscar.textChanged.connect(self._on_text_changed)

        # Boton borrador: limpia campo y tabla
        self.btn_limpiar.clicked.connect(self._limpiar)

    @pyqtSlot(str)
    def _on_text_changed(self, _text: str):
        """
        Slot disparado en cada cambio del campo de texto.
        start() en un QTimer activo lo reinicia, posponiendo la busqueda
        mientras el usuario siga escribiendo.
        """
        self._search_timer.start()

    def _run_search(self):
        """
        Lanza SearchWorker con el texto actual del campo.
        Si el campo esta vacio, limpia la tabla sin consultar la BD.
        """
        text = self.txt_buscar.text().strip()

        if not text:
            self._clear_table()
            return

        if self.repo is None:
            self._show_message_in_table("Sin conexion a la base de datos.")
            return

        # Cancela la busqueda anterior si aun esta en curso, para evitar que
        # resultados desordenados sobreescriban los de la busqueda actual.
        if self._worker and self._worker.isRunning():
            self._worker.quit()
            self._worker.wait(150)

        self._worker = SearchWorker(self.repo, text)
        self._worker.results_ready.connect(self._display_results)
        self._worker.error_occurred.connect(self._on_search_error)
        self._worker.start()

    @pyqtSlot(list)
    def _display_results(self, rows: list):
        """
        Recibe los resultados desde el hilo secundario y rellena la tabla.
        blockSignals(True) evita repintados parciales durante el relleno.
        """
        tabla = self.tabla_resultados
        tabla.blockSignals(True)
        tabla.clearSpans()
        tabla.setRowCount(0)

        if not rows:
            tabla.blockSignals(False)
            self._show_message_in_table("Sin resultados para la busqueda.")
            return

        for fila in rows:
            row_idx = tabla.rowCount()
            tabla.insertRow(row_idx)

            item_nombre = QTableWidgetItem(str(fila.get("nombre_per", "")))
            item_nombre.setTextAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
            tabla.setItem(row_idx, 0, item_nombre)

            item_und = QTableWidgetItem(str(fila.get("nombre_und", "")))
            item_und.setTextAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
            tabla.setItem(row_idx, 1, item_und)

            item_ext = QTableWidgetItem(str(fila.get("numero_ext", "")))
            item_ext.setTextAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignCenter)
            tabla.setItem(row_idx, 2, item_ext)

        tabla.blockSignals(False)

    @pyqtSlot(str)
    def _on_search_error(self, message: str):
        self._show_message_in_table(f"Error: {message}")

    def _show_message_in_table(self, message: str):
        """
        Muestra un mensaje informativo fusionando las 3 columnas en una sola celda.
        Se usa para 'Sin resultados' y mensajes de error de BD.
        """
        tabla = self.tabla_resultados
        tabla.clearSpans()
        tabla.setRowCount(1)
        item = QTableWidgetItem(message)
        item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        tabla.setItem(0, 0, item)
        tabla.setSpan(0, 0, 1, 3)   # fusiona las 3 columnas en una sola celda

    def _clear_table(self):
        """Vacia la tabla y elimina cualquier span activo."""
        self.tabla_resultados.clearSpans()
        self.tabla_resultados.setRowCount(0)

    def _limpiar(self):
        """Vacia el campo de busqueda y la tabla; devuelve el foco al campo."""
        self._search_timer.stop()   # cancela busqueda pendiente si la hubiera
        self.txt_buscar.clear()
        self._clear_table()
        self.txt_buscar.setFocus()

    # =========================================================================
    # Bandeja del sistema (System Tray)
    # =========================================================================

    def _setup_tray(self):
        """
        Crea el icono en la bandeja con su menu contextual.

        Comportamiento:
          - Clic simple/doble: mostrar u ocultar la ventana.
          - Clic derecho: menu con 'Mostrar directorio' y 'Salir'.
          - 'Salir' es el UNICO modo de cerrar la aplicacion por completo.
        """
        if os.path.exists(_ICON_ICO):
            tray_icon = QIcon(_ICON_ICO)
        elif os.path.exists(_ICON_PNG):
            tray_icon = QIcon(_ICON_PNG)
        else:
            tray_icon = self.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon)

        self._tray = QSystemTrayIcon(tray_icon, self)
        self._tray.setToolTip("Directorio MLF — Clic para abrir")

        menu = QMenu()
        menu.addAction("Mostrar directorio").triggered.connect(self._show_window)
        menu.addSeparator()
        menu.addAction("Salir").triggered.connect(self._quit_app)
        self._tray.setContextMenu(menu)

        # activated se emite en cualquier tipo de clic sobre el icono de bandeja
        self._tray.activated.connect(self._on_tray_activated)
        self._tray.show()   # imprescindible: sin show() el icono no aparece

    def _on_tray_activated(self, reason):
        """
        Trigger: clic simple  (Windows / Linux)
        DoubleClick: doble clic
        Ambos alternan la visibilidad de la ventana.
        """
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            if self.isVisible():
                self.hide()
            else:
                self._show_window()

    def _show_window(self):
        """Muestra la ventana, la eleva sobre las demas y le da el foco."""
        self.show()
        self.raise_()
        self.activateWindow()

    # =========================================================================
    # Ciclo de vida de la ventana
    # =========================================================================

    def closeEvent(self, event):
        """
        Intercepta el boton X de la barra de titulo.
        En lugar de cerrar el proceso, solo oculta la ventana.
        """
        event.ignore()   # descarta el evento -> Qt no cierra la ventana
        self.hide()

        # Notificacion educativa la primera vez
        if not getattr(self, "_tray_hint_shown", False):
            self._tray.showMessage(
                "Directorio MLF",
                "La aplicacion sigue ejecutandose en la bandeja del sistema.\n"
                "Para cerrarla completamente: clic derecho -> Salir.",
                QSystemTrayIcon.MessageIcon.Information,
                3000,   # milisegundos que dura la notificacion
            )
            self._tray_hint_shown = True

    def _quit_app(self):
        """
        Cierre definitivo de la aplicacion:
          1. Detiene el hilo de busqueda si esta activo.
          2. Cierra la conexion a la BD limpiamente.
          3. Termina el loop de eventos de Qt -> el proceso finaliza.
        """
        if self._worker and self._worker.isRunning():
            self._worker.quit()
            self._worker.wait(500)

        if self.repo:
            try:
                self.repo.close()
            except Exception:
                pass

        QApplication.quit()