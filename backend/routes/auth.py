"""Sesiones: inicio y cierre de sesión y consulta del usuario autenticado."""
import secrets
import time

from flask import Blueprint, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from ..db import get_db
from ..utils import ApiError, Validador, login_required, usuario_dict
from flask import g

bp = Blueprint("auth", __name__)
_INTENTOS = {}  # (ip, correo) -> [fallos, inicio]
MAX_FALLOS, VENTANA = 5, 300
_HASH_FALSO = generate_password_hash("contraseña-inexistente")


def _bloqueado(clave):
    reg = _INTENTOS.get(clave)
    if reg and time.time() - reg[1] > VENTANA:
        _INTENTOS.pop(clave, None)
        return False
    return bool(reg and reg[0] >= MAX_FALLOS)


@bp.post("/auth/login")
def login():
    v = Validador(request.get_json(silent=True))
    v.texto("correo", 3, 120)
    v.texto("password", 1, 128)
    datos = v.listo()
    clave = (request.remote_addr, datos["correo"].lower())
    if _bloqueado(clave):
        raise ApiError(429, "demasiados_intentos", "Demasiados intentos fallidos. Espera unos minutos e inténtalo de nuevo.")
    db = get_db()
    u = db.execute("SELECT * FROM usuarios WHERE correo = ?", (datos["correo"],)).fetchone()
    ok = check_password_hash(u["password_hash"] if u else _HASH_FALSO, datos["password"])
    if not u or not ok:
        reg = _INTENTOS.setdefault(clave, [0, time.time()])
        reg[0] += 1
        raise ApiError(401, "credenciales", "Correo o contraseña incorrectos.")
    if u["estado"] == "inactivo":
        raise ApiError(403, "cuenta_inactiva", "Tu cuenta está inactiva. Contacta al administrador.")
    _INTENTOS.pop(clave, None)
    if u["estado"] == "pendiente":
        db.execute("UPDATE usuarios SET estado='activo' WHERE id=?", (u["id"],))
        u = db.execute("SELECT * FROM usuarios WHERE id=?", (u["id"],)).fetchone()
    session.clear()
    session.permanent = True
    session["uid"] = u["id"]
    session["csrf"] = secrets.token_urlsafe(24)
    return jsonify({"usuario": usuario_dict(u), "csrf": session["csrf"]})


@bp.post("/auth/logout")
def logout():
    session.clear()
    return jsonify({"ok": True})


@bp.get("/auth/me")
@login_required()
def me():
    return jsonify({"usuario": usuario_dict(g.user), "csrf": session.get("csrf")})


@bp.get("/auth/sesion")
def sesion():
    """Indica si hay una sesión activa sin devolver error (lo usa la pantalla de ingreso)."""
    uid = session.get("uid")
    u = get_db().execute("SELECT * FROM usuarios WHERE id = ?", (uid,)).fetchone() if uid else None
    if u is None or u["estado"] == "inactivo":
        return jsonify({"autenticado": False})
    return jsonify({"autenticado": True, "usuario": usuario_dict(u)})
