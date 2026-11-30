"""CRUD de amenidades (escritura solo para administradores)."""
from datetime import datetime, timedelta

from flask import Blueprint, g, jsonify, request

from ..db import get_db, transaction
from ..servicios import amenidad_dict, personas_por_hora, sql_bool
from ..utils import ApiError, Validador, ahora, hhmm, hoy, login_required, mins

bp = Blueprint("amenidades", __name__)


def _validar(datos, existente=None):
    base = dict(existente or {})
    base.update(datos if isinstance(datos, dict) else {})
    v = Validador(base)
    v.texto("nombre", 2, 60)
    v.texto("descripcion", 0, 300, requerido=False)
    v.opcion("imagen", ("tenis", "piscina", "gimnasio"), requerido=False, defecto="tenis")
    v.entero("aforo_max", 1, 500)
    v.hora("hora_apertura")
    v.hora("hora_cierre")
    if "hora_apertura" in v.salida and "hora_cierre" in v.salida and v.salida["hora_cierre"] <= v.salida["hora_apertura"]:
        v._falla("hora_cierre", "Debe ser posterior a la hora de apertura.")
    v.booleano("cobro_adicional")
    v.entero("valor_uso", 0, 10**7, requerido=False)
    v.booleano("permite_clases")
    v.booleano("activa", defecto=True)
    s = v.listo()
    if not s["cobro_adicional"]:
        s["valor_uso"] = 0
    return s


def _cargar(db, id_):
    a = db.execute("SELECT * FROM amenidades WHERE id=?", (id_,)).fetchone()
    if not a:
        raise ApiError(404, "no_encontrado", "La amenidad no existe.")
    return a


@bp.get("/amenidades")
@login_required()
def listar():
    db = get_db()
    todas = request.args.get("todas") == "1" and g.user["rol"] == "administrador"
    filas = db.execute("SELECT * FROM amenidades" + ("" if todas else " WHERE activa=1") + " ORDER BY nombre").fetchall()
    return jsonify({"amenidades": [amenidad_dict(db, a) for a in filas]})


@bp.get("/amenidades/<int:id_>")
@login_required()
def detalle(id_):
    db = get_db()
    a = _cargar(db, id_)
    if not a["activa"] and g.user["rol"] != "administrador":
        raise ApiError(404, "no_encontrado", "La amenidad no existe.")
    return jsonify({"amenidad": amenidad_dict(db, a)})


@bp.get("/amenidades/<int:id_>/disponibilidad")
@login_required()
def disponibilidad(id_):
    v = Validador({"fecha": request.args.get("fecha")})
    v.fecha("fecha")
    fecha = v.listo()["fecha"]
    db = get_db()
    a = _cargar(db, id_)
    ocupados = personas_por_hora(db, id_, fecha)
    limite = ahora().replace(minute=0, second=0)
    bloques = []
    for t in range(mins(a["hora_apertura"]), mins(a["hora_cierre"]), 60):
        inicio = datetime.fromisoformat(f"{fecha}T{hhmm(t)}")
        ocup = ocupados.get(t, 0)
        bloques.append({
            "hora_inicio": hhmm(t), "hora_fin": hhmm(t + 60), "ocupados": ocup,
            "libres": max(a["aforo_max"] - ocup, 0), "pasado": inicio < limite,
        })
    return jsonify({"amenidad_id": id_, "fecha": fecha, "aforo_max": a["aforo_max"], "bloques": bloques})


@bp.post("/amenidades")
@login_required("administrador")
def crear():
    s = _validar(request.get_json(silent=True))
    db = get_db()
    if db.execute("SELECT 1 FROM amenidades WHERE nombre=?", (s["nombre"],)).fetchone():
        raise ApiError(409, "duplicado", "Ya existe una amenidad con ese nombre.", {"nombre": "Ya existe una amenidad con ese nombre."})
    cur = db.execute(
        "INSERT INTO amenidades (nombre, descripcion, imagen, aforo_max, hora_apertura, hora_cierre, cobro_adicional, valor_uso, permite_clases, activa) "
        "VALUES (?,?,?,?,?,?,?,?,?,?)",
        (s["nombre"], s["descripcion"], s["imagen"], s["aforo_max"], s["hora_apertura"], s["hora_cierre"],
         sql_bool(s["cobro_adicional"]), s["valor_uso"], sql_bool(s["permite_clases"]), sql_bool(s["activa"])),
    )
    return jsonify({"amenidad": amenidad_dict(db, _cargar(db, cur.lastrowid))}), 201


@bp.put("/amenidades/<int:id_>")
@login_required("administrador")
def actualizar(id_):
    db = get_db()
    actual = _cargar(db, id_)
    existente = {k: actual[k] for k in actual.keys()}
    s = _validar(request.get_json(silent=True), existente)
    if db.execute("SELECT 1 FROM amenidades WHERE nombre=? AND id<>?", (s["nombre"], id_)).fetchone():
        raise ApiError(409, "duplicado", "Ya existe una amenidad con ese nombre.", {"nombre": "Ya existe una amenidad con ese nombre."})
    db.execute(
        "UPDATE amenidades SET nombre=?, descripcion=?, imagen=?, aforo_max=?, hora_apertura=?, hora_cierre=?, cobro_adicional=?, valor_uso=?, permite_clases=?, activa=? WHERE id=?",
        (s["nombre"], s["descripcion"], s["imagen"], s["aforo_max"], s["hora_apertura"], s["hora_cierre"],
         sql_bool(s["cobro_adicional"]), s["valor_uso"], sql_bool(s["permite_clases"]), sql_bool(s["activa"]), id_),
    )
    return jsonify({"amenidad": amenidad_dict(db, _cargar(db, id_))})


@bp.delete("/amenidades/<int:id_>")
@login_required("administrador")
def eliminar(id_):
    db = get_db()
    _cargar(db, id_)
    uso = db.execute(
        "SELECT (SELECT COUNT(*) FROM reservas WHERE amenidad_id=?) + (SELECT COUNT(*) FROM clases WHERE amenidad_id=?) AS n", (id_, id_)
    ).fetchone()["n"]
    if uso:
        raise ApiError(409, "en_uso", "La amenidad tiene reservas o clases asociadas. Desactívala en lugar de eliminarla.")
    db.execute("DELETE FROM amenidades WHERE id=?", (id_,))
    return jsonify({"ok": True})
