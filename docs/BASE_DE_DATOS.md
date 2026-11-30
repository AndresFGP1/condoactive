# Base de datos (SQLite)

Archivo: `backend/data/condoactive.db` (se crea al iniciar; está excluido de Git). Esquema: `backend/schema.sql`.
Se eligió **SQLite** porque no requiere instalar ni configurar un servidor, está incluida en Python y permite
integridad referencial, transacciones y restricciones `CHECK`.

## Modelo entidad-relación

```mermaid
erDiagram
    USUARIOS ||--o{ RESERVAS : realiza
    AMENIDADES ||--o{ RESERVAS : recibe
    AMENIDADES ||--o{ CLASES : aloja
    USUARIOS ||--o{ CLASES : dicta
    CLASES ||--o{ INSCRIPCIONES : tiene
    USUARIOS ||--o{ INSCRIPCIONES : se_inscribe
    INSCRIPCIONES ||--|| PAGOS_CLASE : genera
    RESERVAS ||--o| CODIGOS_QR : emite
    INSCRIPCIONES ||--o| CODIGOS_QR : emite
    CODIGOS_QR ||--o{ INGRESOS : se_valida_en
    USUARIOS ||--o{ INGRESOS : valida
```

## Tablas

| Tabla | Propósito | Restricciones destacadas |
|---|---|---|
| `usuarios` | Cuentas y roles | `correo` único (sin distinguir mayúsculas); `rol` ∈ residente, instructor, administrador; contraseña guardada con hash (nunca en texto plano) |
| `amenidades` | Espacios y servicios | `aforo_max > 0`; `hora_cierre > hora_apertura`; `nombre` único |
| `reservas` | Turnos de residentes | `ON DELETE RESTRICT` hacia amenidades; `hora_fin > hora_inicio`; estado confirmada/cancelada |
| `clases` | Clases publicadas por instructores | `cupo_max > 0`; `duracion_min` entre 30 y 240 |
| `inscripciones` | Residente ↔ clase | `UNIQUE(clase_id, usuario_id)` |
| `pagos_clase` | Pago de cada inscripción | `referencia` única; método PSE/Tarjeta/Nequi |
| `codigos_qr` | Pases de acceso | Pertenece a **una** reserva o a **una** inscripción (`CHECK`); ventana de vigencia |
| `ingresos` | Historial de validaciones | Resultado permitido/vencido/cancelado/invalido |

## Reglas que protege el esquema y la capa de negocio

- Las claves foráneas están activas (`PRAGMA foreign_keys = ON`).
- Las reservas y los pagos se crean dentro de una **transacción** `BEGIN IMMEDIATE`, de modo que dos personas no puedan ocupar el último cupo a la vez.
- Todas las consultas usan parámetros (`?`), nunca concatenación de texto: no hay inyección SQL.

## Relación con las pantallas

| Pantalla | Tablas |
|---|---|
| Catálogo / Reservar | `amenidades`, `reservas` |
| Mis reservas / Pase QR | `reservas`, `codigos_qr` |
| Clases y pagos | `clases`, `inscripciones`, `pagos_clase`, `codigos_qr` |
| Mis clases / Nueva clase (instructor) | `clases`, `amenidades` |
| Control de acceso | `codigos_qr`, `ingresos` |
| Panel de administración | `reservas`, `pagos_clase`, `usuarios`, `amenidades` |
| Amenidades / Usuarios (administración) | `amenidades`, `usuarios` |
