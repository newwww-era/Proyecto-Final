"""Alertas al ciudadano: correo (SMTP), SMS y WhatsApp (puntos de integracion) y portal web.
Todo envio queda registrado en la tabla notificaciones (trazabilidad / transparencia)."""
import smtplib
from email.message import EmailMessage

import config
import db


def _enviar_correo(destino, asunto, mensaje):
    if not config.SMTP_HOST:
        return "simulado (sin SMTP_HOST)"
    try:
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = config.SMTP_FROM, destino, asunto
        msg.set_content(mensaje)
        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=10) as s:
            s.starttls()
            if config.SMTP_USER:
                s.login(config.SMTP_USER, config.SMTP_PASS)
            s.send_message(msg)
        return "enviado"
    except Exception as e:  # no bloquear el tramite si falla el correo
        return f"error: {e}"


def _enviar_mensajeria(canal, destino, mensaje):
    # Punto de integracion: aqui se conecta el proveedor (p. ej. API de SMS o WhatsApp Business).
    return "simulado (sin proveedor configurado)"


def notificar(tramite_id, nombre, email, telefono, asunto, mensaje):
    texto = f"Hola {nombre}. {mensaje}"
    envios = [("portal", "portal", "registrado")]
    if email:
        envios.append(("correo", email, _enviar_correo(email, asunto, texto)))
    if telefono:
        envios.append(("sms", telefono, _enviar_mensajeria("sms", telefono, texto)))
        envios.append(("whatsapp", telefono, _enviar_mensajeria("whatsapp", telefono, texto)))
    with db.conn() as c:
        for canal, destino, estado in envios:
            c.execute("INSERT INTO notificaciones(tramite_id,canal,destino,asunto,mensaje,estado_envio,fecha) "
                      "VALUES(?,?,?,?,?,?,?)", (tramite_id, canal, destino, asunto, texto, estado, db.ahora()))
