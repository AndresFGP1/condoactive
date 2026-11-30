-- CondoActive · Esquema de la base de datos (SQLite)
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS usuarios (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  nombre        TEXT    NOT NULL,
  correo        TEXT    NOT NULL UNIQUE COLLATE NOCASE,
  password_hash TEXT    NOT NULL,
  rol           TEXT    NOT NULL CHECK (rol IN ('residente','instructor','administrador')),
  unidad        TEXT,
  estado        TEXT    NOT NULL DEFAULT 'activo' CHECK (estado IN ('activo','pendiente','inactivo')),
  creado_en     TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS amenidades (
  id              INTEGER PRIMARY KEY AUTOINCREMENT,
  nombre          TEXT    NOT NULL UNIQUE COLLATE NOCASE,
  descripcion     TEXT    NOT NULL DEFAULT '',
  imagen          TEXT    NOT NULL DEFAULT 'tenis' CHECK (imagen IN ('tenis','piscina','gimnasio')),
  aforo_max       INTEGER NOT NULL CHECK (aforo_max > 0),
  hora_apertura   TEXT    NOT NULL,
  hora_cierre     TEXT    NOT NULL,
  cobro_adicional INTEGER NOT NULL DEFAULT 0 CHECK (cobro_adicional IN (0,1)),
  valor_uso       INTEGER NOT NULL DEFAULT 0 CHECK (valor_uso >= 0),
  permite_clases  INTEGER NOT NULL DEFAULT 0 CHECK (permite_clases IN (0,1)),
  activa          INTEGER NOT NULL DEFAULT 1 CHECK (activa IN (0,1)),
  CHECK (hora_cierre > hora_apertura)
);

CREATE TABLE IF NOT EXISTS reservas (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  usuario_id  INTEGER NOT NULL REFERENCES usuarios(id)   ON DELETE CASCADE,
  amenidad_id INTEGER NOT NULL REFERENCES amenidades(id) ON DELETE RESTRICT,
  fecha       TEXT    NOT NULL,
  hora_inicio TEXT    NOT NULL,
  hora_fin    TEXT    NOT NULL,
  personas    INTEGER NOT NULL CHECK (personas > 0),
  estado      TEXT    NOT NULL DEFAULT 'confirmada' CHECK (estado IN ('confirmada','cancelada')),
  creado_en   TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
  CHECK (hora_fin > hora_inicio)
);
CREATE INDEX IF NOT EXISTS idx_reservas_amenidad_fecha ON reservas(amenidad_id, fecha, estado);
CREATE INDEX IF NOT EXISTS idx_reservas_usuario ON reservas(usuario_id);

CREATE TABLE IF NOT EXISTS clases (
  id             INTEGER PRIMARY KEY AUTOINCREMENT,
  amenidad_id    INTEGER NOT NULL REFERENCES amenidades(id) ON DELETE RESTRICT,
  instructor_id  INTEGER NOT NULL REFERENCES usuarios(id)   ON DELETE RESTRICT,
  disciplina     TEXT    NOT NULL,
  descripcion    TEXT    NOT NULL DEFAULT '',
  fecha          TEXT    NOT NULL,
  hora_inicio    TEXT    NOT NULL,
  duracion_min   INTEGER NOT NULL DEFAULT 60 CHECK (duracion_min BETWEEN 30 AND 240),
  cupo_max       INTEGER NOT NULL CHECK (cupo_max > 0),
  valor          INTEGER NOT NULL DEFAULT 0 CHECK (valor >= 0),
  cupos_cerrados INTEGER NOT NULL DEFAULT 0 CHECK (cupos_cerrados IN (0,1)),
  creado_en      TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS inscripciones (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  clase_id   INTEGER NOT NULL REFERENCES clases(id)   ON DELETE CASCADE,
  usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
  estado     TEXT    NOT NULL DEFAULT 'pagada' CHECK (estado IN ('pagada','cancelada')),
  creado_en  TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
  UNIQUE (clase_id, usuario_id)
);

CREATE TABLE IF NOT EXISTS pagos_clase (
  id             INTEGER PRIMARY KEY AUTOINCREMENT,
  inscripcion_id INTEGER NOT NULL UNIQUE REFERENCES inscripciones(id) ON DELETE CASCADE,
  valor          INTEGER NOT NULL CHECK (valor >= 0),
  metodo         TEXT    NOT NULL CHECK (metodo IN ('PSE','Tarjeta','Nequi')),
  banco          TEXT,
  referencia     TEXT    NOT NULL UNIQUE,
  estado         TEXT    NOT NULL DEFAULT 'aprobado' CHECK (estado IN ('aprobado','rechazado')),
  creado_en      TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS codigos_qr (
  id             INTEGER PRIMARY KEY AUTOINCREMENT,
  codigo         TEXT    NOT NULL UNIQUE,
  reserva_id     INTEGER REFERENCES reservas(id)       ON DELETE CASCADE,
  inscripcion_id INTEGER REFERENCES inscripciones(id)  ON DELETE CASCADE,
  vigente_desde  TEXT    NOT NULL,
  vigente_hasta  TEXT    NOT NULL,
  creado_en      TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
  CHECK ((reserva_id IS NOT NULL) + (inscripcion_id IS NOT NULL) = 1)
);

CREATE TABLE IF NOT EXISTS ingresos (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  codigo_qr_id INTEGER REFERENCES codigos_qr(id) ON DELETE SET NULL,
  codigo_leido TEXT    NOT NULL,
  validado_por INTEGER REFERENCES usuarios(id) ON DELETE SET NULL,
  resultado    TEXT    NOT NULL CHECK (resultado IN ('permitido','vencido','cancelado','invalido')),
  creado_en    TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);
