"""CRUD de clases (instructores y administradores) y consulta para residentes."""
from datetime import datetime

from flask import Blueprint, g, jsonify, request

from ..db import get_db
from ..servicios import clase_dict
from ..utils import ApiError, Validador, ahora, hoy, login_required

bp = Blueprint("clases", __name__)


def _cargar(db, id_, propia=False):
    c = db.execute("SELECT * FROM clases WHERE id=?", (id_,)).fetchone()
    if not c:
        raise ApiError(404, "no_encontrado", "La clase no existe.")
    if propia and g.user["rol"] == "instructor" and c["instructor_id"] != g.user["id"]:
        raise ApiError(403, "sin_permiso", "Solo puedes gestionar tus propias clases.")
    return c


def _validar(db, datos, existente=None):
    base = dict(existente or {})
    base.update(datos if isinstance(datos, dict) else {})
    v = Validador(base)
    v.entero("amenidad_id", 1)
    v.texto("disciplina", 2, 80)
    v.texto("descripcion", 0, 300, requerido=False)
    v.fecha("fecha")
    v.hora("hora_inicio")
    v.entero("duracion_min", 30, 240, requerido=False, defecto=60)
    v.entero("cupo_max", 1, 500)
    v.entero("valor", 0, 10**7)
    s = v.listo()
    campos = {}
    a = db.execute("SELECT * FROM amenidades WHERE id=?", (s["amenidad_id"],)).fetchone()
    if not a or not a["activa"]:
        campos["amenidad_id"] = "La amenidad no existe o está inactiva."
    elif not a["permite_clases"]:
        campos["amenidad_id"] = "Esta amenidad no admite clases."
    elif s["cupo_max"] > a["aforo_max"]:
        campos["cupo_max"] = f"No puede superar el aforo de la amenidad ({a['aforo_max']})."
    if existente is None and datetime.fromisoformat(f"{s['fecha']}T{s['hora_inicio']}") < ahora():
        campos["fecha"] = "La clase debe programarse a futuro."
    if campos:
        raise ApiError(422, "validacion", "Hay datos que debes corregir.", campos)
    return s


@bp.get("/clases")
@login_required()
def listar():
    db = get_db()
    sql, args = "SELECT * FROM clases WHERE 1=1", []
    rol = g.user["rol"]
    if rol == "instructor" or (rol == "administrador" and request.args.get("mias") == "1"):
        sql += " AND instructor_id=?"
        args.append(g.user["id"])
    elif rol == "residente":
        n = ahora()
        sql += " AND (fecha > ? OR (fecha = ? AND hora_inicio >= ?))"
        args += [n.date().isoformat(), n.date().isoformat(), n.strftime("%H:%M")]
    sql += " ORDER BY fecha, hora_inicio"
    filas = db.execute(sql, args).fetchall()
    return jsonify({"clases": [clase_dict(db, c, g.user) for c in filas]})


@bp.get("/clases/<int:id_>")
@login_required()
def detalle(id_):
    db = get_db()
    return jsonify({"clase": clase_dict(db, _cargar(db, id_), g.user)})


@bp.post("/clases")
@login_required("instructor", "administrador")
def crear():
    db = get_db()
    s = _validar(db, request.get_json(silent=True))
    cur = db.execute(
        "INSERT INTO clases (amenidad_id, instructor_id, disciplina, descripcion, fecha, hora_inicio, duracion_min, cupo_max, valor) VALUES (?,?,?,?,?,?,?,?,?)",
        (s["amenidad_id"], g.user["id"], s["disciplina"], s["descripcion"], s["fecha"], s["hora_inicio"], s["duracion_min"], s["cupo_max"], s["valor"]),
    )
    return jsonify({"clase": clase_dict(db, _cargar(db, cur.lastrowid), g.user)}), 201


@bp.put("/clases/<int:id_>")
@login_required("instructor", "administrador")
def actualizar(id_):
    db = get_db()
    c = _cargar(db, id_, propia=True)
    s = _validar(db, request.get_json(silent=True), {k: c[k] for k in c.keys()})
    inscritos = db.execute("SELECT COUNT(*) AS n FROM inscripciones WHERE clase_id=? AND estado='pagada'", (id_,)).fetchone()["n"]
    if s["cupo_max"] < inscritos:
        raise ApiError(422, "validacion", "Hay datos que debes corregir.", {"cupo_max": f"Ya hay {inscritos} inscritos; el cupo no puede ser menor."})
    db.execute(
        "UPDATE clases SET amenidad_id=?, disciplina=?, descripcion=?, fecha=?, hora_inicio=?, duracion_min=?, cupo_max=?, valor=? WHERE id=?",
        (s["amenidad_id"], s["disciplina"], s["descripcion"], s["fecha"], s["hora_inicio"], s["duracion_min"], s["cupo_max"], s["valor"], id_),
    )
    return jsonify({"clase": clase_dict(db, _cargar(db, id_), g.user)})


@bp.patch("/clases/<int:id_>")
@login_required("instructor", "administrador")
def cambiar_cupos(id_):
    db = get_db()
    _cargar(db, id_, propia=True)
    v = Validador(request.get_json(silent=True))
    v.booleano("cupos_cerrados", requerido=True)
    s = v.listo()
    db.execute("UPDATE clases SET cupos_cerrados=? WHERE id=?", (1 if s["cupos_cerrados"] else 0, id_))
    return jsonify({"clase": clase_dict(db, _cargar(db, id_), g.user)})


@bp.delete("/clases/<int:id_>")
@login_required("instructor", "administrador")
def eliminar(id_):
    db = get_db()
    _cargar(db, id_, propia=True)
    if db.execute("SELECT 1 FROM inscripciones WHERE clase_id=?", (id_,)).fetchone():
        raise ApiError(409, "con_inscritos", "La clase tiene inscritos. Cierra los cupos en lugar de eliminarla.")
    db.execute("DELETE FROM clases WHERE id=?", (id_,))
    return jsonify({"ok": True})
