"""
db/__init__.py — Exporta load_config para que main.py pueda importarla directamente.
"""

import configparser


def load_config(path: str = "config.ini") -> dict:
    """
    Lee config.ini y devuelve la sección [database] como diccionario.

    El archivo config.ini NO debe incluirse en el repositorio de código
    ni distribuirse con el ejecutable empaquetado (incluirlo en .gitignore).
    """
    cfg = configparser.ConfigParser()
    cfg.read(path, encoding="utf-8")
    return dict(cfg["database"])
