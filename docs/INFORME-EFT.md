# Informe técnico EFT JVY0101

Fecha: 6 de diciembre de 2026 (America/Santiago).

## Resultado

Se integró `C:\Users\vicen\Downloads\Barberia-EFT\Barberia-EFT` sobre el repositorio original `C:\Users\vicen\Documents\barberia`. Se conservó el commit inicial `9a6f6a175015574ab365a15bd112a7082938884c` y su historial, sin copiar el directorio Git ni los binarios del paquete descargado. La otra extracción `Barberiaa-EFT (1)` no se utilizó.

Se compilaron y ejecutaron ambos servicios con Temurin **21.0.12+8**, instalado realmente en `C:\Users\vicen\.jdks\temurin-21.0.12`. La ruta indicada inicialmente, sin la barra antes de `.jdks`, no existe. POM, Dockerfiles y CI quedaron alineados con Java 21.

La implementación local pasa las verificaciones descritas abajo. Esto **no acredita 20/20 ni una calificación académica**: la pauta exige demostraciones cloud, Swarm y un video individual que todavía no existen como evidencia de esta ejecución.

No se publicaron commits, imágenes ni mensajes; no se ejecutó GitHub Actions ni se contrataron recursos cloud. Las descargas fueron dependencias y herramientas de desarrollo locales.

## Correcciones y extensión integrada

- API original de barberos/citas, servicio de consulta de notificaciones y registro JPA de lectura.
- Outbox transaccional, productor SQS, Lambda con deduplicación y fallos parciales, DynamoDB y DLQ declarados en CloudFormation.
- PostgreSQL/Flyway por perfil cloud; Dockerfiles multietapa, usuario no root, healthchecks y definición Swarm.
- Corrección del wrapper Maven para directorios Windows sin propiedad `Target` indexable.
- Validación de textos de hasta 255 caracteres para devolver HTTP 400 antes de violar las columnas SQL.
- Validación estricta de `citaId` positivo entero y `eventId` no vacío en Lambda; rechaza booleanos y decimales.
- Perfil `persistent` para H2 en disco con escritura síncrona. La prueba detectó pérdida con cierre abrupto y escritura diferida; pasó al aplicar `WRITE_DELAY=0`.
- Pruebas de CRUD, relaciones, cascada, IDs enviados por cliente, JSON inválido, outbox/reintento/rollback, lectura idempotente y Lambda.
- CI ejecuta pruebas en push/PR. Publicación y despliegue quedan condicionados a ejecución manual en main con `deploy_cloud=true`; requieren autorización y configuración previa.
- Script `scripts/validate-local.ps1` reproduce build, pruebas, reinicio, Postman y carga; cierra el servidor que inicia.

## Resultados ejecutados

Última validación integral: `scripts/validate-local.ps1`, salida **VALIDACION LOCAL OK**, código de salida 0.

| Comprobación | Resultado real | Evidencia local |
|---|---|---|
| Maven API `clean verify` | BUILD SUCCESS; 8 pruebas, 0 fallos, 0 errores, 0 omitidas | `evidence/build-api.log`, `target/surefire-reports/` |
| Maven notificaciones `clean verify` | BUILD SUCCESS; 3 pruebas, 0 fallos, 0 errores, 0 omitidas | `evidence/build-notificaciones.log`, `notificaciones/target/surefire-reports/` |
| Lambda, código exacto extraído de CloudFormation | 5 pruebas correctas: escritura condicional, duplicado, reintento, entradas inválidas y lote parcial | `evidence/lambda-tests.log`, `scripts/test_lambda.py` |
| Postman mediante Newman | 22 peticiones y 37 aserciones; 0 fallos | `evidence/postman.log`, `evidence/postman.xml` |
| Persistencia del JAR entre dos JVM | Correcta: crea barbero/cita, termina proceso, reinicia, consulta, actualiza y borra en cascada | `evidence/persistence.log`, `scripts/test_persistence.py` |
| Arranque de ambos JAR | `/actuator/health` devolvió UP en puertos locales 18080/18081 | `evidence/api.log`, `evidence/notificaciones.log` |
| YAML Compose, Actions y CloudFormation | Sintaxis válida con reconocimiento de tags AWS | Validación local mediante paquete `yaml` |
| Bash de despliegue | `bash -n scripts/deploy.sh`, salida 0 | Script revisado sin ejecutarlo |
| Diagrama draw.io | XML válido; 34 celdas; componentes y flujos revisados en el archivo | `docs/arquitectura.drawio` |
| Integridad de cambios | `git diff --check` sin errores | Git local |

Las trazas de error dentro de `lambda-tests.log` corresponden a los escenarios negativos intencionales; el resultado de unittest es OK. Maven emite advertencias de instrumentación de Mockito y commons-logging que no impiden los builds.

### Carga local de la última ejecución

GET `/api/barberos`, una JVM y H2, sin Docker ni red cloud. Una ejecución por escenario; no es un benchmark estadístico ni evidencia de escalado.

| Clientes concurrentes | Peticiones | Correctas / errores | RPS | p50 | p95 |
|---|---|---|---|---|---|
| 5 | 100 | 100 / 0 | 451,07 | 6,32 ms | 11,89 ms |
| 50 | 1.000 | 1.000 / 0 | 1.258,91 | 31,14 ms | 65,40 ms |

Fuentes: `evidence/load-5.log` y `evidence/load-50.log`. Los valores dependen del equipo y no permiten inferir resultados con PostgreSQL, varias réplicas o AWS.

### Artefactos generados

| Archivo | SHA-256 |
|---|---|
| `target/api_barberia-0.0.1-SNAPSHOT.jar` | `FC5698471581C874407FC180AD497CF753E529FCE297A8680A82C4D93596B11B` |
| `notificaciones/target/notificaciones-0.0.1-SNAPSHOT.jar` | `34BE91329277FD2CC2F49155D911CEA8A1DAE99D4110628C9F77231654AA7B8E` |

Los JAR, logs y herramientas temporales se conservan localmente y se excluyen de Git. Una recompilación puede cambiar los hashes. Las evidencias no se sustituyen por archivos precompilados de Descargas.

## Matriz de los 20 indicadores

Fuente: `C:\Users\vicen\Downloads\EFT_JVY0101_Estudiante.pdf`, pauta de 10 páginas. Se revisaron los veinte IE y sus ponderaciones. “Validado localmente” describe evidencia técnica, no aprobación de la presentación. Los IE4–7, IE9 y IE11–20 pertenecen a la dimensión de presentación y deben demostrarse con voz del estudiante.

| IE | Peso | Requisito | Estado y evidencia | Pendiente |
|---|---|---|---|---|
| 1 | 6% | Diagrama general | Revisado estáticamente: draw.io identifica API, notificaciones, Swarm, PostgreSQL, SQS, Lambda, DynamoDB, CI y registro | Revisar visualmente/exportar imagen para AVA; no se realizó entrega |
| 2 | 4% | Flujos e integración cloud | Revisado estáticamente: JDBC/JPA, HTTPS SDK, event source mapping, DLQ, OIDC/CLI y SSH están rotulados | Validar contra topología efectivamente desplegada |
| 3 | 4% | Capas y Spring Boot | Validado localmente: controller/service/repository/model, inyección por constructor, contextos y pruebas | Revisión académica del diseño |
| 4 | 8% | REST funcional | Validado localmente: API CRUD y controladores de notificaciones; lectura con H2 y consulta con mock | Demostración individual y consulta DynamoDB real |
| 5 | 5% | Pruebas de peticiones y errores | Validado localmente: Newman 22/37, JUnit 11; casos 400/404 y errores de eventos | Mostrar evidencias y completar escenario cloud end-to-end |
| 6 | 6% | Conexión relacional y POM | Validado con H2 en ambos servicios; PostgreSQL/Flyway configurados | Ejecutar ambos esquemas y migraciones en PostgreSQL real |
| 7 | 6% | CRUD con persistencia | Validado: CRUD/cascada y reinicio de API con H2 disco; lecturas persistidas en H2 de pruebas | Persistencia cloud/reinicio de réplica y explicación individual |
| 8 | 3% | Mapeo JPA y relaciones | Validado localmente: OneToMany/ManyToOne, FK, lectura y eliminación en cascada | Verificar mismas restricciones en PostgreSQL |
| 9 | 3% | Maven y artefactos ejecutables | Validado: dos clean verify, dos JAR y ambos healthchecks UP, JDK 21 | Mostrar comandos y resultados en video |
| 10 | 3% | Git y ramas | Historial original conservado; ramas locales main, develop y feature/integracion-eft; commits descriptivos | No se fabricó historia previa ni se publicó el repositorio |
| 11 | 3% | Dockerfile e imagen funcional | Parcial: dos Dockerfiles multietapa con Java 21, usuario no root y healthcheck | Construir y ejecutar imágenes; Docker no está instalado/disponible |
| 12 | 3% | Compose compatible con Swarm | Parcial: YAML válido; 3 servicios, redes overlay, volumen, secretos y réplicas | Ejecutar `docker stack config` y despliegue real |
| 13 | 6% | CI/CD de microservicios cloud | Parcial: workflow con build/test, imágenes por SHA y CD definido | Configurar entorno/credenciales/hosts y ejecutar remotamente con autorización |
| 14 | 3% | Configuración cloud en pipeline | Parcial: CloudFormation y verificaciones de SQS/DynamoDB/Lambda declaradas | Validación oficial y ejecución AWS; EC2/red requieren preparación adicional |
| 15 | 5% | Pipeline exitoso y servicios cloud | Bloqueado: no hay ejecución remota ni URL cloud validada | Autorizar publicación y despliegue; aportar entorno AWS preparado |
| 16 | 6% | Swarm manager/worker | Bloqueado: definición y guía disponibles, sin clúster ejecutado | Docker Engine y dos nodos accesibles, configuración de red/secretos |
| 17 | 3% | Escalado bajo carga | Parcial: carga local correcta y comandos de escalado documentados | Medir 1/2/3 réplicas en Swarm, con métricas y repetición por escenario |
| 18 | 10% | FaaS y cola integradas | Parcial: outbox probado y Lambda 5/5 con mocks; SQS/DLQ/DynamoDB declarados | Ejecutar flujo real, reintentos, DLQ e idempotencia en AWS |
| 19 | 8% | Video ordenado y lenguaje técnico | Pendiente: no existe video individual generado o revisado | Grabar 5–15 minutos con hilo conductor y explicación propia |
| 20 | 5% | Audio claro | Pendiente: sin audio para evaluar | Grabar voz del estudiante y revisar volumen/ruido |

La pauta menciona dos demostraciones bajo IE18 (FaaS y cola); se tratan como un único indicador de 10%, no como un IE21.

## Bloqueos y pasos restantes

1. Docker no se encontró en PATH ni en su ubicación habitual de Docker Desktop. No se instaló un servicio de sistema ni se modificó virtualización del equipo. Se necesita un motor Docker disponible para verificar imágenes y Swarm.
2. Las migraciones PostgreSQL no se ejecutaron contra un servidor real. H2 y mocks no prueban dialecto PostgreSQL, bloqueos entre réplicas, permisos IAM, red o consistencia DynamoDB.
3. AWS y GitHub Actions no se ejecutaron por la restricción expresa de publicación/gasto. Hace falta autorización, cuenta/región, roles OIDC/IAM, dos nodos, acceso SSH y secretos de despliegue. La plantilla no crea las instancias EC2 ni su red. No se buscaron ni extrajeron credenciales privadas.
4. La consulta productiva de notificaciones requiere DynamoDB: un healthcheck local UP no prueba esa dependencia externa. Las pruebas de lectura sustituyen el repositorio de notificaciones con un mock y mantienen JPA/H2 reales.
5. El video, la entrega AVA/correo, las justificaciones y reflexiones individuales siguen a cargo de los estudiantes. No se enviaron comunicaciones al docente.

La guía de ejecución conserva los pasos concretos para construir, desplegar, escalar y obtener evidencias cuando estén disponibles esas condiciones. No corresponde atribuir una nota o un porcentaje logrado sin esas demostraciones.

## Uso de IA y revisión personal

Se utilizó OpenAI Codex para integrar archivos, revisar código y configuración, corregir defectos, añadir/ejecutar pruebas y elaborar este registro técnico de resultados. El estudiante debe revisar el contenido y declarar este uso conforme a la pauta. Este informe no contiene reflexiones personales ni pretende reemplazar las justificaciones técnicas individuales requeridas para la evaluación.
