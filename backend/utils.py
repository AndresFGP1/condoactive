"""Utilidades comunes: errores JSON, validación de datos y control de acceso."""
import re
import secrets
from datetime import date, datetime
from functools import wraps

from flask import g, session

from .db import get_db


class ApiError(Exception):
    def __init__(self, status, codigo, mensaje, campos=None):
        super().__init__(mensaje)
        self.status, self.codigo, self.mensaje, self.campos = status, codigo, mensaje, campos


def ahora():
    return datetime.now().replace(microsecond=0)


def hoy():
    return date.today()


def mins(hhmm):
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def hhmm(total):
    return f"{total // 60:02d}:{total % 60:02d}"


def codigo_corto(prefijo):
    return f"{prefijo}-{secrets.randbelow(900000) + 100000}"


TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


class Validador:
    """Valida y normaliza un diccionario JSON acumulando los errores por campo."""

    def __init__(self, datos):
        self.d = datos if isinstance(datos, dict) else {}
        self.errores, self.salida = {}, {}

    def _falla(self, campo, mensaje):
        self.errores[campo] = mensaje

    def _valor(self, campo, requerido, defecto):
        v = self.d.get(campo)
        if v is None or (isinstance(v, str) and not v.strip()):
            if requerido:
                self._falla(campo, "Este campo es obligatorio.")
            else:
                self.salida[campo] = defecto
            return None
        return v

    def texto(self, campo, minimo=1, maximo=120, requerido=True, defecto="", patron=None, mensaje=None):
        v = self._valor(campo, requerido, defecto)
        if v is None:
            return
        if not isinstance(v, str):
            return self._falla(campo, "Debe ser texto.")
        v = v.strip()
        if not minimo <= len(v) <= maximo:
            return self._falla(campo, f"Debe tener entre {minimo} y {maximo} caracteres.")
        if patron and not re.match(patron, v):
            return self._falla(campo, mensaje or "Formato no válido.")
        self.salida[campo] = v

    def entero(self, campo, minimo=0, maximo=10**9, requerido=True, defecto=0):
        v = self._valor(campo, requerido, defecto)
        if v is None:
            return
        if isinstance(v, bool) or not isinstance(v, (int, str)) or (isinstance(v, str) and not re.fullmatch(r"-?\d+", v.strip())):
            return self._falla(campo, "Debe ser un número entero.")
        v = int(v)
        if not minimo <= v <= maximo:
            return self._falla(campo, f"Debe estar entre {minimo} y {maximo}.")
        self.salida[campo] = v

    def opcion(self, campo, opciones, requerido=True, defecto=None):
        v = self._valor(campo, requerido, defecto)
        if v is None:
            return
        if v not in opciones:
            return self._falla(campo, "Valor no permitido. Opciones: " + ", ".join(opciones) + ".")
        self.salida[campo] = v

    def booleano(self, campo, requerido=False, defecto=False):
        v = self.d.get(campo)
        if v is None:
            if requerido:
                return self._falla(campo, "Este campo es obligatorio.")
            self.salida[campo] = defecto
            return
        if isinstance(v, bool):
            self.salida[campo] = v
        elif v in (0, 1):
            self.salida[campo] = bool(v)
        else:
            self._falla(campo, "Debe ser verdadero o falso.")

    def fecha(self, campo, requerido=True):
        v = self._valor(campo, requerido, None)
        if v is None:
            return
        try:
            self.salida[campo] = datetime.strptime(str(v), "%Y-%m-%d").date().isoformat()
        except ValueError:
            self._falla(campo, "Fecha no válida (formato AAAA-MM-DD).")

    def hora(self, campo, requerido=True):
        v = self._valor(campo, requerido, None)
        if v is None:
            return
        if not isinstance(v, str) or not TIME_RE.match(v):
            return self._falla(campo, "Hora no válida (formato HH:MM).")
        self.salida[campo] = v

    def listo(self):
        if self.errores:
            raise ApiError(422, "validacion", "Hay datos que debes corregir.", self.errores)
        return self.salida


def usuario_actual():
    return g.get("user")


def login_required(*roles):
    """Exige sesión iniciada y, opcionalmente, uno de los roles indicados."""

    def decorador(f):
        @wraps(f)
        def envoltura(*a, **k):
            uid = session.get("uid")
            if not uid:
                raise ApiError(401, "no_autenticado", "Inicia sesión para continuar.")
            u = get_db().execute("SELECT * FROM usuarios WHERE id = ?", (uid,)).fetchone()
            if u is None or u["estado"] == "inactivo":
                session.clear()
                raise ApiError(401, "no_autenticado", "Tu sesión ya no es válida.")
            if roles and u["rol"] not in roles:
                raise ApiError(403, "sin_permiso", "No tienes permiso para realizar esta acción.")
            g.user = u
            return f(*a, **k)

        return envoltura

    return decorador


def usuario_dict(u):
    return {"id": u["id"], "nombre": u["nombre"], "correo": u["correo"], "rol": u["rol"], "unidad": u["unidad"], "estado": u["estado"]}
