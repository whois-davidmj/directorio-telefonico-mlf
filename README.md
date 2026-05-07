# Directorio Telefónico MLF

Aplicación de escritorio en Python/PyQt6 para el directorio telefónico interno de la clínica.

## Estructura del proyecto

```
Directorio/
├── main.py                        ← Punto de entrada
├── config.ini                     ← Credenciales de BD (incluir propias)
├── requirements.txt
├── assets/
│   ├── rosamlf.ico                ← Ícono de la bandeja del sistema
│   └── rosamlf.png
├── ui/
│   ├── ventana_de_busqueda.ui     ← Diseño de Qt Designer
│   └── main_window.py             ← Lógica de la ventana principal
├── db/
│   ├── __init__.py                ← load_config()
│   ├── base.py                    ← Clase abstracta DirectoryRepository
│   ├── factory.py                 ← Selección del motor (postgres/sqlserver)
│   ├── postgres.py                ← Implementación PostgreSQL
│   └── sqlserver.py               ← Implementación SQL Server
└── search/
    ├── __init__.py
    └── worker.py                  ← QThread para búsquedas en segundo plano
```

## Instalación

```bash
pip install -r requirements.txt
```

## Configuración de la BD

Edita `config.ini` con tus credenciales:

```ini
[database]
engine   = postgres     # o sqlserver para producción
host     = localhost
port     = port
dbname   = name
user     = user
password = password
```

### Prerequisito PostgreSQL

Habilitar la extensión `unaccent` en la base de datos (solo una vez):

```sql
CREATE EXTENSION IF NOT EXISTS unaccent;
```

## Ejecución

```bash
python main.py
```

La aplicación arranca directamente en la bandeja del sistema.
Para abrir la ventana: clic sobre el ícono de la bandeja.
Para cerrar completamente: clic derecho sobre el ícono → **Salir**.

## Migración a SQL Server

1. Cambiar en `config.ini`: `engine = sqlserver`
2. Agregar las claves `host`, `port`, `dbname`, `user`, `password` del servidor SQL Server.
3. Asegurarse de tener instalado el driver ODBC de Microsoft.
4. No se requiere ningún cambio en el código.
