"""
db/sqlserver.py — Implementación SQL Server usando pyodbc.

Estrategia de búsqueda insensible a acentos:
  En SQL Server no existe unaccent(). Se usa COLLATE Latin1_General_CI_AI:
    CI = Case Insensitive  → mayúsculas y minúsculas son equivalentes.
    AI = Accent Insensitive → con y sin tilde son equivalentes.

Migración desde PostgreSQL:
  - El patrón de búsqueda (%texto%) es idéntico.
  - El único cambio es reemplazar unaccent(col) ILIKE unaccent(%s)
    por col COLLATE Latin1_General_CI_AI LIKE ?
  - El placeholder cambia de %s (psycopg2) a ? (pyodbc).
  - TOP 100 reemplaza a LIMIT 100.

Prerequisito: ODBC Driver 17 o 18 for SQL Server instalado en el sistema.
"""

import pyodbc

from .base import DirectoryRepository


class SqlServerRepository(DirectoryRepository):
    """Repositorio para SQL Server. Conexión única y reutilizable."""

    def __init__(self, config: dict):
        driver  = config.get("driver", "ODBC Driver 18 for SQL Server")
        server  = config["host"]
        port    = config.get("port", "1433")
        conn_str = (
            f"DRIVER={{{driver}}};"
            f"SERVER={server},{port};"
            f"DATABASE={config['dbname']};"
            f"UID={config['user']};"
            f"PWD={config['password']};"
            "TrustServerCertificate=yes;"  # ajustar según política de seguridad en producción
        )
        self._conn = pyodbc.connect(conn_str, autocommit=True)

    # ------------------------------------------------------------------
    # Búsqueda universal
    # ------------------------------------------------------------------

    def search(self, text: str) -> list[dict]:
        if not text.strip():
            return []

        pattern = f"%{text}%"

        # TOP 100 equivale al LIMIT 100 de PostgreSQL.
        # COLLATE Latin1_General_CI_AI garantiza insensibilidad a mayúsculas y acentos.
        sql = """
            SELECT TOP 100
                p.nombre_per,
                COALESCE(u.nombre_und, '')  AS nombre_und,
                COALESCE(e.numero_ext, '')  AS numero_ext
            FROM personal p
            LEFT JOIN unidades  u ON p.id_und = u.id_und
            LEFT JOIN extension e ON e.id_per = p.id_per
            WHERE
                p.nombre_per COLLATE Latin1_General_CI_AI LIKE ?
             OR u.nombre_und COLLATE Latin1_General_CI_AI LIKE ?
             OR e.numero_ext                              LIKE ?
            ORDER BY p.nombre_per
        """
        cursor = self._conn.cursor()
        cursor.execute(sql, (pattern, pattern, pattern))
        cols = [col[0] for col in cursor.description]  # nombres de columnas
        rows = cursor.fetchall()
        cursor.close()
        return [dict(zip(cols, row)) for row in rows]

    # ------------------------------------------------------------------
    # Cierre limpio
    # ------------------------------------------------------------------

    def close(self) -> None:
        try:
            self._conn.close()
        except Exception:
            pass
