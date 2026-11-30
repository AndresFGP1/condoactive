"""Reservas de amenidades por parte de los residentes."""
from datetime import datetime, timedelta

from flask import Blueprint, g, jsonify, request

from ..db import get_db, transaction
from ..servicios import crear_codigo, personas_por_hora, prefijo, reserva_dict, ventana_pase
from ..utils import ApiError, Validador, ahora, hhmm, hoy, login_required, mins

bp = Blueprint("reservas", __name__)


def _cargar(db, id_):
    r = db.execute("SELECT * FROM reservas WHERE id=?", (id_,)).fetchone()
    if not r:
        raise ApiError(404, "no_encontrado", "La reserva no existe.")
    if g.user["rol"] != "administrador" and r["usuario_id"] != g.user["id"]:
        raise ApiError(404, "no_encontrado", "La reserva no existe.")
    return r


@bp.get("/reservas")
@login_required("residente", "administrador")
def listar():
    db = get_db()
    sql, args = "SELECT * FROM reservas WHERE 1=1", []
    if g.user["rol"] == "residente":
        sql += " AND usuario_id=?"
        args.append(g.user["id"])
    if request.args.get("proximas") == "1":
        sql += " AND estado='confirmada' AND (fecha > ? OR (fecha = ? AND hora_fin > ?))"
        n = ahora()
        args += [n.date().isoformat(), n.date().isoformat(), n.strftime("%H:%M")]
    sql += " ORDER BY fecha, hora_inicio"
    try:
        limite = max(1, min(int(request.args.get("limite", 100)), 200))
    except ValueError:
        limite = 100
    filas = db.execute(sql + " LIMIT ?", (*args, limite)).fetchall()
    con_usuario = g.user["rol"] == "administrador"
    return jsonify({"reservas": [reserva_dict(db, r, con_usuario) for r in filas]})


@bp.get("/reservas/<int:id_>")
@login_required("residente", "administrador")
def detalle(id_):
    db = get_db()
    return jsonify({"reserva": reserva_dict(db, _cargar(db, id_), g.user["rol"] == "administrador")})


@bp.post("/reservas")
@login_required("residente")
def crear():
    v = Validador(request.get_json(silent=True))
    v.entero("amenidad_id", 1)
    v.fecha("fecha")
    v.hora("hora_inicio")
    v.entero("duracion", 1, 4, requerido=False, defecto=1)
    v.entero("personas", 1, 500)
    s = v.listo()
    if not s["hora_inicio"].endswith(":00"):
        raise ApiError(422, "validacion", "Hay datos que debes corregir.", {"hora_inicio": "Las reservas inician en horas exactas (por ejemplo 18:00)."})
    fecha = datetime.fromisoformat(s["fecha"]).date()
    if fecha > hoy() + timedelta(days=30):
        raise ApiError(422, "validacion", "Hay datos que debes corregir.", {"fecha": "Solo puedes reservar con hasta 30 días de anticipación."})
    db = get_db()
    with transaction(db):
        a = db.execute("SELECT * FROM amenidades WHERE id=?", (s["amenidad_id"],)).fetchone()
        if not a or not a["activa"]:
            raise ApiError(404, "no_encontrado", "La amenidad no existe o no está disponible.")
        ini = mins(s["hora_inicio"])
        fin = ini + 60 * s["duracion"]
        if ini < mins(a["hora_apertura"]) or fin > mins(a["hora_cierre"]):
            raise ApiError(422, "validacion", "Hay datos que debes corregir.", {"hora_inicio": f"La amenidad opera de {a['hora_apertura']} a {a['hora_cierre']}."})
        if datetime.fromisoformat(f"{s['fecha']}T{s['hora_inicio']}") < ahora().replace(minute=0, second=0):
            raise ApiError(422, "validacion", "Hay datos que debes corregir.", {"hora_inicio": "Ese horario ya pasó."})
        if s["personas"] > a["aforo_max"]:
            raise ApiError(422, "validacion", "Hay datos que debes corregir.", {"personas": f"El aforo máximo es de {a['aforo_max']} personas."})
        ocup = personas_por_hora(db, a["id"], s["fecha"])
        for t in range(ini, fin, 60):
            if ocup.get(t, 0) + s["personas"] > a["aforo_max"]:
                libres = max(a["aforo_max"] - ocup.get(t, 0), 0)
                raise ApiError(409, "aforo_completo", f"No hay cupo suficiente a las {hhmm(t)}: quedan {libres} lugares de {a['aforo_max']}.")
        propio = db.execute(
            "SELECT 1 FROM reservas WHERE usuario_id=? AND fecha=? AND estado='confirmada' AND hora_inicio<? AND hora_fin>?",
            (g.user["id"], s["fecha"], hhmm(fin), s["hora_inicio"]),
        ).fetchone()
        if propio:
            raise ApiError(409, "reserva_superpuesta", "Ya tienes otra reserva en ese horario.")
        cur = db.execute(
            "INSERT INTO reservas (usuario_id, amenidad_id, fecha, hora_inicio, hora_fin, personas) VALUES (?,?,?,?,?,?)",
            (g.user["id"], a["id"], s["fecha"], s["hora_inicio"], hhmm(fin), s["personas"]),
        )
        desde, hasta = ventana_pase(s["fecha"], s["hora_inicio"], hhmm(fin))
        crear_codigo(db, prefijo(a["nombre"]), desde, hasta, reserva_id=cur.lastrowid)
    r = db.execute("SELECT * FROM reservas WHERE id=?", (cur.lastrowid,)).fetchone()
    return jsonify({"reserva": reserva_dict(db, r)}), 201


@bp.delete("/reservas/<int:id_>")
@login_required("residente", "administrador")
def cancelar(id_):
    db = get_db()
    r = _cargar(db, id_)
    if r["estado"] == "cancelada":
        raise ApiError(409, "ya_cancelada", "La reserva ya estaba cancelada.")
    db.execute("UPDATE reservas SET estado='cancelada' WHERE id=?", (id_,))
    return jsonify({"reserva": reserva_dict(db, db.execute("SELECT * FROM reservas WHERE id=?", (id_,)).fetchone())})
