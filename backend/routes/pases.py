"""Pases de acceso (códigos) del residente y validación en el punto de control."""
from flask import Blueprint, g, jsonify, request

from ..db import get_db
from ..servicios import estado_pase
from ..utils import ApiError, Validador, ahora, hhmm, login_required, mins

bp = Blueprint("pases", __name__)

CONSULTA = """
SELECT q.id AS qid, q.codigo, q.vigente_desde, q.vigente_hasta,
       'reserva' AS tipo, a.nombre AS titulo, r.fecha, r.hora_inicio, r.hora_fin, r.estado = 'cancelada' AS cancelado,
       u.id AS uid, u.nombre AS titular, u.unidad
FROM codigos_qr q JOIN reservas r ON r.id = q.reserva_id
     JOIN amenidades a ON a.id = r.amenidad_id JOIN usuarios u ON u.id = r.usuario_id
UNION ALL
SELECT q.id, q.codigo, q.vigente_desde, q.vigente_hasta,
       'clase', c.disciplina, c.fecha, c.hora_inicio, c.hora_inicio, i.estado = 'cancelada',
       u.id, u.nombre, u.unidad
FROM codigos_qr q JOIN inscripciones i ON i.id = q.inscripcion_id
     JOIN clases c ON c.id = i.clase_id JOIN usuarios u ON u.id = i.usuario_id
"""


def _fila_dict(f):
    d = {
        "codigo": f["codigo"], "tipo": f["tipo"], "titulo": f["titulo"], "fecha": f["fecha"],
        "hora_inicio": f["hora_inicio"], "vigente_desde": f["vigente_desde"], "vigente_hasta": f["vigente_hasta"],
        "titular": f["titular"], "unidad": f["unidad"],
        "estado": estado_pase(f["vigente_desde"], f["vigente_hasta"], bool(f["cancelado"])),
    }
    d["hora_fin"] = f["hora_fin"] if f["tipo"] == "reserva" else None
    return d


def _buscar(db, codigo):
    return db.execute(f"SELECT * FROM ({CONSULTA}) WHERE codigo = ?", (codigo,)).fetchone()


@bp.get("/pases")
@login_required("residente")
def listar():
    db = get_db()
    filas = db.execute(f"SELECT * FROM ({CONSULTA}) WHERE uid = ? ORDER BY fecha, hora_inicio", (g.user["id"],)).fetchall()
    pases = [_fila_dict(f) for f in filas]
    pases = [p for p in pases if p["estado"] in ("activo", "programado")]
    return jsonify({"pases": pases})


@bp.get("/pases/<codigo>")
@login_required("residente")
def detalle(codigo):
    f = _buscar(get_db(), codigo.upper())
    if not f or f["uid"] != g.user["id"]:
        raise ApiError(404, "no_encontrado", "El pase no existe.")
    return jsonify({"pase": _fila_dict(f)})


@bp.post("/acceso/validar")
@login_required("instructor", "administrador")
def validar():
    v = Validador(request.get_json(silent=True))
    v.texto("codigo", 3, 40, patron=r"^[A-Za-z0-9\-]+$", mensaje="El código solo lleva letras, números y guion.")
    codigo = v.listo()["codigo"].upper()
    db = get_db()
    f = _buscar(db, codigo)
    if not f:
        resultado, mensaje = "invalido", "El código no existe."
    else:
        estado = estado_pase(f["vigente_desde"], f["vigente_hasta"], bool(f["cancelado"]))
        if estado == "cancelado":
            resultado, mensaje = "cancelado", "La reserva fue cancelada."
        elif estado == "vencido":
            resultado, mensaje = "vencido", "El pase está vencido."
        elif estado == "programado":
            resultado, mensaje = "vencido", "El pase aún no está vigente (se activa 30 minutos antes)."
        else:
            resultado, mensaje = "permitido", "Acceso permitido."
    db.execute(
        "INSERT INTO ingresos (codigo_qr_id, codigo_leido, validado_por, resultado) VALUES (?,?,?,?)",
        (f["qid"] if f else None, codigo, g.user["id"], resultado),
    )
    detalle = _fila_dict(f) if f else None
    return jsonify({"resultado": resultado, "permitido": resultado == "permitido", "mensaje": mensaje, "pase": detalle})


@bp.get("/acceso/historial")
@login_required("instructor", "administrador")
def historial():
    db = get_db()
    try:
        limite = max(1, min(int(request.args.get("limite", 20)), 100))
    except ValueError:
        limite = 20
    filas = db.execute(
        "SELECT g.id, g.codigo_leido, g.resultado, g.creado_en, p.titular, p.titulo FROM ingresos g "
        f"LEFT JOIN ({CONSULTA}) p ON p.qid = g.codigo_qr_id ORDER BY g.id DESC LIMIT ?", (limite,)
    ).fetchall()
    return jsonify({"ingresos": [dict(f) for f in filas]})
