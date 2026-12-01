import secrets
from functools import wraps

from flask import (Flask, flash, jsonify, redirect, render_template, request,
                   session, url_for)

import config
import db
import ml
import notifier
from data_gen import DOC_NOMBRES, LABEL_TIPO, TIPOS, generar_cvs
from ocr import extraer_texto

app = Flask(__name__)
app.secret_key = config.SECRET_KEY
db.init_db()
ABIERTOS_SQL = "estado NOT IN ('Listo para recojo')"
FLUJO = ["Recibido", "En evaluacion", "Aprobado", "Listo para recojo"]
GRUPOS = {"prioridad": "Detección de trámites críticos", "tiempo": "Estimación del tiempo", "documentos": "Reconocimiento de documentos"}
# etiqueta, explicación, ¿se muestra como porcentaje?
ETIQUETAS = {
    "accuracy": ("Aciertos", "De cada 100 casos, cuántos acierta.", True),
    "precision": ("Precisión", "Cuando dice «crítico», cuántas veces tiene razón.", True),
    "recall": ("Críticos detectados", "Qué parte de los trámites críticos reales detecta.", True),
    "f1": ("Equilibrio (F1)", "Combina precisión y críticos detectados.", True),
    "roc_auc": ("Separación (ROC-AUC)", "Qué tan bien distingue críticos de normales.", True),
    "f1_macro": ("Equilibrio (F1)", "Promedio de todos los tipos de documento.", True),
    "mae_dias": ("Error medio", "Cuántos días se equivoca en promedio.", False),
    "rmse_dias": ("Error en casos extremos", "Penaliza más las equivocaciones grandes.", False),
    "r2": ("Ajuste (R²)", "Cuánto del tiempo real explica el modelo.", True),
}


@app.template_filter("tipo")
def _tipo(t):
    return LABEL_TIPO.get(t, t)


@app.template_filter("estado")
def _estado(e):
    return db.LABEL_ESTADO.get(e, e)


def solo_personal(f):
    @wraps(f)
    def w(*a, **k):
        if not session.get("personal"):
            return redirect(url_for("login", next=request.path))
        return f(*a, **k)
    return w


def _filas_modelo(tramite_rows):
    filas = []
    for t in tramite_rows:
        with db.conn() as c:
            deriv = c.execute("SELECT COUNT(*) FROM historial WHERE tramite_id=?", (t["id"],)).fetchone()[0]
            falt = c.execute("SELECT COUNT(*) FROM historial WHERE tramite_id=? AND estado='Observado'",
                             (t["id"],)).fetchone()[0]
        filas.append({"tipo": t["tipo"], "dias_transcurridos": db.dias_desde(t["created_at"]),
                      "num_derivaciones": max(0, deriv - 1), "docs_faltantes": min(falt, 2),
                      "carga_area": db.carga_por_tipo(t["tipo"])})
    return filas


def _cambiar_estado(t, nuevo, detalle, usuario="sistema"):
    with db.conn() as c:
        c.execute("UPDATE tramites SET estado=?, closed_at=? WHERE id=?",
                  (nuevo, db.ahora() if nuevo in db.CERRADOS else None, t["id"]))
        c.execute("INSERT INTO historial(tramite_id,estado,detalle,fecha) VALUES(?,?,?,?)",
                  (t["id"], nuevo, detalle, db.ahora()))
    db.auditar(usuario, f"estado -> {nuevo}", t["id"])
    notifier.notificar(t["id"], t["nombre"], t["email"], t["telefono"],
                       f"Trámite {t['codigo']}: {db.LABEL_ESTADO.get(nuevo, nuevo)}", f"Tu trámite {t['codigo']} ahora está: {db.LABEL_ESTADO.get(nuevo, nuevo)}. {detalle}")


# ---------------- Ciudadano ----------------
@app.route("/")
def index():
    tipos_js = {t: {"label": LABEL_TIPO.get(t, t), "plazo": v["plazo"],
                    "docs": [{"id": d, "nombre": DOC_NOMBRES[d]} for d in v["docs"]]} for t, v in TIPOS.items()}
    return render_template("index.html", tipos=list(TIPOS), tipos_js=tipos_js)


@app.post("/tramites")
def registrar():
    f = request.form
    if not f.get("consentimiento"):
        flash("Debes aceptar el tratamiento de tus datos personales (Ley N.º 29733).", "error")
        return redirect(url_for("index"))
    tipo = f.get("tipo")
    if tipo not in TIPOS or not f.get("dni", "").strip().isdigit() or len(f["dni"].strip()) != 8:
        flash("Revisa el trámite elegido y el DNI: debe tener 8 números.", "error")
        return redirect(url_for("index"))

    # 1) Extraer texto de cada documento y clasificarlo con ML
    docs = []
    for a in request.files.getlist("docs"):
        if a and a.filename:
            docs.append((a.filename, extraer_texto(a)))
    for i, bloque in enumerate([b for b in f.get("texto_manual", "").split("\n\n") if b.strip()], 1):
        docs.append((f"texto_pegado_{i}", bloque))
    clasificados = [(n, *ml.clasificar_documento(t)) for n, t in docs]
    faltan = ml.documentos_faltantes(tipo, [c for _, c, p in clasificados if p >= 0.4])

    codigo = "YAU-" + secrets.token_hex(3).upper()
    with db.conn() as c:
        cur = c.execute(
            "INSERT INTO tramites(codigo,dni_hash,nombre,email,telefono,tipo,estado,consentimiento,created_at) "
            "VALUES(?,?,?,?,?,?,?,?,?)",
            (codigo, db.hash_dni(f["dni"]), f["nombre"].strip(), f.get("email", "").strip(),
             f.get("telefono", "").strip(), tipo, "Recibido", 1, db.ahora()))
        tid = cur.lastrowid
        c.execute("INSERT INTO historial(tramite_id,estado,detalle,fecha) VALUES(?,?,?,?)",
                  (tid, "Recibido", "Registro del tramite", db.ahora()))
        for n, clase, p in clasificados:
            c.execute("INSERT INTO documentos(tramite_id,nombre,clase,confianza) VALUES(?,?,?,?)", (tid, n, clase, p))
        t = c.execute("SELECT * FROM tramites WHERE id=?", (tid,)).fetchone()

    # 2) Prioridad y tiempo estimado (ML)
    prob, critico, dias = ml.evaluar_tramites([{
        "tipo": tipo, "dias_transcurridos": 0, "num_derivaciones": 0,
        "docs_faltantes": len(faltan), "carga_area": db.carga_por_tipo(tipo)}])[0]
    with db.conn() as c:
        c.execute("UPDATE tramites SET prob_critico=?, dias_estimados=? WHERE id=?", (prob, dias, tid))

    # 3) Notificar
    if faltan:
        nombres = ", ".join(DOC_NOMBRES[d] for d in faltan)
        _cambiar_estado(t, "Observado", f"Faltan o no se reconocieron estos documentos: {nombres}. "
                                        f"Preséntalos para continuar con tu trámite.")
    else:
        notifier.notificar(tid, t["nombre"], t["email"], t["telefono"], f"Trámite {codigo} recibido",
                           f"Recibimos tu trámite {codigo}. Tiempo estimado de atención: {dias} días.")
    return redirect(url_for("consulta", codigo=codigo, dni=f["dni"]))


@app.route("/consulta", methods=["GET", "POST"])
def consulta():
    codigo = (request.values.get("codigo") or "").strip().upper()
    dni = (request.values.get("dni") or "").strip()
    t = hist = notifs = docs = None
    if codigo and dni:
        with db.conn() as c:
            t = c.execute("SELECT * FROM tramites WHERE codigo=? AND dni_hash=?", (codigo, db.hash_dni(dni))).fetchone()
            if t:
                hist = c.execute("SELECT * FROM historial WHERE tramite_id=? ORDER BY id", (t["id"],)).fetchall()
                notifs = c.execute("SELECT * FROM notificaciones WHERE tramite_id=? AND canal='portal' ORDER BY id DESC",
                                   (t["id"],)).fetchall()
                docs = c.execute("SELECT * FROM documentos WHERE tramite_id=?", (t["id"],)).fetchall()
            else:
                flash("No encontramos el trámite. Revisa que el código y el DNI estén bien escritos.", "error")
    requeridos, paso, observacion = [], 0, ""
    if t:
        detectados = {d["clase"] for d in docs if d["confianza"] >= 0.4}
        requeridos = [{"nombre": DOC_NOMBRES[d], "ok": d in detectados} for d in TIPOS[t["tipo"]]["docs"]]
        paso = FLUJO.index(t["estado"]) if t["estado"] in FLUJO else 0
        obs = [h["detalle"] for h in hist if h["estado"] == "Observado"]
        observacion = obs[-1] if obs else ""
    return render_template("consulta.html", t=t, hist=hist, notifs=notifs, docs=docs, codigo=codigo, dni=dni,
                           doc_nombres=DOC_NOMBRES, flujo=FLUJO, paso=paso, requeridos=requeridos,
                           observacion=observacion)


@app.post("/feedback")
def feedback():
    codigo, dni = request.form["codigo"], request.form["dni"]
    with db.conn() as c:
        t = c.execute("SELECT id FROM tramites WHERE codigo=? AND dni_hash=?", (codigo, db.hash_dni(dni))).fetchone()
        if t:
            c.execute("INSERT INTO feedback(tramite_id,puntaje,comentario,fecha) VALUES(?,?,?,?)",
                      (t["id"], int(request.form["puntaje"]), request.form.get("comentario", ""), db.ahora()))
            flash("Gracias por tu opinión.", "ok")
    return redirect(url_for("consulta", codigo=codigo, dni=dni))


# ---------------- Personal municipal ----------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        if request.form["usuario"] == config.PANEL_USER and request.form["clave"] == config.PANEL_PASSWORD:
            session["personal"] = request.form["usuario"]
            db.auditar(request.form["usuario"], "inicio de sesion")
            return redirect(request.args.get("next") or url_for("panel"))
        flash("Usuario o clave incorrectos. Vuelve a intentarlo.", "error")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


@app.route("/panel")
@solo_personal
def panel():
    with db.conn() as c:
        rows = c.execute(f"SELECT * FROM tramites WHERE {ABIERTOS_SQL}").fetchall()
    evals = ml.evaluar_tramites(_filas_modelo(rows))
    items = []
    with db.conn() as c:
        for t, (prob, critico, dias) in zip(rows, evals):
            c.execute("UPDATE tramites SET prob_critico=?, dias_estimados=? WHERE id=?", (prob, dias, t["id"]))
            items.append({"t": t, "prob": prob, "critico": critico, "dias": dias, "plazo": TIPOS[t["tipo"]]["plazo"],
                          "transcurridos": db.dias_desde(t["created_at"])})
    items.sort(key=lambda x: -x["prob"])
    resumen = {"total": len(items), "criticos": sum(i["critico"] for i in items),
               "vencidos": sum(i["transcurridos"] > i["plazo"] for i in items),
               "observados": sum(i["t"]["estado"] == "Observado" for i in items)}
    return render_template("panel.html", items=items, estados=db.ESTADOS, resumen=resumen)


@app.post("/panel/<int:tid>/estado")
@solo_personal
def cambiar(tid):
    with db.conn() as c:
        t = c.execute("SELECT * FROM tramites WHERE id=?", (tid,)).fetchone()
    if t and request.form["estado"] in db.ESTADOS:
        _cambiar_estado(t, request.form["estado"], request.form.get("detalle", ""), session["personal"])
    return redirect(url_for("panel"))


@app.route("/cv", methods=["GET", "POST"])
@solo_personal
def cv():
    perfil_demo, cvs_demo = generar_cvs()
    resultado = None
    if request.method == "POST":
        perfil = request.form["perfil"]
        cvs = {}
        for a in request.files.getlist("cvs"):
            if a and a.filename:
                cvs[a.filename] = extraer_texto(a)
        if not cvs:
            cvs = cvs_demo
        resultado = ml.rankear_cvs(perfil, {k: v for k, v in cvs.items() if v.strip()})
        db.auditar(session["personal"], "ranking de CV")
    return render_template("cv.html", perfil=perfil_demo, resultado=resultado)


@app.route("/metricas")
@solo_personal
def metricas():
    with db.conn() as c:
        q = lambda s: c.execute(s).fetchone()[0]
        kpi = {
            "total": q("SELECT COUNT(*) FROM tramites"),
            "abiertos": q(f"SELECT COUNT(*) FROM tramites WHERE {ABIERTOS_SQL}"),
            "observados_pct": round(100 * q("SELECT COUNT(DISTINCT tramite_id) FROM historial WHERE estado='Observado'")
                                    / max(1, q("SELECT COUNT(*) FROM tramites")), 1),
            "dias_prom_cierre": round(q("SELECT AVG(julianday(closed_at)-julianday(created_at)) FROM tramites "
                                        "WHERE closed_at IS NOT NULL") or 0, 1),
            "csat": round(q("SELECT AVG(puntaje) FROM feedback") or 0, 2),
            "notificaciones": q("SELECT COUNT(*) FROM notificaciones"),
        }
        orden = {e: i for i, e in enumerate(db.ESTADOS)}
        por_estado = sorted(((r[0], r[1]) for r in c.execute("SELECT estado, COUNT(*) FROM tramites GROUP BY estado")),
                            key=lambda x: orden.get(x[0], 99))
        por_tipo = [(r[0], r[1]) for r in c.execute("SELECT tipo, COUNT(*) n FROM tramites GROUP BY tipo ORDER BY n DESC")]
    return render_template("metricas.html", kpi=kpi, modelos=ml.metricas_modelos(), por_estado=por_estado,
                           por_tipo=por_tipo, grupos=GRUPOS, etiquetas=ETIQUETAS)


@app.route("/api/tramites/<codigo>")
def api_estado(codigo):
    dni = request.args.get("dni", "")
    with db.conn() as c:
        t = c.execute("SELECT codigo,tipo,estado,dias_estimados,created_at FROM tramites WHERE codigo=? AND dni_hash=?",
                      (codigo.upper(), db.hash_dni(dni))).fetchone()
    return (jsonify(dict(t)), 200) if t else (jsonify({"error": "no encontrado"}), 404)


if __name__ == "__main__":
    app.run(debug=True)
