# 05 — Diagramas (auditoría de marcajes)

Base `863e894` · req. §5. Representan el comportamiento **real** documentado en `01`-`04`; los elementos no verificables con el repositorio llevan "no verificable". Las relaciones del diagrama ER son **lógicas**: ninguna tabla del marcaje tiene claves foráneas (Q-09, `03-mapeo-base-datos.md` §3.1).

## 1. Arquitectura y comunicación

```mermaid
flowchart LR
    NAV["Navegador: index.html + app.js"]
    HUE["Servicio de huella, puerto 9001"]
    EXE["EnrollmentSample CS.exe (no verificable)"]
    subgraph BE["Backend FastAPI, puerto 8000 (un proceso)"]
        API["Routers api"]
        SRV["Servicios: marcajes, persistencia, cierres, resolucion OT, ordenes, usuarios, auth"]
        MEM["Memoria del proceso: marcajes activos"]
        WSK["WebSockets: /ws/marcajes y /ws/mqtt"]
        MQC["Cliente paho en hilo propio"]
        PER["Persistencia de DATOS"]
    end
    BRK["Broker MQTT (no verificable)"]
    ESP["ESP de cada maquina (no verificable)"]
    SFD[("MySQL smartfactory")]
    OPD[("MySQL Optimus, solo lectura")]
    LOG["Ficheros logs"]
    PYQ["App PyQt, cliente MQTT propio (externo, equipo no verificable)"]

    NAV -- "HTTP JSON" --> API
    NAV -- "HTTP" --> HUE
    HUE -- "TCP local" --> EXE
    API --> SRV
    API --> MEM
    API --> WSK
    WSK -- "WS" --> NAV
    SRV -- "SQL como texto, una conexion por sentencia" --> SFD
    SRV -- "SQL parametrizado" --> OPD
    SRV -- "publicar inicio y paro" --> MQC
    MQC <--> BRK
    BRK <--> ESP
    MQC --> PER
    PER -- "INSERT IGNORE" --> SFD
    MQC -- "contadores visuales" --> MEM
    MQC --> WSK
    SRV --> LOG
    PER --> LOG
    BRK -- "DATOS" --> PYQ
    PYQ -- "INSERT datossensados, mensajes_mqtt y otras" --> SFD
```

## 2. Ciclo de vida de un marcaje (apertura y los tres cierres)

```mermaid
sequenceDiagram
    autonumber
    actor U as Operario
    participant N as Navegador
    participant B as Backend
    participant O as Optimus
    participant S as MySQL smartfactory
    participant M as Broker y ESP

    U->>N: Huella o codigo
    N->>B: POST identificar-prueba
    B->>O: SELECT staf
    B->>S: SELECT marcajeactivo por username (antes mira la memoria)
    B-->>N: Usuario y marcaje activo
    N->>B: POST op/buscar y actividades
    B->>O: job200, wo200, act, cc
    N->>B: POST op/ots
    B->>O: job200, wo, wo_task200
    N->>B: POST iniciar-real-bd
    B->>O: Resuelve la OT otra vez
    B->>S: Validaciones V1 a V7 (memoria, macdirectorio, marcajeactivo)
    B->>S: INSERT marcajeactivo
    B->>M: Publica el inicio en mac-OP
    Note over B: Memoria y broadcast WS
    Note right of B: Improductivo igual, sin Optimus, OT SIN_TAREA
    loop Mientras el marcaje esta abierto
        M->>B: Mensaje mac-DATOS
        B->>S: INSERT IGNORE mensajes_mqtt y datossensados
    end
    N->>B: POST ejecutar-cierre-real con el objeto del navegador
    B->>S: Lee datossensados, suma MT del ciclo y OT fijada
    B->>S: SELECT de existencia en marcajeactivo
    alt FINAL
        B->>M: Publica el paro
        B->>S: INSERT fila de operario con estado NULL
        B->>S: SELECT agregado e INSERT fila F
    else MD (solo productivos)
        B->>M: Publica el paro
        B->>S: INSERT fila de operario con estado MD
    else MT (solo productivos)
        B->>S: INSERT fila de operario con estado MT
    end
    B->>S: DELETE datossensados de la clave y la MAC
    B->>S: DELETE marcajeactivo
    B-->>N: Respuesta ok, y relevo pendiente si fue MT
    Note over N: El relevo MT solo vive en la pestana
```

## 3. Flujo de persistencia

```mermaid
flowchart TD
    A1["Apertura"] --> A2{"Flag de escritura en BD"}
    A2 -- "no" --> A3["PROTEGIDO, nada escrito"]
    A2 -- "si" --> A4["INSERT marcajeactivo"]
    A4 --> A5{"Flag de publicacion MQTT"}
    A5 -- "si" --> A6["Publica el inicio"]
    A5 -- "no" --> A7["Sin inicio al ESP, marcaje abierto"]
    A6 --> D1["El ESP envia DATOS"]
    D1 --> D2{"Flag de escritura MQTT"}
    D2 -- "no" --> D3["Solo log de simulacion"]
    D2 -- "si" --> D4["INSERT IGNORE mensajes_mqtt"]
    D4 --> D5{"numOp igual a 100"}
    D5 -- "si" --> D6["Solo mensajes_mqtt"]
    D5 -- "no" --> D7["INSERT IGNORE datossensados"]
    D7 --> C1["Cierre: lee datossensados y filas MT de resumenmarcajes"]
    C1 --> C2{"Tipo de cierre"}
    C2 -- "FINAL o MD" --> C3["Publica el paro"]
    C2 -- "MT" --> C4["INSERT fila de operario"]
    C3 --> C4
    C4 --> C5{"INSERT correcto"}
    C5 -- "no" --> C6["409, sin DELETE"]
    C5 -- "si" --> C7{"Es FINAL"}
    C7 -- "si" --> C8["SELECT agregado e INSERT fila F, sin comprobar"]
    C7 -- "no" --> C9["DELETE datossensados, sin comprobar"]
    C8 --> C9
    C9 --> C10["DELETE marcajeactivo, sin comprobar"]
    C10 --> C11["Memoria y broadcast WS"]
```

## 4. Entidad-relación simplificado (relaciones lógicas, sin FK)

```mermaid
erDiagram
    MACDIRECTORIO {
        string mac PK
        string recurso
        string recursoalternativo
        string descripcion
    }
    MARCAJEACTIVO {
        int idRelacion PK
        int numOp
        string descrip
        int cantidad
        string recurso
        string actividad
        string username
        string topic
        string produccionUnidad
        int wo_number
        int tk_id
        string estadoResolucion
        string tituloOt
    }
    DATOSSENSADOS {
        int idrelacion PK
        int numOp
        string actividad
        string mac
        int cantpliegos
        datetime fechatiempo
        string idmensaje
    }
    MENSAJES_MQTT {
        string idmensaje PK
        int idrelacion
        int numOp
        string actividad
        string mac
        int cantpliegos
        datetime fechatiempo
        int unidadesCalculadasConglomerado
    }
    RESUMENMARCAJES {
        int idrelacion PK
        int numOp
        string recurso
        string actividad
        int cantidadcot
        int cantidadreal
        string username
        datetime tiempoinicio
        datetime tiempofinal
        bigint duracion
        string estado
        int totalUsuario
        int wo_number
        int tk_id
        int pliegosIncorrectos
        int variable01
        int tipoActividad
    }
    STAF {
        string staf_code
        string staf_name
        string staf_resource
    }
    JOB200 {
        int j_number
        string j_title1
        int j_quantity
    }
    WO {
        int wo_number
        int wo_job
        string wo_title2
    }
    WO_TASK200 {
        int tk_id
        int tk_wonum
        string tk_code
    }

    MACDIRECTORIO ||--o{ MARCAJEACTIVO : "logica, topic es mac mas OP"
    MACDIRECTORIO ||--o{ DATOSSENSADOS : "logica, mac"
    MACDIRECTORIO ||--o{ MENSAJES_MQTT : "logica, mac"
    MARCAJEACTIVO ||--o{ DATOSSENSADOS : "logica, numOp, actividad y mac"
    MARCAJEACTIVO ||--o{ RESUMENMARCAJES : "copia al cerrar"
    RESUMENMARCAJES ||--o{ RESUMENMARCAJES : "fila F suma filas de operario"
    STAF ||--o{ MARCAJEACTIVO : "logica, username es staf_code"
    JOB200 ||--o{ MARCAJEACTIVO : "logica, numOp"
    JOB200 ||--o{ WO : "wo_job"
    WO ||--o{ WO_TASK200 : "tk_wonum"
    WO ||--o{ MARCAJEACTIVO : "logica, wo_number fijado al abrir"
    WO_TASK200 ||--o{ MARCAJEACTIVO : "logica, tk_id fijado al abrir"
```

Tipos de las tablas de `smartfactory`: DDL real (Q-01…Q-06). Los de Optimus: los que sugiere el código, sin DDL.

## 5. Consolidación

```mermaid
flowchart LR
    DS["datossensados: ultimo cantpliegos, MIN y MAX de fechatiempo"] --> CR["cantidadreal: cantpliegos menos suma de MT del ciclo"]
    MT["Filas MT de la clave posteriores a la frontera"] --> CR
    CR --> OP["Fila de operario: estado NULL, MD o MT"]
    OP -- "si es MT, la restara el siguiente cierre del ciclo" --> MT
    OP --> FQ{"Cierre FINAL"}
    FQ -- "productivo" --> FP["Fila F: suma de filas de operario de la clave, todos los ciclos"]
    FQ -- "OP 12345" --> FI["Fila F: solo el evento"]
    FP --> C1["Consumidor externo: ultima F por OP, actividad y maquina (no verificable)"]
    FI --> C2["Reportes: suman las F de improductivos (no verificable)"]
    MAN["Correcciones manuales en resumenmarcajes"] -.-> OP
    MAN -.-> MT
    MIG["UPDATE de tipoActividad, pendiente"] -.-> OP
```
