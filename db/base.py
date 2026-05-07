"""
db/base.py — Interfaz común para todos los repositorios de BD.

Define qué operaciones debe implementar cualquier motor (PostgreSQL, SQL Server…).
El resto de la aplicación solo conoce esta clase; nunca importa drivers concretos.
"""

from abc import ABC, abstractmethod


class DirectoryRepository(ABC):
    """Interfaz única para el directorio telefónico de la clínica."""

    @abstractmethod
    def search(self, text: str) -> list[dict]:
        """
        Busca `text` en nombre del personal, nombre de unidad y número de extensión.

        Devuelve una lista de dicts con las claves:
            - nombre_per  : str  — nombre del personal
            - nombre_und  : str  — nombre de la unidad/departamento
            - numero_ext  : str  — número de extensión (puede ser vacío)
        """

    @abstractmethod
    def close(self) -> None:
        """Cierra la conexión a la base de datos al salir de la aplicación."""
