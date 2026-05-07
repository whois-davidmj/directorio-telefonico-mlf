"""
db/factory.py — Fábrica de repositorios.

Lee la clave 'engine' del config y devuelve la implementación concreta.
El resto de la app nunca importa psycopg2 ni pyodbc directamente.

Agregar un nuevo motor = agregar un elif aquí + crear su módulo en db/.
"""

from .base import DirectoryRepository


def get_repository(config: dict) -> DirectoryRepository:
    """
    Devuelve el repositorio correcto según config['engine'].

    Valores soportados:
        'postgres'   → PostgreSQL via psycopg2
        'sqlserver'  → SQL Server via pyodbc
    """
    engine = config.get("engine", "postgres").lower().strip()

    if engine == "postgres":
        # Importación tardía: psycopg2 solo se carga si se usa PostgreSQL.
        # Esto evita ImportError en producción si psycopg2 no está instalado.
        from .postgres import PostgresRepository
        return PostgresRepository(config)

    elif engine == "sqlserver":
        from .sqlserver import SqlServerRepository
        return SqlServerRepository(config)

    else:
        raise ValueError(
            f"Motor de BD no soportado: '{engine}'. "
            "Valores válidos: 'postgres', 'sqlserver'."
        )
