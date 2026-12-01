import os

BASE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE, "tramites.db")
MODELS_DIR = os.path.join(BASE, "models")

SECRET_KEY = os.getenv("SECRET_KEY", "cambiar-en-produccion")
PANEL_USER = os.getenv("PANEL_USER", "personal")
PANEL_PASSWORD = os.getenv("PANEL_PASSWORD", "yau2026")   # cambiar en produccion
DNI_SALT = os.getenv("DNI_SALT", "sal-municipal-yau")      # el DNI nunca se guarda en claro

# Notificaciones (opcional). Sin SMTP_HOST, los correos solo se registran en la tabla notificaciones.
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASS = os.getenv("SMTP_PASS", "")
SMTP_FROM = os.getenv("SMTP_FROM", "tramites@municipalidad-yau.gob.pe")

CAPACIDAD_AREA = 20      # expedientes simultaneos que un area atiende sin saturarse
UMBRAL_CRITICO = 0.5     # probabilidad desde la cual un tramite se marca como critico
