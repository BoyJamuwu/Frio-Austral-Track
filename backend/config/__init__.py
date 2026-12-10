"""Si `mysqlclient` (driver recomendado por Django) no está instalado, se usa
PyMySQL como alternativa compatible. Ver README.md, sección "Problemas comunes"."""
try:  # pragma: no cover - depende del entorno
    import MySQLdb  # noqa: F401  (mysqlclient)
except ImportError:  # pragma: no cover
    try:
        import pymysql

        pymysql.version_info = (2, 2, 1, "final", 0)  # versión mínima que exige Django 5.2
        pymysql.install_as_MySQLdb()
    except ImportError:
        pass
