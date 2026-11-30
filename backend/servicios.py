"""Reglas de negocio y serialización compartidas por los recursos del API."""
from datetime import datetime, timedelta

from .utils import ahora, hhmm, mins


def sql_bool(v):
    return 1 if v else 0


# ---------------------------------------------------------------- amenidades
def ocupacion_actual(db, amenidad_id):
    n = ahora()
    fila = db.execute(
        "SELECT COALESCE(SUM(personas),0) AS n FROM reservas WHERE amenidad_id=? AND estado='confirmada' "
        "AND fecha=? AND hora_inicio<=? AND hora_fin>?",
        (amenidad_id, n.date().isoformat(), n.strftime("%H:%M"), n.strftime("%H:%M")),
    ).fetchone()
    return fila["n"]


def amenidad_dict(db, a):
    ocup = ocupacion_actual(db, a["id"])
    if ocup >= a["aforo_max"]:
        estado = "lleno"
    elif ocup >= 0.9 * a["aforo_max"]:
        estado = "aforo_limite"
    else:
        estado = "disponible"
    return {
        "id": a["id"], "nombre": a["nombre"], "descripcion": a["descripcion"], "imagen": a["imagen"],
        "aforo_max": a["aforo_max"], "hora_apertura": a["hora_apertura"], "hora_cierre": a["hora_cierre"],
        "cobro_adicional": bool(a["cobro_adicional"]), "valor_uso": a["valor_uso"],
        "permite_clases": bool(a["permite_clases"]), "activa": bool(a["activa"]),
        "ocupacion_actual": ocup, "estado_aforo": estado,
    }


def personas_por_hora(db, amenidad_id, fecha):
    """Personas con reserva confirmada en cada bloque horario (en minutos desde 00:00)."""
    filas = db.execute(
        "SELECT hora_inicio, hora_fin, personas FROM reservas WHERE amenidad_id=? AND fecha=? AND estado='confirmada'",
        (amenidad_id, fecha),
    ).fetchall()
    ocupados = {}
    for f in filas:
        for t in range(mins(f["hora_inicio"]), mins(f["hora_fin"]), 60):
            ocupados[t] = ocupados.get(t, 0) + f["personas"]
    return ocupados


# ------------------------------------------------------------------- códigos
def estado_pase(desde, hasta, cancelado):
    if cancelado:
        return "cancelado"
    n = ahora()
    if n < datetime.fromisoformat(desde):
        return "programado"
    if n > datetime.fromisoformat(hasta):
        return "vencido"
    return "activo"


def ventana_pase(fecha, hora_inicio, hora_fin):
    ini = datetime.fromisoformat(f"{fecha}T{hora_inicio}")
    fin = datetime.fromisoformat(f"{fecha}T{hora_fin}")
    return (ini - timedelta(minutes=30)).isoformat(" "), (fin + timedelta(minutes=15)).isoformat(" ")


def crear_codigo(db, prefijo, desde, hasta, reserva_id=None, inscripcion_id=None):
    from .utils import codigo_corto

    while True:
        codigo = codigo_corto(prefijo)
        if not db.execute("SELECT 1 FROM codigos_qr WHERE codigo=?", (codigo,)).fetchone():
            break
    db.execute(
        "INSERT INTO codigos_qr (codigo, reserva_id, inscripcion_id, vigente_desde, vigente_hasta) VALUES (?,?,?,?,?)",
        (codigo, reserva_id, inscripcion_id, desde, hasta),
    )
    return codigo


def prefijo(nombre):
    letras = "".join(c for c in nombre.upper() if c.isalpha())
    return (letras[:3] or "CND").ljust(3, "X")


# ------------------------------------------------------------------ reservas
def reserva_dict(db, r, con_usuario=False):
    a = db.execute("SELECT id, nombre, imagen, cobro_adicional, valor_uso FROM amenidades WHERE id=?", (r["amenidad_id"],)).fetchone()
    q = db.execute("SELECT codigo, vigente_hasta FROM codigos_qr WHERE reserva_id=?", (r["id"],)).fetchone()
    d = {
        "id": r["id"], "fecha": r["fecha"], "hora_inicio": r["hora_inicio"], "hora_fin": r["hora_fin"],
        "personas": r["personas"], "estado": r["estado"],
        "costo": a["valor_uso"] if a["cobro_adicional"] else 0,
        "amenidad": {"id": a["id"], "nombre": a["nombre"], "imagen": a["imagen"]},
        "codigo": q["codigo"] if q else None, "vigente_hasta": q["vigente_hasta"] if q else None,
    }
    if con_usuario:
        u = db.execute("SELECT id, nombre, unidad FROM usuarios WHERE id=?", (r["usuario_id"],)).fetchone()
        d["usuario"] = {"id": u["id"], "nombre": u["nombre"], "unidad": u["unidad"]} if u else None
    return d


# -------------------------------------------------------------------- clases
def clase_dict(db, c, usuario=None):
    a = db.execute("SELECT id, nombre FROM amenidades WHERE id=?", (c["amenidad_id"],)).fetchone()
    i = db.execute("SELECT id, nombre FROM usuarios WHERE id=?", (c["instructor_id"],)).fetchone()
    inscritos = db.execute("SELECT COUNT(*) AS n FROM inscripciones WHERE clase_id=? AND estado='pagada'", (c["id"],)).fetchone()["n"]
    d = {
        "id": c["id"], "disciplina": c["disciplina"], "descripcion": c["descripcion"], "fecha": c["fecha"],
        "hora_inicio": c["hora_inicio"], "duracion_min": c["duracion_min"],
        "hora_fin": hhmm(mins(c["hora_inicio"]) + c["duracion_min"]),
        "cupo_max": c["cupo_max"], "inscritos": inscritos, "cupos_disponibles": max(c["cupo_max"] - inscritos, 0),
        "valor": c["valor"], "recaudo": c["valor"] * inscritos, "cupos_cerrados": bool(c["cupos_cerrados"]),
        "amenidad": {"id": a["id"], "nombre": a["nombre"]}, "instructor": {"id": i["id"], "nombre": i["nombre"]},
    }
    if usuario is not None:
        d["inscrito"] = bool(db.execute(
            "SELECT 1 FROM inscripciones WHERE clase_id=? AND usuario_id=? AND estado='pagada'", (c["id"], usuario["id"])).fetchone())
    return d
