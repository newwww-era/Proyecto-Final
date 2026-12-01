# Sistema de gestión de trámites con Machine Learning – Municipalidad Provincial de Yau

Prototipo funcional (Python + Flask + scikit-learn + SQLite).

## Objetivos cubiertos
| Objetivo | Dónde |
|---|---|
| Digitalizar y clasificar documentos (OCR + texto) | `ocr.py`, `ml.clasificar_documento` (TF-IDF + Regresión Logística) |
| Priorizar trámites críticos | `ml.evaluar_tramites` (Random Forest), panel `/panel` |
| Estimar tiempo de atención | `ml.evaluar_tramites` (Gradient Boosting) |
| Preseleccionar currículos (decisión final humana) | `ml.rankear_cvs`, `/cv` |
| Notificar por correo, SMS/WhatsApp y portal | `notifier.py`, tabla `notificaciones` |
| Protección de datos y transparencia | consentimiento obligatorio, DNI con hash + sal, acceso por código + DNI, panel con login, tabla `auditoria` |

## Ejecución
```bash
pip install -r requirements.txt
python seed.py          # opcional: 30 trámites de ejemplo
python app.py           # http://127.0.0.1:5000
```
Los modelos se entrenan automáticamente la primera vez (o con `python -c "import ml; print(ml.entrenar())"`).
Personal: usuario `personal`, clave `yau2026` (cámbialos con variables de entorno `PANEL_USER`, `PANEL_PASSWORD`, `SECRET_KEY`, `DNI_SALT`).

## Pantallas
`/` registrar trámite · `/consulta` estado con código + DNI · `/login` · `/panel` cola priorizada · `/cv` currículos · `/metricas` indicadores y métricas de modelos · `/api/tramites/<codigo>?dni=` estado en JSON.

## Notas
- Los datos de entrenamiento son sintéticos (`data_gen.py`). En producción se reemplazan por el historial real digitalizado.
- Los plazos por trámite (`data_gen.TIPOS`) son referenciales; ajústalos a los del TUPA de la municipalidad.
- Correo real: define `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`. SMS/WhatsApp: conecta tu proveedor en `notifier._enviar_mensajeria`.
- OCR de imágenes: `pip install pytesseract pillow` e instalar Tesseract con idioma español.
- Escalar: cambiar SQLite por PostgreSQL/MySQL y desplegar con Docker/gunicorn.
