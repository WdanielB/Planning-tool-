-- Esquema de la base de datos del sistema de planning de barandas
-- SQLite

PRAGMA foreign_keys = ON;

-- Catálogo fijo de procesos (cortado -> armado -> soldadura -> arenado -> pintado)
CREATE TABLE IF NOT EXISTS proceso (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre       TEXT    NOT NULL UNIQUE,
    orden        INTEGER NOT NULL,          -- 1..5, secuencia
    es_rastreado INTEGER NOT NULL DEFAULT 0 -- 1 = se mide tiempo real (cortado)
);

-- Modelo de baranda = "código" reutilizable
CREATE TABLE IF NOT EXISTS modelo (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo      TEXT    NOT NULL UNIQUE,
    nombre      TEXT    NOT NULL DEFAULT '',
    descripcion TEXT    NOT NULL DEFAULT '',
    creado_en   TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Minutos estimados por proceso para cada modelo
CREATE TABLE IF NOT EXISTS modelo_proceso (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    modelo_id         INTEGER NOT NULL REFERENCES modelo(id) ON DELETE CASCADE,
    proceso_id        INTEGER NOT NULL REFERENCES proceso(id) ON DELETE CASCADE,
    minutos_estimados REAL    NOT NULL DEFAULT 0,
    UNIQUE (modelo_id, proceso_id)
);

-- Orden de producción
CREATE TABLE IF NOT EXISTS orden (
    id                     INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo_orden           TEXT    NOT NULL UNIQUE,
    modelo_id              INTEGER NOT NULL REFERENCES modelo(id) ON DELETE RESTRICT,
    cantidad               INTEGER NOT NULL DEFAULT 1,
    estado                 TEXT    NOT NULL DEFAULT 'pendiente', -- pendiente|en_proceso|entregado
    creado_en              TEXT    NOT NULL DEFAULT (datetime('now')),
    fecha_entrega_objetivo TEXT,                                  -- opcional (YYYY-MM-DD)
    terminado_en           TEXT,
    notas                  TEXT    NOT NULL DEFAULT ''
);

-- Seguimiento por orden y proceso (se crea al crear la orden)
CREATE TABLE IF NOT EXISTS orden_proceso (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    orden_id          INTEGER NOT NULL REFERENCES orden(id) ON DELETE CASCADE,
    proceso_id        INTEGER NOT NULL REFERENCES proceso(id) ON DELETE CASCADE,
    estado            TEXT    NOT NULL DEFAULT 'pendiente', -- pendiente|en_progreso|terminado
    minutos_estimados REAL    NOT NULL DEFAULT 0,           -- snapshot = modelo_proceso * cantidad
    minutos_reales    REAL    NOT NULL DEFAULT 0,           -- acumulado
    cron_inicio       TEXT,                                  -- timestamp si el cronómetro corre ahora
    inicio_en         TEXT,
    fin_en            TEXT,
    UNIQUE (orden_id, proceso_id)
);

CREATE INDEX IF NOT EXISTS idx_orden_modelo        ON orden(modelo_id);
CREATE INDEX IF NOT EXISTS idx_orden_proceso_orden ON orden_proceso(orden_id);
CREATE INDEX IF NOT EXISTS idx_modelo_proceso_mod  ON modelo_proceso(modelo_id);

-- =====================================================================
-- MÓDULO CORTADO / PLAN DE CORTE
-- =====================================================================

-- Configuración global (clave/valor)
CREATE TABLE IF NOT EXISTS config (
    clave TEXT PRIMARY KEY,
    valor TEXT NOT NULL
);

-- Trabajo de corte = un requerimiento + su optimización (un Excel importado)
CREATE TABLE IF NOT EXISTS corte_trabajo (
    id                         INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre                     TEXT    NOT NULL,
    stock_mm                   INTEGER NOT NULL DEFAULT 6000,
    kerf_mm                    INTEGER NOT NULL DEFAULT 5,
    minutos_por_corte          REAL    NOT NULL DEFAULT 1.5,
    fecha_inicio               TEXT,                       -- inicio del cortado (baseline)
    minutos_restantes_override REAL,                       -- override manual del restante
    estado                     TEXT    NOT NULL DEFAULT 'activo',
    creado_en                  TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Líneas del requerimiento
CREATE TABLE IF NOT EXISTS corte_pieza (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    trabajo_id  INTEGER NOT NULL REFERENCES corte_trabajo(id) ON DELETE CASCADE,
    codigo      TEXT    NOT NULL,
    longitud_mm INTEGER NOT NULL,
    cantidad    INTEGER NOT NULL DEFAULT 1
);

-- Tubos del plan optimizado
CREATE TABLE IF NOT EXISTS corte_tubo (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    trabajo_id  INTEGER NOT NULL REFERENCES corte_trabajo(id) ON DELETE CASCADE,
    numero      INTEGER NOT NULL,
    stock_mm    INTEGER NOT NULL DEFAULT 6000,
    sobrante_mm INTEGER NOT NULL DEFAULT 0
);

-- Cada corte individual dentro de un tubo
CREATE TABLE IF NOT EXISTS corte (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    trabajo_id  INTEGER NOT NULL REFERENCES corte_trabajo(id) ON DELETE CASCADE,
    tubo_id     INTEGER NOT NULL REFERENCES corte_tubo(id) ON DELETE CASCADE,
    posicion    INTEGER NOT NULL,
    longitud_mm INTEGER NOT NULL,
    codigo      TEXT,
    estado      TEXT    NOT NULL DEFAULT 'pendiente', -- pendiente|cortado
    cortado_en  TEXT
);

-- Eventos/paradas (demoras registradas en tiempo real)
CREATE TABLE IF NOT EXISTS corte_evento (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    trabajo_id  INTEGER NOT NULL REFERENCES corte_trabajo(id) ON DELETE CASCADE,
    tipo        TEXT    NOT NULL DEFAULT 'parada',  -- tardanza|ausencia|otra_tarea|mantenimiento|parada
    minutos     REAL    NOT NULL DEFAULT 0,
    descripcion TEXT    NOT NULL DEFAULT '',
    ocurrido_en TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_corte_trabajo ON corte(trabajo_id);
CREATE INDEX IF NOT EXISTS idx_corte_tubo    ON corte(tubo_id);
CREATE INDEX IF NOT EXISTS idx_pieza_trabajo ON corte_pieza(trabajo_id);
CREATE INDEX IF NOT EXISTS idx_tubo_trabajo  ON corte_tubo(trabajo_id);
CREATE INDEX IF NOT EXISTS idx_evento_trabajo ON corte_evento(trabajo_id);
