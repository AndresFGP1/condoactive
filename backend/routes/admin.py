"""Indicadores del panel de administración."""
from flask import Blueprint, jsonify

from ..db import get_db
from ..utils import hoy, login_required

bp = Blueprint("admin", __name__)


@bp.get("/admin/metricas")
@login_required("administrador")
def metricas():
    db = get_db()
    mes = hoy().strftime("%Y-%m")
    ocup = db.execute(
        "SELECT AVG(r.personas * 1.0 / a.aforo_max) AS p FROM reservas r JOIN amenidades a ON a.id=r.amenidad_id "
        "WHERE r.estado='confirmada' AND substr(r.fecha,1,7)=?", (mes,)
    ).fetchone()["p"]
    recaudo = db.execute(
        "SELECT COALESCE(SUM(valor),0) AS n FROM pagos_clase WHERE estado='aprobado' AND substr(creado_en,1,7)=?", (mes,)
    ).fetchone()["n"]
    reservas_mes = db.execute("SELECT COUNT(*) AS n FROM reservas WHERE estado='confirmada' AND substr(fecha,1,7)=?", (mes,)).fetchone()["n"]
    totales = db.execute("SELECT COUNT(*) AS n FROM reservas WHERE estado='confirmada'").fetchone()["n"]
    usuarios = db.execute("SELECT COUNT(*) AS n FROM usuarios WHERE estado<>'inactivo'").fetchone()["n"]
    return jsonify({
        "mes": mes,
        "ocupacion_promedio_pct": round((ocup or 0) * 100, 1),
        "recaudo_clases_mes": recaudo,
        "reservas_mes": reservas_mes,
        "reservas_totales": totales,
        "usuarios_activos": usuarios,
    })
