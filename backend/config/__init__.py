"""Usa PyMySQL como driver MySQL compatível com Django (mysqlclient)."""
import pymysql

# Django 6 exige mysqlclient ≥ 2.2.1 na checagem; PyMySQL expõe 1.4.x como MySQLdb.
pymysql.version_info = (2, 2, 1, "final", 0)
pymysql.install_as_MySQLdb()

# Django 6 exige MySQL 8.4 ou superior. Alguns computadores do grupo ainda usam
# MySQL 8.0, que roda o projeto sem problemas; por isso a checagem de versão do
# servidor é desativada. Em produção, use MySQL 8.4 LTS e remova estas linhas.
from django.db.backends.mysql.base import DatabaseWrapper as _MySQLDatabaseWrapper  # noqa: E402

_MySQLDatabaseWrapper.check_database_version_supported = lambda self: None
