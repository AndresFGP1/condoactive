"""Pago e inscripción a clases (la pasarela de pago es una simulación)."""
import secrets
from datetime import datetime

from flask import Blueprint, g, jsonify, request

from ..db import get_db, transaction
from ..servicios import clase_dict, crear_codigo, ventana_pase
from ..utils import ApiError, Validador, ahora, hhmm, login_required, mins

bp = Blueprint("pagos", __name__)
BANCOS = ("Bancolombia", "Davivienda", "Banco de Bogotá", "BBVA")
PREFIJOS = {"PSE": "PSE", "Tarjeta": "TC", "Nequi": "NQ"}


def pago_dict(db, p):
    c = db.execute(
        "SELECT c.*, i.usuario_id FROM clases c JOIN inscripciones i ON i.clase_id=c.id WHERE i.id=?", (p["inscripcion_id"],)
    ).fetchone()
    q = db.execute("SELECT codigo FROM codigos_qr WHERE inscripcion_id=?", (p["inscripcion_id"],)).fetchone()
    return {
        "id": p["id"], "referencia": p["referencia"], "valor": p["valor"], "metodo": p["metodo"], "banco": p["banco"],
        "estado": p["estado"], "creado_en": p["creado_en"], "codigo": q["codigo"] if q else None,
        "clase": clase_dict(db, c),
    }


@bp.get("/pagos")
@login_required("residente", "administrador")
def listar():
    db = get_db()
    base = "SELECT p.* FROM pagos_clase p JOIN inscripciones i ON i.id = p.inscripcion_id"
    if g.user["rol"] == "residente":
        filas = db.execute(base + " WHERE i.usuario_id = ? ORDER BY p.id DESC", (g.user["id"],)).fetchall()
    else:
        filas = db.execute(base + " ORDER BY p.id DESC").fetchall()
    return jsonify({"pagos": [pago_dict(db, p) for p in filas]})


@bp.post("/pagos")
@login_required("residente")
def pagar():
    v = Validador(request.get_json(silent=True))
    v.entero("clase_id", 1)
    v.opcion("metodo", tuple(PREFIJOS))
    v.opcion("banco", BANCOS, requerido=False)
    v.texto("documento", 6, 15, requerido=False, patron=r"^[0-9.]+$", mensaje="Solo números y puntos (entre 6 y 15 caracteres).")
    s = v.listo()
    if s["metodo"] == "PSE":
        faltan = {k: "Este campo es obligatorio para pagos por PSE." for k in ("banco", "documento") if not s.get(k)}
        if faltan:
            raise ApiError(422, "validacion", "Hay datos que debes corregir.", faltan)
    db = get_db()
    with transaction(db):
        c = db.execute("SELECT * FROM clases WHERE id=?", (s["clase_id"],)).fetchone()
        if not c:
            raise ApiError(404, "no_encontrado", "La clase no existe.")
        if datetime.fromisoformat(f"{c['fecha']}T{c['hora_inicio']}") < ahora():
            raise ApiError(409, "clase_pasada", "La clase ya comenzó o terminó.")
        if c["cupos_cerrados"]:
            raise ApiError(409, "cupos_cerrados", "El instructor cerró los cupos de esta clase.")
        previa = db.execute("SELECT 1 FROM inscripciones WHERE clase_id=? AND usuario_id=?", (c["id"], g.user["id"])).fetchone()
        if previa:
            raise ApiError(409, "ya_inscrito", "Ya estás inscrito en esta clase.")
        inscritos = db.execute("SELECT COUNT(*) AS n FROM inscripciones WHERE clase_id=? AND estado='pagada'", (c["id"],)).fetchone()["n"]
        if inscritos >= c["cupo_max"]:
            raise ApiError(409, "clase_llena", "La clase ya no tiene cupos disponibles.")
        ins = db.execute("INSERT INTO inscripciones (clase_id, usuario_id) VALUES (?,?)", (c["id"], g.user["id"])).lastrowid
        while True:
            ref = f"{PREFIJOS[s['metodo']]}-{secrets.randbelow(900000) + 100000}"
            if not db.execute("SELECT 1 FROM pagos_clase WHERE referencia=?", (ref,)).fetchone():
                break
        pago = db.execute(
            "INSERT INTO pagos_clase (inscripcion_id, valor, metodo, banco, referencia) VALUES (?,?,?,?,?)",
            (ins, c["valor"], s["metodo"], s.get("banco"), ref),
        ).lastrowid
        fin = hhmm(mins(c["hora_inicio"]) + c["duracion_min"])
        desde, hasta = ventana_pase(c["fecha"], c["hora_inicio"], fin)
        crear_codigo(db, "CLS", desde, hasta, inscripcion_id=ins)
    p = db.execute("SELECT * FROM pagos_clase WHERE id=?", (pago,)).fetchone()
    return jsonify({"pago": pago_dict(db, p)}), 201
