-- =====================================================================
-- Migración: catálogo genérico + actividades improductivas
-- Diseño: docs/ai/16-adr-tipo-actividad.md (D-1, D-9, C-1, C-5)
-- Base de datos: SOLO smartfactory · MySQL 8.4 · utf8mb3
-- Ejecuta: Pablo (el asistente no se conecta a MySQL)
--
-- Orden (C-5): ejecutar ANTES de desplegar v20.28.0. Con v20.27 o
-- anterior no cambia nada (ningún código lee la tabla). Con v20.28.0 sin
-- esta tabla, TODOS los cierres se rechazan (ERROR_BD_CATALOGO, R-39).
-- La columna resumenmarcajes.tipoActividad ya existe: no se toca aquí.
-- El UPDATE del histórico va aparte, DESPUÉS del despliegue:
-- 2026-12-09_tipo_actividad_historico.sql
-- =====================================================================

-- 1. ANTES
-- 1a. La tabla no existe (debe devolver 0 filas)
SELECT TABLE_NAME
FROM information_schema.TABLES
WHERE TABLE_SCHEMA = 'smartfactory'
  AND TABLE_NAME = 'catalogo';

-- 1b. Intercalación de resumenmarcajes.actividad (esperado: utf8mb3 / utf8mb3_general_ci).
--     Si es otra, NO continuar: hay que ajustar el COLLATE del paso 2 para que
--     la comparación catalogo.codigo = resumenmarcajes.actividad sea la misma.
SELECT CHARACTER_SET_NAME, COLLATION_NAME
FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA = 'smartfactory'
  AND TABLE_NAME = 'resumenmarcajes'
  AND COLUMN_NAME = 'actividad';

-- 2. MIGRACIÓN
CREATE TABLE smartfactory.catalogo (
  idcatalogo        INT          NOT NULL AUTO_INCREMENT,
  tipoCatalogo      VARCHAR(50)  NOT NULL COMMENT 'Catálogo al que pertenece: ACTIVIDAD_IMPRODUCTIVA, ...',
  codigo            VARCHAR(50)  NOT NULL COMMENT 'Valor buscado; mismo largo que resumenmarcajes.actividad',
  descripcion       VARCHAR(100) NOT NULL COMMENT 'Texto para pantalla',
  orden             INT          NULL     COMMENT 'Orden en pantalla',
  activo            TINYINT(1)   NOT NULL DEFAULT 1 COMMENT 'Baja lógica: 0 = inactivo. Nunca DELETE',
  fechaAlta         DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  fechaModificacion DATETIME     NULL     DEFAULT NULL ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (idcatalogo),
  UNIQUE KEY uq_catalogo_tipo_codigo (tipoCatalogo, codigo)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb3 COLLATE=utf8mb3_general_ci
  COMMENT='Catálogos genéricos (docs/ai/16-adr-tipo-actividad.md). Mantenimiento por SQL (TI)';

INSERT INTO smartfactory.catalogo (tipoCatalogo, codigo, descripcion, orden) VALUES
  ('ACTIVIDAD_IMPRODUCTIVA', 'COMIDA', 'Tiempo de Comida',         1),
  ('ACTIVIDAD_IMPRODUCTIVA', 'MANTO',  'Mantenimiento Preventivo', 2),
  ('ACTIVIDAD_IMPRODUCTIVA', 'FALLA',  'Falla/Emergencia',         3),
  ('ACTIVIDAD_IMPRODUCTIVA', 'CAMBIO', 'Cambio de Motivo',         4);

-- 3. DESPUÉS
-- 3a. Debe devolver las 4 filas, activo = 1, en orden 1-4
SELECT idcatalogo, tipoCatalogo, codigo, descripcion, orden, activo, fechaAlta
FROM smartfactory.catalogo
WHERE tipoCatalogo = 'ACTIVIDAD_IMPRODUCTIVA'
ORDER BY orden;

-- 3b. Misma intercalación que resumenmarcajes.actividad (comparar con 1b)
SELECT TABLE_NAME, COLUMN_NAME, CHARACTER_SET_NAME, COLLATION_NAME
FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA = 'smartfactory'
  AND ((TABLE_NAME = 'catalogo' AND COLUMN_NAME = 'codigo')
    OR (TABLE_NAME = 'resumenmarcajes' AND COLUMN_NAME = 'actividad'));

-- 3c. La consulta que hará el cierre (C-2) con un motivo: debe devolver 1 fila
SELECT 1
FROM smartfactory.catalogo
WHERE tipoCatalogo = 'ACTIVIDAD_IMPRODUCTIVA'
  AND activo = 1
  AND codigo = 'COMIDA'
LIMIT 1;

-- =====================================================================
-- MANTENIMIENTO (D-9, C-1): alta con INSERT; baja lógica, nunca DELETE.
-- Antes de dar de baja un motivo, ver P-33 (marcajes abiertos con él).
-- P-33: antes de dar de baja un motivo, debe devolver 0
-- SELECT COUNT(*) FROM smartfactory.marcajeactivo WHERE numOp = '12345' AND actividad = '...';
-- UPDATE smartfactory.catalogo SET activo = 0
--  WHERE tipoCatalogo = 'ACTIVIDAD_IMPRODUCTIVA' AND codigo = '...';
-- =====================================================================

-- =====================================================================
-- REVERSA (solo si hay que deshacer; con v20.28.0 o posterior desplegada,
-- primero hay que volver a la versión anterior del código)
-- =====================================================================
-- DROP TABLE smartfactory.catalogo;
