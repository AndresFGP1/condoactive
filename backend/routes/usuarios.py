"""CRUD de usuarios (solo administradores)."""
import secrets

from flask import Blueprint, g, jsonify, request
from werkzeug.security import generate_password_hash

from ..db import get_db
from ..utils import ApiError, Validador, login_required, usuario_dict

bp = Blueprint("usuarios", __name__)
ROLES = ("residente", "instructor", "administrador")
CORREO = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


def _cargar(db, id_):
    u = db.execute("SELECT * FROM usuarios WHERE id=?", (id_,)).fetchone()
    if not u:
        raise ApiError(404, "no_encontrado", "El usuario no existe.")
    return u


@bp.get("/usuarios")
@login_required("administrador")
def listar():
    db = get_db()
    rol = request.args.get("rol")
    filas = db.execute("SELECT * FROM usuarios" + (" WHERE rol=?" if rol in ROLES else "") + " ORDER BY nombre",
                       (rol,) if rol in ROLES else ()).fetchall()
    return jsonify({"usuarios": [usuario_dict(u) for u in filas]})


@bp.get("/usuarios/<int:id_>")
@login_required("administrador")
def detalle(id_):
    return jsonify({"usuario": usuario_dict(_cargar(get_db(), id_))})


@bp.post("/usuarios")
@login_required("administrador")
def crear():
    v = Validador(request.get_json(silent=True))
    v.texto("nombre", 2, 80)
    v.texto("correo", 5, 120, patron=CORREO, mensaje="Escribe un correo válido (nombre@dominio.co).")
    v.opcion("rol", ROLES)
    v.texto("unidad", 0, 20, requerido=False, defecto=None)
    s = v.listo()
    db = get_db()
    if db.execute("SELECT 1 FROM usuarios WHERE correo=?", (s["correo"],)).fetchone():
        raise ApiError(409, "duplicado", "Ya existe un usuario con ese correo.", {"correo": "Ya existe un usuario con ese correo."})
    temporal = secrets.token_urlsafe(9)
    cur = db.execute(
        "INSERT INTO usuarios (nombre, correo, password_hash, rol, unidad, estado) VALUES (?,?,?,?,?,'pendiente')",
        (s["nombre"], s["correo"], generate_password_hash(temporal), s["rol"], s["unidad"]),
    )
    return jsonify({"usuario": usuario_dict(_cargar(db, cur.lastrowid)), "password_temporal": temporal}), 201


@bp.put("/usuarios/<int:id_>")
@login_required("administrador")
def actualizar(id_):
    db = get_db()
    u = _cargar(db, id_)
    base = {k: u[k] for k in ("nombre", "correo", "rol", "unidad", "estado")}
    base.update(request.get_json(silent=True) or {})
    v = Validador(base)
    v.texto("nombre", 2, 80)
    v.texto("correo", 5, 120, patron=CORREO, mensaje="Escribe un correo válido (nombre@dominio.co).")
    v.opcion("rol", ROLES)
    v.opcion("estado", ("activo", "pendiente", "inactivo"))
    v.texto("unidad", 0, 20, requerido=False, defecto=None)
    s = v.listo()
    if id_ == g.user["id"] and (s["rol"] != u["rol"] or s["estado"] == "inactivo"):
        raise ApiError(409, "no_permitido", "No puedes cambiar tu propio rol ni desactivarte.")
    if db.execute("SELECT 1 FROM usuarios WHERE correo=? AND id<>?", (s["correo"], id_)).fetchone():
        raise ApiError(409, "duplicado", "Ya existe un usuario con ese correo.", {"correo": "Ya existe un usuario con ese correo."})
    db.execute("UPDATE usuarios SET nombre=?, correo=?, rol=?, unidad=?, estado=? WHERE id=?",
               (s["nombre"], s["correo"], s["rol"], s["unidad"], s["estado"], id_))
    return jsonify({"usuario": usuario_dict(_cargar(db, id_))})


@bp.delete("/usuarios/<int:id_>")
@login_required("administrador")
def eliminar(id_):
    db = get_db()
    _cargar(db, id_)
    if id_ == g.user["id"]:
        raise ApiError(409, "no_permitido", "No puedes eliminar tu propia cuenta.")
    if db.execute("SELECT 1 FROM clases WHERE instructor_id=?", (id_,)).fetchone():
        raise ApiError(409, "en_uso", "El usuario tiene clases a su cargo. Desactívalo en lugar de eliminarlo.")
    db.execute("DELETE FROM usuarios WHERE id=?", (id_,))
    return jsonify({"ok": True})
