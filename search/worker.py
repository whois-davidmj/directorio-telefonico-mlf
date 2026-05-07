"""
search/worker.py — Hilo de búsqueda en segundo plano.

Por qué un QThread aquí:
  La consulta SQL viaja por red (incluso en red local puede tardar 5-100 ms).
  Ejecutarla en el hilo principal congelaría la UI durante ese tiempo.
  SearchWorker corre repo.search() en un hilo separado y comunica el resultado
  al hilo principal mediante señales Qt (mecanismo thread-safe).

Regla crítica:
  NUNCA toques widgets de PyQt6 dentro de run(). Solo emite señales.
  La actualización de la tabla ocurre en el slot del hilo principal.
"""

from PyQt6.QtCore import QThread, pyqtSignal


class SearchWorker(QThread):
    """Ejecuta una búsqueda en BD en un hilo secundario."""

    # Señal emitida cuando la consulta termina con éxito.
    # Lleva la lista de dicts con los resultados.
    results_ready = pyqtSignal(list)

    # Señal emitida si ocurre un error durante la consulta.
    # Lleva el mensaje de error como string.
    error_occurred = pyqtSignal(str)

    def __init__(self, repo, text: str):
        super().__init__()
        self.repo = repo   # repositorio de BD (thread-safe para lecturas)
        self.text = text   # texto a buscar

    def run(self):
        """
        Corre en el hilo secundario.
        Llama a repo.search() y emite la señal correspondiente.
        """
        try:
            results = self.repo.search(self.text)
            self.results_ready.emit(results)   # hilo principal recibirá estos datos
        except Exception as exc:
            self.error_occurred.emit(str(exc))  # hilo principal mostrará el error
