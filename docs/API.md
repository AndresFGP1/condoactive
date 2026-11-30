# Referencia del API REST

Base: `http://localhost:5000/api` · Formato: JSON (UTF-8) · Autenticación: cookie de sesión (`HttpOnly`, `SameSite=Lax`).

## Convenciones

- **Escritura (POST/PUT/PATCH/DELETE):** exige la cabecera `X-CSRF-Token` con el valor devuelto por `POST /auth/login` o `GET /auth/me`.
- **Errores:** siempre con esta forma:
  ```json
  { "error": { "codigo": "validacion", "mensaje": "Hay datos que debes corregir.", "campos": { "aforo_max": "Debe estar entre 1 y 500." } } }
  ```
- **Códigos HTTP:** `200` ok · `201` creado · `401` sin sesión · `403` sin permiso o CSRF · `404` no existe · `409` conflicto de negocio · `422` datos inválidos · `429` demasiados intentos.
- **Fechas y horas:** `AAAA-MM-DD` y `HH:MM` (hora local del servidor).

Roles: **R** residente · **I** instructor · **A** administrador.

## Sesiones

| Método | Ruta | Roles | Descripción |
|---|---|---|---|
| POST | `/auth/login` | público | Inicia sesión. Cuerpo: `{correo, password}`. Bloquea 5 minutos tras 5 intentos fallidos. |
| POST | `/auth/logout` | sesión | Cierra la sesión. |
| GET | `/auth/me` | sesión | Usuario autenticado y token CSRF (`401` si no hay sesión). |
| GET | `/auth/sesion` | público | `{autenticado: bool}` sin generar error (lo usa la pantalla de ingreso). |

## Amenidades

| Método | Ruta | Roles | Descripción |
|---|---|---|---|
| GET | `/amenidades` | todos | Lista con ocupación actual y `estado_aforo` (`disponible`, `aforo_limite`, `lleno`). `?todas=1` incluye inactivas (A). |
| GET | `/amenidades/{id}` | todos | Detalle. |
| GET | `/amenidades/{id}/disponibilidad?fecha=AAAA-MM-DD` | todos | Bloques horarios con personas y lugares libres. |
| POST | `/amenidades` | A | Crea. Campos: `nombre, descripcion, imagen, aforo_max, hora_apertura, hora_cierre, cobro_adicional, valor_uso, permite_clases, activa`. |
| PUT | `/amenidades/{id}` | A | Actualiza (campos parciales permitidos). |
| DELETE | `/amenidades/{id}` | A | Elimina; `409` si tiene reservas o clases. |

## Reservas

| Método | Ruta | Roles | Descripción |
|---|---|---|---|
| GET | `/reservas` | R, A | Propias (R) o todas (A). `?proximas=1`, `?limite=n`. |
| GET | `/reservas/{id}` | R, A | Detalle. |
| POST | `/reservas` | R | Crea. Cuerpo: `{amenidad_id, fecha, hora_inicio, duracion, personas}`. Valida horario, aforo por hora y reservas superpuestas; genera el pase. |
| DELETE | `/reservas/{id}` | R, A | Cancela (estado `cancelada`) y libera el cupo. |

Ejemplo:

```http
POST /api/reservas
X-CSRF-Token: <token>
{"amenidad_id": 1, "fecha": "2026-12-01", "hora_inicio": "18:00", "duracion": 1, "personas": 2}
```
```json
{"reserva": {"id": 7, "estado": "confirmada", "hora_fin": "19:00", "codigo": "CAN-482913",
             "amenidad": {"id": 1, "nombre": "Cancha de Tenis 1", "imagen": "tenis"}, "personas": 2, "costo": 0}}
```

## Clases y pagos

| Método | Ruta | Roles | Descripción |
|---|---|---|---|
| GET | `/clases` | todos | R: clases futuras con cupos; I: las propias; A: todas (`?mias=1`). |
| GET | `/clases/{id}` | todos | Detalle. |
| POST | `/clases` | I, A | Crea clase (la amenidad debe admitir clases; el cupo no puede superar su aforo). |
| PUT | `/clases/{id}` | I (propias), A | Actualiza. |
| PATCH | `/clases/{id}` | I (propias), A | `{cupos_cerrados: bool}`. |
| DELETE | `/clases/{id}` | I (propias), A | Elimina; `409` si tiene inscritos. |
| GET | `/pagos` | R, A | Historial de pagos. |
| POST | `/pagos` | R | Paga e inscribe. Cuerpo: `{clase_id, metodo: PSE\|Tarjeta\|Nequi, banco?, documento?}`. La pasarela es una **simulación**: el pago siempre se aprueba. |

## Pases y control de acceso

| Método | Ruta | Roles | Descripción |
|---|---|---|---|
| GET | `/pases` | R | Pases activos o programados del residente. |
| GET | `/pases/{codigo}` | R | Detalle de un pase propio. |
| POST | `/acceso/validar` | I, A | `{codigo}` → `{resultado: permitido\|vencido\|cancelado\|invalido, mensaje, pase}`. Registra el intento. |
| GET | `/acceso/historial?limite=n` | I, A | Últimos intentos de ingreso. |

## Usuarios y panel (solo administrador)

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/usuarios` | Lista (`?rol=`). |
| POST | `/usuarios` | Invita: crea al usuario en estado `pendiente` y devuelve `password_temporal` (única vez). |
| GET / PUT / DELETE | `/usuarios/{id}` | Consulta, edita (nombre, correo, rol, unidad, estado) o elimina. No puedes cambiar tu rol ni eliminarte. |
| GET | `/admin/metricas` | Ocupación promedio por reserva, recaudo de clases del mes, reservas del mes y totales, usuarios activos. |

## Utilidades

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/salud` | Verifica que el servicio responde. |
| GET | `/api` | Lista las rutas disponibles. |
