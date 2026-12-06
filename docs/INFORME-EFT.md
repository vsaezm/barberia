# Informe técnico EFT JVY0101 — Fases 08 y 09

Actualizado el **6 de diciembre de 2026**, America/Santiago. La Fase 08 finalizó con **18 comprobaciones de integración aprobadas**; su cierre verificado está en el commit `0dd1f75`. La Fase 09 añade validación de Swarm local y preparación AWS, descritas a continuación.

La extensión Barberia-EFT sigue integrada en el repositorio original. Se conserva el commit `9a6f6a175015574ab365a15bd112a7082938884c`, sin reescribir historia. No se publicaron commits ni imágenes, no se contrataron recursos cloud y no se eliminaron recursos de otros proyectos.

## Fase 09: avance y bloqueo externo

Se creó un clúster Swarm local con manager y worker en motores Docker-in-Docker aislados. PostgreSQL corre en manager y notificaciones en worker; las peticiones por VIP/overlay, CRUD y persistencia entre nodos fueron comprobadas. Se reutilizaron las imágenes de Fase 08 sin recompilar ni repetir sus pruebas.

Se verificó escalado manual de API a 1, 2 y 3 réplicas con 20, 40 y 60 peticiones, respectivamente, sin errores HTTP. Las muestras de latencia y CPU/memoria se guardan en `evidence/phase09/`; una ejecución por escenario no constituye prueba estadística de mejora de rendimiento. Los dos nodos comparten una máquina física, por lo que esta evidencia no acredita alta disponibilidad entre equipos.

El cierre de Fase 09 local registra **16 comprobaciones aprobadas** y cuatro tareas saludables: API 2/2, PostgreSQL 1/1 y notificaciones 1/1. Se corrigió un error del parser del script al recibir HTTP 204 sin cuerpo; la eliminación HTTP había terminado correctamente. Se reanudaron sólo la limpieza y las evidencias finales, sin repetir las cargas aprobadas. [Resultado final](evidencias/fase09/result.json), [nodos](evidencias/fase09/nodes-final.txt), [servicios](evidencias/fase09/services-final.txt) y [salud](evidencias/fase09/health.json).

AWS queda preparado, **no desplegado**: plantilla core para SQS/DLQ, Lambda, DynamoDB e IAM; nueva plantilla compute para dos EC2, security group, IMDSv2 y discos cifrados. `cfn-lint 1.61.0` y `docker stack config` pasan. Se añadió validación estática a CI, un bootstrap Swarm sin exposición del token, secreto con nombre propio y ejemplos de parámetros/confianza OIDC. No se ejecutaron llamadas a AWS ni GitHub Actions.

Bloqueo real para continuar a cloud: autorización de gasto y publicación de imágenes, cuenta/región, VPC y subredes, key pair, IP administrativa /32, presupuesto y rol de despliegue/OIDC. No se inventaron esos valores. Procedimiento y límites: [Fase 09](FASE-09.md).

El [diagrama draw.io](arquitectura.drawio) ahora tiene dos páginas: AWS preparado y Swarm local. Se generó y revisó visualmente una [imagen local](arquitectura-local.png), con su [SVG](arquitectura-local.svg).

## Resultado de la Fase 08 (evidencia conservada)

| Requisito | Resultado real | Evidencia |
|---|---|---|
| Construir las dos imágenes | Correcto; construcción multietapa de API y notificaciones | `evidence/phase08/build-images.log`, [imágenes](evidencias/fase08/images.json) |
| PostgreSQL en Docker | PostgreSQL **16.16**, volumen persistente propio | [contenedores](evidencias/fase08/containers.json), logs locales |
| Migraciones Flyway reales | API: V1/V2 en `public`; notificaciones: V1 en `notificaciones`; todas exitosas | [antes](evidencias/fase08/flyway-before.txt), [después](evidencias/fase08/flyway-after.txt) |
| Ambos microservicios en contenedores | Arrancan con Hibernate `validate` contra PostgreSQL | [arranque](evidencias/fase08/migrations-startup.txt) |
| Healthchecks | PostgreSQL, API y notificaciones: `healthy`; endpoints HTTP: `UP` | [resultado](evidencias/fase08/result.json), [contenedores](evidencias/fase08/containers.json) |
| CRUD y errores | Barberos, citas, relación JPA, precio inválido, barbero inexistente, eliminación y cascada correctos | `scripts/phase08.py`, resultado de integración |
| Lecturas de notificaciones | PUT idempotente, GET y DELETE con persistencia PostgreSQL real | Resultado de integración |
| Outbox | Se registra al crear una cita; entradas inválidas no generan citas/eventos; conserva el evento tras reiniciar | Resultado de integración |
| Persistencia tras reinicio | PostgreSQL reiniciado y ambos microservicios **recreados**; barbero, cita actualizada, lectura y outbox conservados | `restart-db.log`, `recreate-services.log`, resultado de integración |
| Flyway tras recreación | Mismas versiones/checksums; no vuelve a aplicar migraciones | Historial antes/después y log de arranque |
| Java 17 | Compilación local JDK **21.0.12+8**, objetivo `--release 17`, bytecode major **61**; contenedores ejecutan **17.0.21.1+2** | [Java API](evidencias/fase08/api-java.txt), [Java notificaciones](evidencias/fase08/notificaciones-java.txt) |

Docker Desktop **4.101.0**, Docker Engine **29.10.1**, contexto `desktop-linux`. El bloqueo inicial por WSL ausente quedó resuelto por la preparación del equipo realizada antes de reanudar. Los intentos fallidos iniciales no se presentan como ejecución exitosa: el registro final es `PASS`.

## Evidencias y trazabilidad

Los extractos verificables están versionados en `docs/evidencias/fase08/` y `docs/evidencias/fase09/`. Los manifiestos registran el commit de código y SHA-256 de cada evidencia; `.gitattributes` conserva sus bytes sin conversión de fin de línea. Los logs completos permanecen localmente en `evidence/`, fuera de Git. Las versiones anteriores del informe permanecen en el historial.

| Imagen local | Identificador Docker observado |
|---|---|
| `barberia-eft-phase08-api:local` | `sha256:ac069b27bfc4d224e7586f327f98712ba6b1c0c0e017fa5120af80659e04a74c` |
| `barberia-eft-phase08-notificaciones:local` | `sha256:b3d48fdc18980e02d7c842325e24bba4c3f2bb8f12f770025099d696609ba05e` |

Ambas imágenes ejecutan con usuario `10001:10001`, sin privilegios root. Se crearon únicamente recursos del proyecto `barberia-eft-phase08`. Las APIs se publican en loopback, puertos 18080/18081; PostgreSQL no tiene puerto publicado al host. El volumen, la red y el secreto local se conservan para inspección y nuevas ejecuciones.

La prueba termina eliminando por HTTP sus propios datos CRUD; quedan los datos de ejemplo y los eventos históricos del outbox. No se realizó limpieza global Docker ni se usó `down -v`.

## Pruebas y correcciones

Los reportes JUnit actuales reúnen **14 pruebas sin fallos, errores ni omisiones**: 10 de API y 4 de notificaciones. [Resumen por clase](evidencias/fase08/junit-summary.json). Se repitieron las regresiones Java necesarias por el cambio de versión objetivo y la separación de perfiles; después sólo las pruebas nuevas/corregidas. No se repitieron la colección Postman anterior, la carga H2 ni las pruebas Lambda ya aprobadas.

Resultados anteriores conservados como históricos: Postman 22 peticiones/37 aserciones, Lambda 5 pruebas y carga local H2 de 1.100 peticiones, todos sin fallos. La evidencia nueva de esta fase es el flujo de **18 comprobaciones sobre contenedores y PostgreSQL real**, no una reutilización de esos resultados.

Cambios relevantes:

- Restaurado Java 17 como objetivo de ambos POM y runtime Docker; JDK 21 permanece disponible para compilación local y en la etapa build de Docker.
- Añadidos Compose y automatización exclusivos de Fase 08, con verificación de propiedad de recursos antes de reutilizarlos.
- Extraída la configuración PostgreSQL compartida por los perfiles `cloud` y `docker-local`; las migraciones originales mantienen sus checksums.
- Separado el registro transaccional de outbox de su publicador SQS. En Docker local se registra realmente, sin llamar a AWS ni fingir envío.
- Añadida una fixture de consulta explícita para notificaciones, aislada al perfil local. Su estado es `FIXTURE_LOCAL`; las lecturas usan JPA/PostgreSQL reales.
- Normalizada la fecha de lectura a microsegundos, compatible con la precisión SQL, y comprobada la igualdad entre la respuesta inicial, PUT repetido y lectura posterior al reinicio.
- Corregida la configuración de las nuevas pruebas H2 para no requerir el directorio de secretos Docker en Windows. Estas pruebas no se confunden con la integración PostgreSQL.

## Matriz actualizada de los 20 indicadores

Fuente: pauta `EFT_JVY0101_Estudiante.pdf` de Descargas. “Validado” indica alcance técnico comprobado, **no una nota académica ni aprobación automática de la presentación**. Los IE4–7, IE9 y IE11–20 requieren también demostración individual.

| IE | Peso | Requisito | Estado técnico actual | Pendiente |
|---|---|---|---|---|
| 1 | 6% | Diagrama general | Actualizado draw.io en dos páginas; diagrama local exportado SVG/PNG y revisado visualmente | Entrega académica; revisión de topología AWS efectiva |
| 2 | 4% | Flujos e integración cloud | Overlay/JDBC entre nodos probados localmente; flujos AWS identificados como preparados | Contrastar flujos cloud tras despliegue |
| 3 | 4% | Capas y Spring Boot | Validado: capas, inyección, contextos, dos servicios arrancados | Explicación del diseño por estudiantes |
| 4 | 8% | REST funcional | Validado en contenedores: CRUD, consultas, errores y lecturas | Consulta DynamoDB real y demostración individual |
| 5 | 5% | Pruebas de peticiones y errores | Validado: 18 comprobaciones Docker/PostgreSQL y 14 JUnit actuales; Postman histórico | Mostrar evidencias; completar escenario AWS |
| 6 | 6% | Conexión relacional y POM | **Validado con PostgreSQL real en ambos servicios**, Flyway y Hibernate | Exponer dependencias/configuración en video |
| 7 | 6% | CRUD persistente | **Validado tras reinicio de PostgreSQL y recreación de microservicios** | Demostración individual |
| 8 | 3% | JPA y relaciones | **Validado en PostgreSQL**: relación, claves, cascada y tablas de lecturas | Explicación del modelo |
| 9 | 3% | Maven y artefactos | Validado: JAR compilados con JDK 21/objetivo 17 y ejecutados en JRE 17 | Mostrar comandos en video |
| 10 | 3% | Git, ramas y commits | Historial original, ramas y commits descriptivos; evidencias Fase 08 verificadas y versionadas | Publicación remota permanece sin autorización |
| 11 | 3% | Dockerfile e imágenes | **Validado: dos imágenes construidas, usuario no root, healthchecks y ejecución real** | Presentar construcción y decisiones propias |
| 12 | 3% | Compose/Swarm | **Stack Swarm local de tres servicios funcional**, overlay cifrada, volumen y secreto propios | Demostración individual y despliegue AWS |
| 13 | 6% | Pipeline CI/CD cloud | Workflow preparado, validación IaC añadida, despliegue manual protegido | OIDC/permisos/runner y ejecución remota autorizada |
| 14 | 3% | Configuración cloud en pipeline | Core serverless y compute EC2/red/IAM preparados; cfn-lint sin errores; core automatizado en workflow | Validación/ejecución AWS y aprovisionamiento compute inicial |
| 15 | 5% | Pipeline exitoso en nube | Pendiente; Docker local no equivale a cloud | Autorizar/configurar y ejecutar despliegue remoto |
| 16 | 6% | Swarm manager/worker | **Manager y worker locales activos**, servicios distribuidos y comunicación entre nodos comprobada | EC2 real y disponibilidad entre máquinas físicas |
| 17 | 3% | Escalabilidad bajo carga | **1/2/3 réplicas probadas**, 120 peticiones sin error; latencias y muestras de recursos registradas | Repeticiones estadísticas/cloud; demostrar en video |
| 18 | 10% | FaaS y colas | Outbox probado con PostgreSQL; pruebas Lambda previas correctas con mocks | SQS/Lambda/DynamoDB/DLQ reales; fixture local no los acredita |
| 19 | 8% | Video estructurado | Pendiente | Video individual de 5–15 minutos, voz y explicación propias |
| 20 | 5% | Audio claro | Pendiente | Grabación y revisión de volumen/ruido |

IE18 reúne FaaS y cola en un único indicador del 10%. No corresponde atribuir 20/20 ni una calificación sin las evidencias remotas y personales faltantes.

## Estado final y límites

La **Fase 08 está completada en su alcance local Docker/PostgreSQL**. Sus contenedores se encontraron detenidos al comenzar Fase 09 y no se modificaron. Sus endpoints de referencia, cuando se arranque ese entorno, son:

- API: `http://127.0.0.1:18080/actuator/health`.
- Notificaciones: `http://127.0.0.1:18081/actuator/health`.
- PostgreSQL: red interna del proyecto, volumen `barberia-eft-phase08_pgdata`.

Las notificaciones locales proceden de una fixture; las lecturas y el outbox se persisten realmente en PostgreSQL. Swarm y su escalado ya se comprobaron en el laboratorio local de Fase 09. Siguen pendientes entrega SQS, ejecución Lambda, IAM efectivo y disponibilidad cloud. La EFT completa también requiere video y reflexión individual.

Instrucciones para inspeccionar o reproducir: [Fase 08](FASE-08.md). No borrar `.local/phase08/db_password` mientras se conserve el volumen. No se guardaron credenciales en Git.

## Uso de IA

OpenAI Codex se utilizó para integrar código, configurar contenedores, corregir defectos, automatizar pruebas y registrar resultados. Los estudiantes deben revisar el contenido y declarar este uso. Las justificaciones, conclusiones y reflexiones individuales exigidas por la pauta deben elaborarlas los estudiantes; este documento es un registro técnico de ejecución.
