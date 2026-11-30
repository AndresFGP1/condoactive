# CondoActive

Aplicación web para **reservar amenidades, agendar y pagar clases y controlar el acceso con códigos de pase** en una copropiedad.
Incluye **frontend** (HTML5, CSS3 y JavaScript sin frameworks) y **backend** (API REST en Python con Flask y base de datos SQLite).

- **Repositorio:** https://github.com/AndresFGP1/condoactive
- **Integrantes:** Andres Gonzalez

## Qué incluye

| Criterio de la entrega | Dónde está |
|---|---|
| Control de versiones con 3 o más ramas | `main`, `develop` y ramas `feature/*` — ver [docs/CONTROL_DE_VERSIONES.md](docs/CONTROL_DE_VERSIONES.md) |
| Diseño UX/UI escritorio y móvil | `frontend/` (un solo código adaptable: menú lateral ⇄ barra inferior, tablas ⇄ tarjetas) |
| Accesibilidad (WAVE) | [docs/ACCESIBILIDAD.md](docs/ACCESIBILIDAD.md) y `tools/audit_a11y.py` |
| API REST en Python consumido por las vistas | `backend/` — referencia en [docs/API.md](docs/API.md) |
| CRUD, panel de administración y sesiones | Amenidades, usuarios, clases y reservas; sesión con cookie firmada y roles |
| Datos en la base de datos | SQLite — [docs/BASE_DE_DATOS.md](docs/BASE_DE_DATOS.md) |

## Requisitos

- Python 3.9 o superior
- Un navegador actual (Chrome, Edge, Firefox o Safari)

## Cómo ejecutarlo en local (frontend + API)

```bash
# 1. Clonar el repositorio
git clone https://github.com/AndresFGP1/condoactive.git
cd condoactive

# 2. Crear y activar un entorno virtual
python -m venv venv
source venv/bin/activate          # En Windows (PowerShell): .\venv\Scripts\Activate.ps1

# 3. Instalar dependencias
pip install -r requirements.txt

# 4. Iniciar el servidor
python run.py
```

Abre **http://localhost:5000**. Un solo servidor entrega el frontend y el API (`/api`).
La primera vez se crea la base de datos y se cargan datos de demostración.

- Si el puerto 5000 está ocupado (por ejemplo, en macOS): `PORT=5001 python run.py`
- Para empezar con datos limpios: `python -m backend.seed --reiniciar`
- Para ver las rutas del API: http://localhost:5000/api

### Cuentas de demostración

| Rol | Correo | Contraseña |
|---|---|---|
| Residente | residente@condominio.co | Residente123 |
| Instructor / Staff | instructor@condominio.co | Instructor123 |
| Administrador | admin@condominio.co | Admin12345 |

Son solo para desarrollo; en un despliegue real se deben eliminar o cambiar.

## Flujo de la aplicación

1. **Ingreso** (`index.html`): `POST /api/auth/login` crea la sesión y devuelve el rol.
2. **Residente:** consulta el catálogo con la ocupación en tiempo real, reserva un turno (el servidor valida horario y aforo), abre su pase, cancela reservas, paga clases y ve su historial.
3. **Instructor / Staff:** publica y edita clases, cierra cupos y **valida códigos** en el control de acceso.
4. **Administrador:** ve indicadores, y gestiona (CRUD) amenidades y usuarios.

Cada vista pide sus datos al API con `fetch`; el navegador nunca accede a la base de datos.

## Estructura

```
condoactive/
├── run.py                  Arranque del servidor
├── requirements.txt        Dependencias (Flask)
├── backend/
│   ├── __init__.py         Fábrica de la aplicación, seguridad y errores
│   ├── schema.sql          Esquema de la base de datos
│   ├── db.py               Conexión SQLite y transacciones
│   ├── utils.py            Validación de datos, roles y errores
│   ├── servicios.py        Reglas de negocio compartidas
│   ├── seed.py             Datos de demostración
│   └── routes/             auth, amenidades, reservas, clases, pagos, pases, usuarios, admin
├── frontend/
│   ├── *.html              12 páginas (ingreso, residente, instructor, administración)
│   ├── css/styles.css      Estilos (variables, componentes, responsive)
│   ├── js/                 api.js, ui.js, layout.js y js/pages/*.js (una por vista)
│   └── assets/             Logos, íconos e ilustraciones (SVG)
├── tests/test_api.py       Pruebas automáticas del API (41)
├── tools/                  Prueba de extremo a extremo y auditoría de accesibilidad
└── docs/                   API, base de datos, control de versiones y accesibilidad
```

## Sesiones y seguridad

- **Sesión:** cookie firmada (`HttpOnly`, `SameSite=Lax`) con duración de 8 horas; cierre de sesión en el servidor.
- **Roles:** cada endpoint declara qué roles pueden usarlo; las vistas redirigen si el rol no corresponde.
- **Contraseñas:** se guardan con hash (scrypt); nunca en texto plano. Bloqueo temporal tras 5 intentos fallidos.
- **CSRF:** las escrituras exigen la cabecera `X-CSRF-Token`.
- **Inyección:** consultas SQL parametrizadas; la interfaz crea el contenido con `textContent` (no `innerHTML`).
- **Cabeceras:** `Content-Security-Policy` estricta (solo recursos propios), `X-Frame-Options`, `nosniff`.
- Producción: definir `CONDOACTIVE_SECRET` (clave larga y aleatoria) y `CONDOACTIVE_HTTPS=1` si se sirve por HTTPS.

## Pruebas

```bash
python -m unittest discover -s tests -v      # 41 pruebas del API (sesiones, permisos, CRUD, reglas de aforo, pagos, accesos)

# Opcional: prueba de extremo a extremo con navegador real y auditoría de accesibilidad
pip install -r requirements-dev.txt && playwright install chromium
python tools/e2e.py
python tools/audit_a11y.py
```

## Alcance y limitaciones conocidas

- **Pasarela de pago simulada:** el pago por PSE/Tarjeta/Nequi siempre se aprueba; no hay integración con un banco.
- **Pase de acceso:** el código se valida en el servidor (reserva, vigencia y estado). La imagen del pase es una representación visual y **no es un QR estándar escaneable**; para escanear con cámara se puede sustituir por una librería como `qrcode`.
- **Zona horaria:** las horas se manejan en la hora local del servidor.
- **Base de datos:** SQLite es adecuada para el curso y demostraciones; para producción con muchos usuarios se recomienda PostgreSQL.
