"""CondoActive · API REST (Flask + SQLite) que también sirve el frontend estático."""
import os
import secrets
from datetime import timedelta

from flask import Flask, jsonify, request, send_from_directory, session

from . import db as basedatos
from .utils import ApiError

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRONTEND = os.path.join(RAIZ, "frontend")
METODOS_ESCRITURA = ("POST", "PUT", "PATCH", "DELETE")


def create_app(config=None):
    app = Flask(__name__, static_folder=None)
    app.config.update(
        DATABASE=os.environ.get("CONDOACTIVE_DB", os.path.join(RAIZ, "backend", "data", "condoactive.db")),
        SECRET_KEY=os.environ.get("CONDOACTIVE_SECRET", "clave-solo-para-desarrollo-cambiala"),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("CONDOACTIVE_HTTPS") == "1",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
        JSON_AS_ASCII=False,
        SEED_DEMO=os.environ.get("CONDOACTIVE_SEED_DEMO", "1") == "1",
    )
    if config:
        app.config.update(config)
    os.makedirs(os.path.dirname(app.config["DATABASE"]) or ".", exist_ok=True)
    app.json.ensure_ascii = False

    # --- base de datos: crear esquema y, si está vacía, cargar datos de demostración
    conn = basedatos.connect(app.config["DATABASE"])
    basedatos.init_schema(conn)
    if app.config["SEED_DEMO"] and conn.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0] == 0:
        from .seed import cargar_demo

        cargar_demo(conn)
    conn.close()
    app.teardown_appcontext(basedatos.close_db)

    # --- recursos del API
    from .routes import admin, amenidades, auth, clases, pagos, pases, reservas, usuarios

    for modulo in (auth, amenidades, reservas, clases, pagos, pases, usuarios, admin):
        app.register_blueprint(modulo.bp, url_prefix="/api")

    @app.get("/api/salud")
    def salud():
        return jsonify({"estado": "ok", "servicio": "CondoActive API"})

    @app.get("/api")
    def indice():
        rutas = sorted(
            {(r.rule, m) for r in app.url_map.iter_rules() if r.rule.startswith("/api") for m in r.methods if m in ("GET", "POST", "PUT", "PATCH", "DELETE")}
        )
        return jsonify({"servicio": "CondoActive API", "version": "1.0", "rutas": [{"metodo": m, "ruta": r} for r, m in rutas]})

    # --- seguridad
    @app.before_request
    def proteger_csrf():
        if request.method in METODOS_ESCRITURA and request.path.startswith("/api/") and request.path != "/api/auth/login":
            esperado = session.get("csrf", "")
            if not esperado or not secrets.compare_digest(esperado, request.headers.get("X-CSRF-Token", "")):
                raise ApiError(403, "csrf", "Falta o no es válido el token de seguridad. Recarga la página e inicia sesión de nuevo.")

    @app.after_request
    def cabeceras(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "same-origin"
        resp.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
            "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
        )
        if request.path.startswith("/api"):
            resp.headers["Cache-Control"] = "no-store"
        elif request.path.endswith((".html", ".js", ".css")) or request.path == "/":
            resp.headers["Cache-Control"] = "no-cache"
        return resp

    # --- errores en formato JSON
    @app.errorhandler(ApiError)
    def api_error(e):
        cuerpo = {"error": {"codigo": e.codigo, "mensaje": e.mensaje}}
        if e.campos:
            cuerpo["error"]["campos"] = e.campos
        return jsonify(cuerpo), e.status

    @app.errorhandler(404)
    def no_encontrado(_e):
        if request.path.startswith("/api"):
            return jsonify({"error": {"codigo": "no_encontrado", "mensaje": "El recurso solicitado no existe."}}), 404
        return send_from_directory(FRONTEND, "404.html"), 404

    @app.errorhandler(405)
    def metodo_no_permitido(_e):
        return jsonify({"error": {"codigo": "metodo_no_permitido", "mensaje": "Método no permitido para este recurso."}}), 405

    @app.errorhandler(Exception)
    def error_inesperado(e):
        from werkzeug.exceptions import HTTPException

        if isinstance(e, HTTPException):
            return jsonify({"error": {"codigo": "http_" + str(e.code), "mensaje": e.description}}), e.code
        app.logger.exception(e)
        return jsonify({"error": {"codigo": "error_interno", "mensaje": "Ocurrió un error inesperado en el servidor."}}), 500

    # --- frontend estático
    @app.get("/")
    def inicio():
        return send_from_directory(FRONTEND, "index.html")

    @app.get("/<path:ruta>")
    def estaticos(ruta):
        return send_from_directory(FRONTEND, ruta)

    return app
