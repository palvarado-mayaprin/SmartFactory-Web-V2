-- =====================================================================
-- Clasificación del histórico de resumenmarcajes.tipoActividad
-- Diseño: docs/ai/16-adr-tipo-actividad.md (D-2, D-3, D-8, C-5)
-- Base de datos: SOLO smartfactory · MySQL 8.4
-- Ejecuta: Pablo, DESPUÉS de desplegar v20.28.0 (DML en producción)
-- Requisito: 2026-12-09_catalogo_tipo_actividad.sql aplicada.
--
-- Regla: 2 si la actividad está en el catálogo ACTIVIDAD_IMPRODUCTIVA
-- activo; 1 en otro caso. Solo toca filas con tipoActividad NULL, así que
-- es idempotente: se puede volver a ejecutar para clasificar filas
-- insertadas a mano (R-40) o cerradas entre la migración y el despliegue.
-- No cambia las filas que ya escribió el servidor.
-- =====================================================================

-- 1. ANTES
-- 1a. Recuento actual (fase 0, 2026-12-09: solo NULL, 10 116 filas)
SELECT tipoActividad, COUNT(*) AS filas
FROM smartfactory.resumenmarcajes
GROUP BY tipoActividad;

-- 1b. Lo que hará el UPDATE, sin escribir. Esperado: 2 = número de filas
--     con numOp = 12345 (859 al 2026-12-07, más las nuevas), 1 = el resto
SELECT CASE WHEN EXISTS (
         SELECT 1 FROM smartfactory.catalogo c
         WHERE c.tipoCatalogo = 'ACTIVIDAD_IMPRODUCTIVA'
           AND c.activo = 1
           AND c.codigo = r.actividad)
       THEN 2 ELSE 1 END AS tipoActividad_previsto,
       COUNT(*) AS filas,
       SUM(r.numOp = 12345) AS filas_op_12345
FROM smartfactory.resumenmarcajes r
WHERE r.tipoActividad IS NULL
GROUP BY tipoActividad_previsto;

-- 2. UPDATE
-- idrelacion > 0 (clave primaria) permite ejecutarlo con SQL_SAFE_UPDATES
-- activo (MySQL Workbench) sin cambiar la sesión.
UPDATE smartfactory.resumenmarcajes r
SET r.tipoActividad = CASE WHEN EXISTS (
        SELECT 1 FROM smartfactory.catalogo c
        WHERE c.tipoCatalogo = 'ACTIVIDAD_IMPRODUCTIVA'
          AND c.activo = 1
          AND c.codigo = r.actividad)
    THEN 2 ELSE 1 END
WHERE r.tipoActividad IS NULL
  AND r.idrelacion > 0;

-- 3. DESPUÉS
-- 3a. Ningún NULL. Esperado: 2 = 859 + filas improductivas nuevas; 1 = el resto
SELECT tipoActividad, COUNT(*) AS filas, SUM(estado = 'F') AS filas_F
FROM smartfactory.resumenmarcajes
GROUP BY tipoActividad;

-- 3b. Contraste con el criterio anterior (OP 12345). Esperado: solo las
--     combinaciones (0, 1) y (1, 2). Cualquier otra fila es una actividad
--     improductiva con OP real o una OP 12345 con un motivo fuera del
--     catálogo: revisarla antes de dar el histórico por bueno.
--     op_12345 = NULL son filas con numOp NULL (manuales, R-38).
SELECT numOp = 12345 AS op_12345, tipoActividad, COUNT(*) AS filas
FROM smartfactory.resumenmarcajes
GROUP BY op_12345, tipoActividad
ORDER BY op_12345, tipoActividad;

-- =====================================================================
-- REVERSA (solo filas históricas; no distingue las que escribió el
-- servidor después del despliegue, así que acotar por idrelacion):
-- UPDATE smartfactory.resumenmarcajes SET tipoActividad = NULL
--  WHERE idrelacion <= <último idrelacion anterior al despliegue>;
-- =====================================================================
