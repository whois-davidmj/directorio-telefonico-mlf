"""
db/postgres.py — Implementación PostgreSQL usando psycopg2.

Estrategia de búsqueda:
  - unaccent() en ambos lados (columna Y parámetro) → búsqueda bidireccional
    sin importar si el término o los datos tienen o no tilde.
  - ILIKE → insensible a mayúsculas/minúsculas.
  - Una sola conexión reutilizable con autocommit=True (la app es de solo lectura,
    no necesita transacciones; autocommit evita bloqueos acumulados).

Prerequisito en la BD:
    CREATE EXTENSION IF NOT EXISTS unaccent;
"""

import psycopg2
import psycopg2.extras

from .base import DirectoryRepository


class PostgresRepository(DirectoryRepository):
    """Repositorio para PostgreSQL. Conexión única y reutilizable."""

    def __init__(self, config: dict):
        # Abre la conexión una sola vez al iniciar la app.
        # Reconectar por cada búsqueda añadiría 20-200 ms de latencia en red local.
        self._conn = psycopg2.connect(
            host=config["host"],
            port=int(config.get("port", 5432)),
            dbname=config["dbname"],
            user=config["user"],
            password=config["password"],
        )
        # autocommit=True: sin transacciones implícitas; libera recursos del servidor.
        self._conn.autocommit = True

    # ------------------------------------------------------------------
    # Búsqueda universal (nombre, unidad, extensión)
    # ------------------------------------------------------------------

    def search(self, text: str) -> list[dict]:
        """
        Busca en personal, unidad y extensión de forma simultánea.

        El JOIN entre las tres tablas:
          personal  ←→  unidades   (personal.id_und = unidades.id_und)
          personal  ←→  extension  (extension.id_per = personal.id_per)

        Se usa LEFT JOIN para incluir:
          - Personal sin extensión asignada (numero_ext aparecerá vacío).
          - Personal sin unidad asignada (nombre_und aparecerá vacío).
        """
        if not text.strip():
            return []

        pattern = f"%{text}%"  # patrón ILIKE: contiene el término en cualquier posición

        sql = """
            SELECT
                p.nombre_per,
                COALESCE(u.nombre_und, '')  AS nombre_und,
                COALESCE(e.numero_ext, '')  AS numero_ext
            FROM personal p
            LEFT JOIN unidades  u ON p.id_und  = u.id_und
            LEFT JOIN extension e ON e.id_per  = p.id_per
            WHERE
                unaccent(p.nombre_per)               ILIKE unaccent(%s)
             OR unaccent(COALESCE(u.nombre_und, '')) ILIKE unaccent(%s)
             OR COALESCE(e.numero_ext, '')            ILIKE %s
            ORDER BY p.nombre_per
            LIMIT 100
        """
        # RealDictCursor devuelve filas como dict → no hay que mapear columnas manualmente
        with self._conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, (pattern, pattern, pattern))
            return [dict(row) for row in cur.fetchall()]

    # ------------------------------------------------------------------
    # Cierre limpio al salir
    # ------------------------------------------------------------------

    def close(self) -> None:
        """Cierra la conexión. Se llama desde _quit_app() en la ventana principal."""
        if self._conn and not self._conn.closed:
            self._conn.close()
