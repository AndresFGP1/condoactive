"""Pruebas automáticas del API REST. Ejecutar con:  python -m unittest discover -s tests -v"""
import os

os.environ.setdefault("CONDOACTIVE_HASH", "pbkdf2:sha256:1000")  # contraseñas de demo más rápidas en pruebas
import tempfile
import unittest
from datetime import timedelta

from backend import create_app
from backend.db import connect
from backend.routes import auth as modulo_auth
from backend.utils import ahora

MANANA = (ahora().date() + timedelta(days=1)).isoformat()


class Cliente:
    """Cliente de pruebas que conserva la cookie de sesión y el token CSRF."""

    def __init__(self, app):
        self.c = app.test_client()
        self.csrf = ""

    def login(self, correo, clave):
        r = self.c.post("/api/auth/login", json={"correo": correo, "password": clave})
        if r.status_code == 200:
            self.csrf = r.json["csrf"]
        return r

    def _h(self):
        return {"X-CSRF-Token": self.csrf}

    def get(self, url):
        return self.c.get(url)

    def post(self, url, json=None):
        return self.c.post(url, json=json, headers=self._h())

    def put(self, url, json=None):
        return self.c.put(url, json=json, headers=self._h())

    def patch(self, url, json=None):
        return self.c.patch(url, json=json, headers=self._h())

    def delete(self, url):
        return self.c.delete(url, headers=self._h())


class Base(unittest.TestCase):
    def setUp(self):
        modulo_auth._INTENTOS.clear()
        self.dir = tempfile.TemporaryDirectory()
        self.ruta = os.path.join(self.dir.name, "t.db")
        self.app = create_app({"DATABASE": self.ruta, "TESTING": True, "SECRET_KEY": "test"})
        self.res = Cliente(self.app); self.res.login("residente@condominio.co", "Residente123")
        self.ins = Cliente(self.app); self.ins.login("instructor@condominio.co", "Instructor123")
        self.adm = Cliente(self.app); self.adm.login("admin@condominio.co", "Admin12345")
        self.anon = Cliente(self.app)

    def tearDown(self):
        self.dir.cleanup()

    def sql(self, consulta, args=()):
        conn = connect(self.ruta)
        try:
            conn.execute("BEGIN")
            cur = conn.execute(consulta, args)
            conn.execute("COMMIT")
            return cur.fetchall()
        finally:
            conn.close()

    def amenidad(self, nombre):
        return next(a for a in self.res.get("/api/amenidades").json["amenidades"] if a["nombre"] == nombre)

    def reservar(self, cliente=None, **kw):
        datos = {"amenidad_id": self.amenidad("Cancha de Tenis 1")["id"], "fecha": MANANA, "hora_inicio": "10:00", "duracion": 1, "personas": 2}
        datos.update(kw)
        return (cliente or self.res).post("/api/reservas", datos)


class TestSesionesYSeguridad(Base):
    def test_login_correcto_devuelve_usuario_y_csrf(self):
        r = Cliente(self.app).login("admin@condominio.co", "Admin12345")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json["usuario"]["rol"], "administrador")
        self.assertNotIn("password_hash", r.json["usuario"])

    def test_login_incorrecto(self):
        self.assertEqual(Cliente(self.app).login("admin@condominio.co", "mala").status_code, 401)
        self.assertEqual(Cliente(self.app).login("nadie@condominio.co", "x").status_code, 401)

    def test_bloqueo_por_intentos_fallidos(self):
        c = Cliente(self.app)
        codigos = [c.login("camila@condominio.co", "mala").status_code for _ in range(6)]
        self.assertEqual(codigos[-1], 429)
        self.assertEqual(c.login("camila@condominio.co", "Residente123").status_code, 429)

    def test_me_requiere_sesion(self):
        self.assertEqual(self.anon.get("/api/auth/me").status_code, 401)
        self.assertEqual(self.res.get("/api/auth/me").json["usuario"]["nombre"], "Laura Gómez")

    def test_sesion_informa_sin_error(self):
        self.assertEqual(self.anon.get("/api/auth/sesion").json, {"autenticado": False})
        r = self.res.get("/api/auth/sesion")
        self.assertEqual((r.status_code, r.json["autenticado"], r.json["usuario"]["rol"]), (200, True, "residente"))

    def test_logout_cierra_sesion(self):
        self.assertEqual(self.res.post("/api/auth/logout").status_code, 200)
        self.assertEqual(self.res.get("/api/auth/me").status_code, 401)

    def test_escritura_sin_csrf_es_rechazada(self):
        r = self.res.c.post("/api/reservas", json={})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(r.json["error"]["codigo"], "csrf")

    def test_rutas_protegidas_sin_sesion(self):
        for url in ("/api/amenidades", "/api/reservas", "/api/clases", "/api/usuarios", "/api/admin/metricas", "/api/pases"):
            self.assertEqual(self.anon.get(url).status_code, 401, url)

    def test_permisos_por_rol(self):
        self.assertEqual(self.res.get("/api/usuarios").status_code, 403)
        self.assertEqual(self.res.get("/api/admin/metricas").status_code, 403)
        self.assertEqual(self.ins.get("/api/reservas").status_code, 403)
        self.assertEqual(self.res.post("/api/amenidades", {"nombre": "X"}).status_code, 403)
        self.assertEqual(self.res.post("/api/acceso/validar", {"codigo": "ABC-123"}).status_code, 403)

    def test_cabeceras_de_seguridad_y_404_json(self):
        r = self.anon.get("/api/salud")
        self.assertEqual(r.headers["X-Content-Type-Options"], "nosniff")
        self.assertIn("default-src 'self'", r.headers["Content-Security-Policy"])
        self.assertEqual(self.anon.get("/api/no-existe").status_code, 404)
        self.assertIn("error", self.anon.get("/api/no-existe").json)

    def test_inyeccion_sql_en_login(self):
        r = Cliente(self.app).login("' OR 1=1 --", "x")
        self.assertEqual(r.status_code, 401)


class TestAmenidades(Base):
    NUEVA = {"nombre": "Salón Social", "descripcion": "Para eventos", "imagen": "gimnasio", "aforo_max": 40,
             "hora_apertura": "08:00", "hora_cierre": "20:00", "cobro_adicional": True, "valor_uso": 50000, "permite_clases": False}

    def test_listado_incluye_ocupacion(self):
        a = self.amenidad("Gimnasio Central")
        self.assertIn(a["estado_aforo"], ("disponible", "aforo_limite", "lleno"))
        self.assertIn("ocupacion_actual", a)

    def test_crud_completo(self):
        r = self.adm.post("/api/amenidades", self.NUEVA)
        self.assertEqual(r.status_code, 201)
        id_ = r.json["amenidad"]["id"]
        self.assertEqual(self.adm.post("/api/amenidades", self.NUEVA).status_code, 409)
        r = self.adm.put(f"/api/amenidades/{id_}", {"aforo_max": 60, "cobro_adicional": False})
        self.assertEqual((r.status_code, r.json["amenidad"]["aforo_max"], r.json["amenidad"]["valor_uso"]), (200, 60, 0))
        self.assertEqual(self.res.get(f"/api/amenidades/{id_}").json["amenidad"]["nombre"], "Salón Social")
        self.assertEqual(self.adm.delete(f"/api/amenidades/{id_}").status_code, 200)
        self.assertEqual(self.adm.get(f"/api/amenidades/{id_}").status_code, 404)

    def test_validaciones(self):
        r = self.adm.post("/api/amenidades", {**self.NUEVA, "nombre": "", "aforo_max": 0, "hora_cierre": "07:00"})
        self.assertEqual(r.status_code, 422)
        self.assertEqual(set(r.json["error"]["campos"]), {"nombre", "aforo_max", "hora_cierre"})

    def test_no_se_elimina_con_reservas(self):
        self.assertEqual(self.reservar().status_code, 201)
        r = self.adm.delete(f"/api/amenidades/{self.amenidad('Cancha de Tenis 1')['id']}")
        self.assertEqual((r.status_code, r.json["error"]["codigo"]), (409, "en_uso"))

    def test_amenidad_inactiva_no_se_lista_a_residentes(self):
        id_ = self.amenidad("Gimnasio Central")["id"]
        self.adm.put(f"/api/amenidades/{id_}", {"activa": False})
        self.assertNotIn("Gimnasio Central", [a["nombre"] for a in self.res.get("/api/amenidades").json["amenidades"]])
        self.assertIn("Gimnasio Central", [a["nombre"] for a in self.adm.get("/api/amenidades?todas=1").json["amenidades"]])

    def test_disponibilidad_por_bloques(self):
        id_ = self.amenidad("Cancha de Tenis 1")["id"]
        self.reservar(personas=3)
        r = self.res.get(f"/api/amenidades/{id_}/disponibilidad?fecha={MANANA}").json
        b = next(x for x in r["bloques"] if x["hora_inicio"] == "10:00")
        self.assertEqual((b["ocupados"], b["libres"]), (3, 1))
        self.assertEqual(self.res.get(f"/api/amenidades/{id_}/disponibilidad?fecha=mal").status_code, 422)


class TestReservas(Base):
    def test_crear_reserva_genera_codigo(self):
        r = self.reservar()
        self.assertEqual(r.status_code, 201)
        res = r.json["reserva"]
        self.assertEqual((res["hora_fin"], res["estado"]), ("11:00", "confirmada"))
        self.assertRegex(res["codigo"], r"^CAN-\d{6}$")

    def test_aforo_completo(self):
        self.assertEqual(self.reservar(personas=3).status_code, 201)
        r = self.reservar(Cliente(self.app) if False else self.login("camila@condominio.co"), personas=2)
        self.assertEqual((r.status_code, r.json["error"]["codigo"]), (409, "aforo_completo"))
        self.assertEqual(self.reservar(self.login("camila@condominio.co"), personas=1).status_code, 201)

    def login(self, correo):
        c = Cliente(self.app); c.login(correo, "Residente123"); return c

    def test_fuera_de_horario_y_pasado_y_personas(self):
        self.assertEqual(self.reservar(hora_inicio="23:00").status_code, 422)
        self.assertEqual(self.reservar(hora_inicio="05:00").status_code, 422)
        self.assertEqual(self.reservar(fecha="2020-01-01").status_code, 422)
        self.assertEqual(self.reservar(personas=9).status_code, 422)
        self.assertEqual(self.reservar(hora_inicio="10:30").status_code, 422)
        far = (ahora().date() + timedelta(days=45)).isoformat()
        self.assertEqual(self.reservar(fecha=far).status_code, 422)

    def test_reserva_superpuesta_del_mismo_usuario(self):
        self.assertEqual(self.reservar(hora_inicio="10:00", duracion=2).status_code, 201)
        r = self.reservar(hora_inicio="11:00", personas=1)
        self.assertEqual((r.status_code, r.json["error"]["codigo"]), (409, "reserva_superpuesta"))

    def test_cancelar_libera_cupo(self):
        id_ = self.reservar(personas=4).json["reserva"]["id"]
        self.assertEqual(self.reservar(self.login("camila@condominio.co")).status_code, 409)
        self.assertEqual(self.res.delete(f"/api/reservas/{id_}").json["reserva"]["estado"], "cancelada")
        self.assertEqual(self.res.delete(f"/api/reservas/{id_}").status_code, 409)
        self.assertEqual(self.reservar(self.login("camila@condominio.co")).status_code, 201)

    def test_un_residente_no_ve_reservas_ajenas(self):
        id_ = self.reservar(self.login("camila@condominio.co")).json["reserva"]["id"]
        self.assertEqual(self.res.get(f"/api/reservas/{id_}").status_code, 404)
        self.assertEqual(self.res.delete(f"/api/reservas/{id_}").status_code, 404)
        propias = [r["id"] for r in self.res.get("/api/reservas").json["reservas"]]
        self.assertNotIn(id_, propias)
        self.assertIn(id_, [r["id"] for r in self.adm.get("/api/reservas").json["reservas"]])

    def test_datos_invalidos(self):
        r = self.res.post("/api/reservas", {"amenidad_id": "x", "fecha": "mañana"})
        self.assertEqual(r.status_code, 422)
        self.assertIn("fecha", r.json["error"]["campos"])
        self.assertEqual(self.res.post("/api/reservas", {"amenidad_id": 999, "fecha": MANANA, "hora_inicio": "10:00", "personas": 1}).status_code, 404)

    def test_proximas(self):
        self.reservar()
        r = self.res.get("/api/reservas?proximas=1").json["reservas"]
        self.assertTrue(all(x["estado"] == "confirmada" for x in r))
        self.assertGreaterEqual(len(r), 3)


class TestClasesYPagos(Base):
    def clase(self, nombre="Natación Infantil"):
        return next(c for c in self.ins.get("/api/clases").json["clases"] if c["disciplina"] == nombre)

    def nueva(self, **kw):
        d = {"amenidad_id": self.amenidad("Piscina Olímpica")["id"], "disciplina": "Aquagym", "fecha": MANANA, "hora_inicio": "08:00", "duracion_min": 60, "cupo_max": 2, "valor": 15000}
        d.update(kw)
        return self.ins.post("/api/clases", d)

    def test_crud_instructor(self):
        r = self.nueva()
        self.assertEqual(r.status_code, 201)
        id_ = r.json["clase"]["id"]
        self.assertEqual(self.ins.put(f"/api/clases/{id_}", {"cupo_max": 5})["clase"]["cupo_max"] if False else self.ins.put(f"/api/clases/{id_}", {"cupo_max": 5}).json["clase"]["cupo_max"], 5)
        self.assertEqual(self.ins.delete(f"/api/clases/{id_}").status_code, 200)

    def test_validaciones_de_clase(self):
        self.assertEqual(self.nueva(cupo_max=99).status_code, 422)
        self.assertEqual(self.nueva(fecha="2020-01-01").status_code, 422)
        gym = self.amenidad("Gimnasio Central")["id"]
        self.assertEqual(self.nueva(amenidad_id=gym).status_code, 422)
        self.assertEqual(self.res.post("/api/clases", {}).status_code, 403)

    def test_residente_ve_clases_con_cupos(self):
        c = next(c for c in self.res.get("/api/clases").json["clases"] if c["disciplina"] == "Natación Infantil")
        self.assertEqual((c["inscritos"], c["cupos_disponibles"], c["inscrito"]), (1, 9, False))

    def test_pago_inscribe_y_genera_pase(self):
        c = self.clase()
        r = self.res.post("/api/pagos", {"clase_id": c["id"], "metodo": "PSE", "banco": "Bancolombia", "documento": "1.020.456.789"})
        self.assertEqual(r.status_code, 201)
        p = r.json["pago"]
        self.assertRegex(p["referencia"], r"^PSE-\d{6}$")
        self.assertEqual((p["valor"], p["estado"]), (25000, "aprobado"))
        self.assertIn(p["codigo"], [x["codigo"] for x in self.res.get("/api/pases").json["pases"]])
        self.assertEqual(self.res.post("/api/pagos", {"clase_id": c["id"], "metodo": "Nequi"}).json["error"]["codigo"], "ya_inscrito")
        self.assertEqual(len(self.res.get("/api/pagos").json["pagos"]), 1)

    def test_pse_exige_banco_y_documento(self):
        r = self.res.post("/api/pagos", {"clase_id": self.clase()["id"], "metodo": "PSE"})
        self.assertEqual(r.status_code, 422)
        self.assertEqual(set(r.json["error"]["campos"]), {"banco", "documento"})
        self.assertEqual(self.res.post("/api/pagos", {"clase_id": self.clase()["id"], "metodo": "Bitcoin"}).status_code, 422)

    def test_cupos_cerrados_y_clase_llena(self):
        id_ = self.nueva(cupo_max=1).json["clase"]["id"]
        self.assertEqual(self.res.post("/api/pagos", {"clase_id": id_, "metodo": "Nequi"}).status_code, 201)
        r = Cliente(self.app); r.login("camila@condominio.co", "Residente123")
        self.assertEqual(r.post("/api/pagos", {"clase_id": id_, "metodo": "Nequi"}).json["error"]["codigo"], "clase_llena")
        otra = self.nueva(disciplina="Yoga acuático", cupo_max=5).json["clase"]["id"]
        self.assertTrue(self.ins.patch(f"/api/clases/{otra}", {"cupos_cerrados": True}).json["clase"]["cupos_cerrados"])
        self.assertEqual(self.res.post("/api/pagos", {"clase_id": otra, "metodo": "Nequi"}).json["error"]["codigo"], "cupos_cerrados")

    def test_no_se_elimina_clase_con_inscritos(self):
        r = self.ins.delete(f"/api/clases/{self.clase()['id']}")
        self.assertEqual((r.status_code, r.json["error"]["codigo"]), (409, "con_inscritos"))

    def test_instructor_no_gestiona_clases_ajenas(self):
        id_ = self.nueva().json["clase"]["id"]
        self.adm.post("/api/usuarios", {"nombre": "Otro Instructor", "correo": "otro@condominio.co", "rol": "instructor"})
        clave = self.adm.post("/api/usuarios", {"nombre": "Otro Dos", "correo": "otro2@condominio.co", "rol": "instructor"}).json["password_temporal"]
        otro = Cliente(self.app); otro.login("otro2@condominio.co", clave)
        self.assertEqual(otro.put(f"/api/clases/{id_}", {"cupo_max": 3}).status_code, 403)
        self.assertEqual(otro.delete(f"/api/clases/{id_}").status_code, 403)
        self.assertEqual(otro.get("/api/clases").json["clases"], [])


class TestPasesYAcceso(Base):
    def pase(self):
        return self.reservar().json["reserva"]["codigo"]

    def test_residente_lista_y_consulta_sus_pases(self):
        cod = self.pase()
        self.assertIn(cod, [p["codigo"] for p in self.res.get("/api/pases").json["pases"]])
        self.assertEqual(self.res.get(f"/api/pases/{cod}").json["pase"]["estado"], "programado")
        otra = Cliente(self.app); otra.login("camila@condominio.co", "Residente123")
        self.assertEqual(otra.get(f"/api/pases/{cod}").status_code, 404)

    def test_validacion_de_acceso(self):
        cod = self.pase()
        r = self.ins.post("/api/acceso/validar", {"codigo": cod}).json
        self.assertEqual((r["resultado"], r["permitido"]), ("vencido", False))  # aún no vigente
        n = ahora()
        self.sql("UPDATE codigos_qr SET vigente_desde=?, vigente_hasta=? WHERE codigo=?",
                 ((n - timedelta(hours=1)).isoformat(" "), (n + timedelta(hours=1)).isoformat(" "), cod))
        r = self.ins.post("/api/acceso/validar", {"codigo": cod.lower()}).json
        self.assertEqual((r["resultado"], r["permitido"], r["pase"]["titular"]), ("permitido", True, "Laura Gómez"))
        self.assertEqual(self.ins.post("/api/acceso/validar", {"codigo": "ZZZ-000000"}).json["resultado"], "invalido")
        self.sql("UPDATE codigos_qr SET vigente_hasta=? WHERE codigo=?", ((n - timedelta(minutes=5)).isoformat(" "), cod))
        self.assertEqual(self.ins.post("/api/acceso/validar", {"codigo": cod}).json["resultado"], "vencido")

    def test_reserva_cancelada_no_ingresa(self):
        r = self.reservar().json["reserva"]
        self.res.delete(f"/api/reservas/{r['id']}")
        self.assertEqual(self.ins.post("/api/acceso/validar", {"codigo": r["codigo"]}).json["resultado"], "cancelado")

    def test_historial_y_formato_de_codigo(self):
        self.ins.post("/api/acceso/validar", {"codigo": "ABC-123"})
        h = self.ins.get("/api/acceso/historial").json["ingresos"]
        self.assertEqual((h[0]["codigo_leido"], h[0]["resultado"]), ("ABC-123", "invalido"))
        self.assertEqual(self.ins.post("/api/acceso/validar", {"codigo": "x'; DROP TABLE usuarios;--"}).status_code, 422)
        self.assertEqual(self.sql("SELECT COUNT(*) AS n FROM usuarios")[0]["n"], 5)


class TestUsuariosYMetricas(Base):
    NUEVO = {"nombre": "Pedro Díaz", "correo": "pedro@condominio.co", "rol": "residente", "unidad": "Apto 101"}

    def test_crud_de_usuarios(self):
        r = self.adm.post("/api/usuarios", self.NUEVO)
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json["usuario"]["estado"], "pendiente")
        temporal, id_ = r.json["password_temporal"], r.json["usuario"]["id"]
        self.assertGreaterEqual(len(temporal), 8)
        self.assertEqual(self.adm.post("/api/usuarios", {**self.NUEVO, "correo": "PEDRO@condominio.co"}).status_code, 409)
        nuevo = Cliente(self.app)
        self.assertEqual(nuevo.login("pedro@condominio.co", temporal).status_code, 200)
        self.assertEqual(self.adm.get(f"/api/usuarios/{id_}").json["usuario"]["estado"], "activo")
        r = self.adm.put(f"/api/usuarios/{id_}", {"nombre": "Pedro P. Díaz", "rol": "instructor"})
        self.assertEqual((r.json["usuario"]["nombre"], r.json["usuario"]["rol"]), ("Pedro P. Díaz", "instructor"))
        self.adm.put(f"/api/usuarios/{id_}", {"estado": "inactivo"})
        self.assertEqual(Cliente(self.app).login("pedro@condominio.co", temporal).status_code, 403)
        self.assertEqual(nuevo.get("/api/auth/me").status_code, 401)  # su sesión deja de ser válida
        self.assertEqual(self.adm.delete(f"/api/usuarios/{id_}").status_code, 200)
        self.assertEqual(self.adm.get(f"/api/usuarios/{id_}").status_code, 404)

    def test_validaciones_y_restricciones(self):
        r = self.adm.post("/api/usuarios", {"nombre": "A", "correo": "no-es-correo", "rol": "dios"})
        self.assertEqual(set(r.json["error"]["campos"]), {"nombre", "correo", "rol"})
        yo = self.adm.get("/api/auth/me").json["usuario"]["id"]
        self.assertEqual(self.adm.delete(f"/api/usuarios/{yo}").status_code, 409)
        self.assertEqual(self.adm.put(f"/api/usuarios/{yo}", {"rol": "residente"}).status_code, 409)
        instr = next(u["id"] for u in self.adm.get("/api/usuarios").json["usuarios"] if u["rol"] == "instructor")
        self.assertEqual(self.adm.delete(f"/api/usuarios/{instr}").json["error"]["codigo"], "en_uso")

    def test_filtro_por_rol(self):
        r = self.adm.get("/api/usuarios?rol=residente").json["usuarios"]
        self.assertTrue(r and all(u["rol"] == "residente" for u in r))

    def test_metricas(self):
        m = self.adm.get("/api/admin/metricas").json
        self.assertEqual(m["recaudo_clases_mes"] >= 0, True)
        self.assertGreaterEqual(m["reservas_totales"], 4)
        self.assertEqual(set(m), {"mes", "ocupacion_promedio_pct", "recaudo_clases_mes", "reservas_mes", "reservas_totales", "usuarios_activos"})


if __name__ == "__main__":
    unittest.main()
