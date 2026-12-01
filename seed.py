"""Carga tramites de ejemplo con fechas pasadas para ver la priorizacion en el panel."""
import random
from datetime import datetime, timedelta

import db
from data_gen import TIPOS

db.init_db()
random.seed(7)
nombres = ["Ana Quispe", "Luis Rojas", "Marta Flores", "Jose Huaman", "Rosa Mendoza", "Carlos Vega"]
with db.conn() as c:
    for i in range(30):
        tipo = random.choice(list(TIPOS))
        creado = (datetime.now() - timedelta(days=random.randint(0, 25))).strftime("%Y-%m-%d %H:%M:%S")
        cur = c.execute(
            "INSERT INTO tramites(codigo,dni_hash,nombre,email,telefono,tipo,estado,consentimiento,created_at) "
            "VALUES(?,?,?,?,?,?,?,1,?)",
            (f"YAU-DEMO{i:02d}", db.hash_dni(f"7000{i:04d}"), random.choice(nombres), "", "", tipo,
             random.choice(["Recibido", "En evaluacion", "Observado"]), creado))
        c.execute("INSERT INTO historial(tramite_id,estado,detalle,fecha) VALUES(?,?,?,?)",
                  (cur.lastrowid, "Recibido", "Registro del tramite", creado))
print("30 tramites de ejemplo creados (DNI 70000000 + n, codigos YAU-DEMO00...).")
