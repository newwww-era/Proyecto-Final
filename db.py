import hashlib
import sqlite3
from datetime import datetime

import config

ESTADOS = ["Recibido", "Observado", "En evaluacion", "Aprobado", "Listo para recojo"]
CERRADOS = ("Listo para recojo",)
LABEL_ESTADO = {"En evaluacion": "En evaluación"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS tramites(
  id INTEGER PRIMARY KEY AUTOINCREMENT, codigo TEXT UNIQUE, dni_hash TEXT, nombre TEXT,
  email TEXT, telefono TEXT, tipo TEXT, estado TEXT, prob_critico REAL DEFAULT 0,
  dias_estimados INTEGER, consentimiento INTEGER, created_at TEXT, closed_at TEXT);
CREATE TABLE IF NOT EXISTS documentos(
  id INTEGER PRIMARY KEY AUTOINCREMENT, tramite_id INTEGER, nombre TEXT, clase TEXT, confianza REAL);
CREATE TABLE IF NOT EXISTS historial(
  id INTEGER PRIMARY KEY AUTOINCREMENT, tramite_id INTEGER, estado TEXT, detalle TEXT, fecha TEXT);
CREATE TABLE IF NOT EXISTS notificaciones(
  id INTEGER PRIMARY KEY AUTOINCREMENT, tramite_id INTEGER, canal TEXT, destino TEXT,
  asunto TEXT, mensaje TEXT, estado_envio TEXT, fecha TEXT);
CREATE TABLE IF NOT EXISTS feedback(
  id INTEGER PRIMARY KEY AUTOINCREMENT, tramite_id INTEGER, puntaje INTEGER, comentario TEXT, fecha TEXT);
CREATE TABLE IF NOT EXISTS auditoria(
  id INTEGER PRIMARY KEY AUTOINCREMENT, usuario TEXT, accion TEXT, tramite_id INTEGER, fecha TEXT);
"""


def conn():
    c = sqlite3.connect(config.DB_PATH)
    c.row_factory = sqlite3.Row
    return c


def init_db():
    with conn() as c:
        c.executescript(SCHEMA)


def ahora():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def hash_dni(dni):
    return hashlib.sha256((config.DNI_SALT + dni.strip()).encode()).hexdigest()


def auditar(usuario, accion, tramite_id=None):
    with conn() as c:
        c.execute("INSERT INTO auditoria(usuario,accion,tramite_id,fecha) VALUES(?,?,?,?)",
                  (usuario, accion, tramite_id, ahora()))


def carga_por_tipo(tipo):
    with conn() as c:
        n = c.execute("SELECT COUNT(*) FROM tramites WHERE tipo=? AND estado NOT IN (?)",
                      (tipo, CERRADOS[0])).fetchone()[0]
    return round(min(n / config.CAPACIDAD_AREA, 1.5), 2)


def dias_desde(fecha_txt):
    return max(0, (datetime.now() - datetime.strptime(fecha_txt, "%Y-%m-%d %H:%M:%S")).days)
