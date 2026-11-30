"""Datos de demostración. Uso: python -m backend.seed [--reiniciar]"""
import argparse
import os
from datetime import datetime, timedelta

from werkzeug.security import generate_password_hash

from . import db as basedatos
from .servicios import crear_codigo, prefijo, ventana_pase
from .utils import ahora, hhmm, mins

METODO_HASH = os.environ.get("CONDOACTIVE_HASH", "scrypt")

CUENTAS = [
    ("Mariana López", "admin@condominio.co", "Admin12345", "administrador", None, "activo"),
    ("Carlos Ruiz", "instructor@condominio.co", "Instructor123", "instructor", None, "activo"),
    ("Laura Gómez", "residente@condominio.co", "Residente123", "residente", "Apto 502", "activo"),
    ("Camila Torres", "camila@condominio.co", "Residente123", "residente", "Apto 410", "activo"),
    ("Andrés Pérez", "andres@condominio.co", "Residente123", "residente", "Apto 301", "pendiente"),
]


def _reserva(db, uid, amenidad, fecha, ini_min, dur, personas):
    fin = hhmm(ini_min + 60 * dur)
    ini = hhmm(ini_min)
    cur = db.execute(
        "INSERT INTO reservas (usuario_id, amenidad_id, fecha, hora_inicio, hora_fin, personas) VALUES (?,?,?,?,?,?)",
        (uid, amenidad["id"], fecha, ini, fin, personas),
    )
    desde, hasta = ventana_pase(fecha, ini, fin)
    crear_codigo(db, prefijo(amenidad["nombre"]), desde, hasta, reserva_id=cur.lastrowid)


def _bloque_actual(a):
    """Bloque horario cercano a «ahora» dentro del horario de la amenidad."""
    n = ahora()
    ini, fin = mins(a["hora_apertura"]), mins(a["hora_cierre"])
    h = min(max(n.hour * 60, ini), fin - 60)
    return n.date().isoformat(), h


def cargar_demo(conn):
    conn.execute("BEGIN")
    for nombre, correo, clave, rol, unidad, estado in CUENTAS:
        conn.execute(
            "INSERT INTO usuarios (nombre, correo, password_hash, rol, unidad, estado) VALUES (?,?,?,?,?,?)",
            (nombre, correo, generate_password_hash(clave, method=METODO_HASH), rol, unidad, estado),
        )
    conn.executemany(
        "INSERT INTO amenidades (nombre, descripcion, imagen, aforo_max, hora_apertura, hora_cierre, cobro_adicional, valor_uso, permite_clases) VALUES (?,?,?,?,?,?,?,?,?)",
        [
            ("Cancha de Tenis 1", "Cancha de arcilla para partidos y clases.", "tenis", 4, "06:00", "22:00", 0, 0, 1),
            ("Piscina Olímpica", "Piscina de 50 metros con carriles de nado.", "piscina", 15, "06:00", "21:00", 0, 0, 1),
            ("Gimnasio Central", "Máquinas de fuerza y cardio.", "gimnasio", 10, "05:00", "22:00", 0, 0, 0),
        ],
    )
    u = {r["correo"]: r["id"] for r in conn.execute("SELECT id, correo FROM usuarios")}
    am = {r["nombre"]: r for r in conn.execute("SELECT * FROM amenidades")}
    hoy_ = ahora().date()
    manana = (hoy_ + timedelta(days=1)).isoformat()
    # Ocupación «ahora» para que el catálogo muestre aforos reales
    fecha, h = _bloque_actual(am["Gimnasio Central"])
    _reserva(conn, u["camila@condominio.co"], am["Gimnasio Central"], fecha, h, 1, 9)
    fecha, h = _bloque_actual(am["Piscina Olímpica"])
    _reserva(conn, u["camila@condominio.co"], am["Piscina Olímpica"], fecha, h, 1, 6)
    # Reservas de la residente de demostración
    _reserva(conn, u["residente@condominio.co"], am["Cancha de Tenis 1"], manana, 18 * 60, 1, 2)
    _reserva(conn, u["residente@condominio.co"], am["Gimnasio Central"], (hoy_ + timedelta(days=2)).isoformat(), 7 * 60, 1, 1)
    # Clases del instructor
    sab = hoy_ + timedelta(days=(5 - hoy_.weekday()) % 7 or 7)
    clases = [
        (am["Piscina Olímpica"]["id"], "Natación Infantil", "Clase para niños de 6 a 10 años.", sab.isoformat(), "10:00", 60, 10, 25000),
        (am["Cancha de Tenis 1"]["id"], "Tenis Nivel Básico", "Fundamentos de golpes y juego.", (hoy_ + timedelta(days=3)).isoformat(), "17:00", 60, 4, 30000),
    ]
    for a_id, disc, desc, fecha_c, ini, dur, cupo, valor in clases:
        conn.execute(
            "INSERT INTO clases (amenidad_id, instructor_id, disciplina, descripcion, fecha, hora_inicio, duracion_min, cupo_max, valor) VALUES (?,?,?,?,?,?,?,?,?)",
            (a_id, u["instructor@condominio.co"], disc, desc, fecha_c, ini, dur, cupo, valor),
        )
    # Una inscripción pagada de Camila a Natación Infantil
    cl = conn.execute("SELECT * FROM clases WHERE disciplina='Natación Infantil'").fetchone()
    ins = conn.execute("INSERT INTO inscripciones (clase_id, usuario_id) VALUES (?,?)", (cl["id"], u["camila@condominio.co"])).lastrowid
    conn.execute("INSERT INTO pagos_clase (inscripcion_id, valor, metodo, banco, referencia) VALUES (?,?,?,?,?)",
                 (ins, cl["valor"], "PSE", "Bancolombia", "PSE-100001"))
    desde, hasta = ventana_pase(cl["fecha"], cl["hora_inicio"], hhmm(mins(cl["hora_inicio"]) + cl["duracion_min"]))
    crear_codigo(conn, "CLS", desde, hasta, inscripcion_id=ins)
    conn.execute("COMMIT")


def main():
    ap = argparse.ArgumentParser(description="Carga datos de demostración en la base de datos")
    ap.add_argument("--reiniciar", action="store_true", help="Borra la base de datos y la vuelve a crear")
    args = ap.parse_args()
    from . import RAIZ

    ruta = os.environ.get("CONDOACTIVE_DB", os.path.join(RAIZ, "backend", "data", "condoactive.db"))
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    if args.reiniciar and os.path.exists(ruta):
        os.remove(ruta)
    conn = basedatos.connect(ruta)
    basedatos.init_schema(conn)
    if conn.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0]:
        print("La base de datos ya tiene datos. Usa --reiniciar para empezar de cero.")
    else:
        cargar_demo(conn)
        print("Datos de demostración cargados en", ruta)
    conn.close()


if __name__ == "__main__":
    main()
