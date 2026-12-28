-- =====================================================================
-- Migración: hora real de apertura de un marcaje (v20.30.0)
-- Decisión: Pablo, 2026-12-28 (guardar la hora real de apertura)
-- Base de datos: SOLO smartfactory · MySQL 8.4
-- Ejecuta: Pablo (el asistente no se conecta a MySQL)
--
-- Orden: ejecutar ANTES de desplegar v20.30.0. Con v20.29.1 o anterior
-- no cambia nada: el código usa listas de columnas explícitas. Con
-- v20.30.0 SIN esta columna, la sincronización falla y la pantalla
-- muestra «Sin marcajes activos» (R-07).
--
-- La hora la pone MySQL (DEFAULT) en cada INSERT: el INSERT de la
-- apertura no cambia. Se hace en dos pasos para que los marcajes ya
-- abiertos queden en NULL («Sin hora») y no con la hora de la migración.
-- =====================================================================

-- 1. ANTES
-- 1a. La columna no existe (debe devolver 0 filas)
SELECT COLUMN_NAME
FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA = 'smartfactory'
  AND TABLE_NAME = 'marcajeactivo'
  AND COLUMN_NAME = 'fechaApertura';

-- 1b. Marcajes abiertos en este momento (anotar el número)
SELECT COUNT(*) AS abiertos FROM smartfactory.marcajeactivo;

-- 2. MIGRACIÓN (los dos pasos, en este orden)
ALTER TABLE smartfactory.marcajeactivo
  ADD COLUMN fechaApertura DATETIME NULL COMMENT 'Hora de apertura (reloj de MySQL); NULL = abierto antes de v20.30';

ALTER TABLE smartfactory.marcajeactivo
  MODIFY COLUMN fechaApertura DATETIME NULL DEFAULT CURRENT_TIMESTAMP COMMENT 'Hora de apertura (reloj de MySQL); NULL = abierto antes de v20.30';

-- 3. DESPUÉS
-- 3a. Debe devolver 1 fila: datetime, YES, CURRENT_TIMESTAMP
SELECT COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_DEFAULT
FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA = 'smartfactory'
  AND TABLE_NAME = 'marcajeactivo'
  AND COLUMN_NAME = 'fechaApertura';

-- 3b. sin_hora = marcajes que ya estaban abiertos (los de 1b que sigan abiertos)
SELECT COUNT(*) AS abiertos, SUM(fechaApertura IS NULL) AS sin_hora
FROM smartfactory.marcajeactivo;

-- =====================================================================
-- REVERSA (solo si hay que deshacer; primero volver a v20.29.1)
-- =====================================================================
-- ALTER TABLE smartfactory.marcajeactivo DROP COLUMN fechaApertura;
