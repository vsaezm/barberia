# Informe técnico EFT JVY0101 — Fases 08 a 11

Actualizado el **6 de diciembre de 2026**, America/Santiago. La Fase 08 está cerrada en `0dd1f75`; la Fase 09 local se integró en `2d1c30e`. El despliegue real posterior en AWS Academy completó **11 comprobaciones de integración**, conservadas en [resultado cloud](evidencias/academy/integration-result.json).

Se desplegaron dos EC2 independientes con Docker Swarm, PostgreSQL y ambos microservicios Java 17. Se verificó el flujo API → outbox → SQS → Lambda → DynamoDB → notificaciones, idempotencia, DLQ, migraciones y persistencia. La infraestructura usa exclusivamente la cuenta Academy `214325065388`, perfil `barberia-academy`, región `us-east-1`, LabRole y LabInstanceProfile existentes.

| Réplicas API | Peticiones | Errores | p50 ms | p95 ms |
|---|---:|---:|---:|---:|
| 1 | 30 | 0 | 14,51 | 36,25 |
| 2 | 60 | 0 | 17,92 | 304,45 |
| 3 | 90 | 0 | 29,39 | 349,40 |

Son muestras breves con concurrencia 2/4/6, no una prueba estadística de mejora: las latencias aumentaron en estos escenarios. Se comprobó distribución entre nodos durante el escalado y persistencia de datos. PostgreSQL permanece fijado al manager; no hay replicación de base de datos ni tolerancia demostrada a caída de AZ.

Se corrigieron errores reales de políticas SQS, generación CRLF, comprobaciones HTTP sin timeout, conteo Flyway y parser AWS CLI. La prueba inicial de reinicio directo del contenedor PostgreSQL dejó una tarea fuera del control de Swarm. Se recuperó el volumen mediante actualización del servicio y se cambió su política a `condition: any`; se verificaron después cita, lectura y checksums. Los intentos fallidos se conservan y la reanudación no repitió los escenarios de carga aprobados.

**CI/CD:** el workflow está adaptado a Academy mediante un runner Windows dedicado con el perfil local, sin OIDC ni exportación de claves. Su ejecución en GitHub sigue pendiente porque no se autorizó publicar. **No se afirma que una ejecución SSM equivalga a GitHub Actions aprobado.** El video y audio individuales también permanecen pendientes.

Presupuesto previo: **1,2928 USD con reserva**, inferior al máximo autorizado de 5 USD. Véanse [costos](COSTOS-ACADEMY.md), [operación y apagado](FASES-09-11-ACADEMY.md) y [diagrama de arquitectura real](arquitectura-academy.png). Se conserva el historial original `9a6f6a175015574ab365a15bd112a7082938884c`; no se publicó en GitHub ni se modificaron recursos ajenos.

## Validación local anterior conservada

Fase 09 local: dos motores DinD aislados, 16 comprobaciones, 120 peticiones con 1/2/3 réplicas y cuatro tareas saludables. Fase 08: 18 comprobaciones Docker/PostgreSQL. No se repitieron estas suites completas; la evidencia nueva corresponde a AWS real y regresiones de infraestructura.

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
| 1 | 6% | Diagrama general | Actualizado draw.io y SVG/PNG Academy; revisado visualmente | Entrega académica |
| 2 | 4% | Flujos e integración cloud | Validado: outbox, SQS, Lambda, DynamoDB, JDBC y overlay en EC2 | Explicación individual |
| 3 | 4% | Capas y Spring Boot | Validado: dos servicios, capas, inyección y contextos | Explicación individual |
| 4 | 8% | REST funcional | CRUD y consultas reales en EC2; DynamoDB y lecturas persistentes | Demostración individual |
| 5 | 5% | Peticiones y errores | 11 comprobaciones cloud; 180 peticiones sin errores; DLQ real | Mostrar evidencias |
| 6 | 6% | Conexión relacional y POM | PostgreSQL 16.16, Flyway y Hibernate reales en ambos servicios | Explicar dependencias |
| 7 | 6% | CRUD persistente | Cita y lectura conservadas tras recuperación Swarm de DB y recreación de notificaciones | Explicar recuperación y límites |
| 8 | 3% | JPA y relaciones | Validado en PostgreSQL; relación, claves, cascada y lecturas | Explicación del modelo |
| 9 | 3% | Maven y artefactos | JDK 21 para compilar; objetivo y runtime Java 17 | Mostrar comandos |
| 10 | 3% | Git, ramas y commits | Historial original y commits locales descriptivos conservados | Publicación remota no autorizada |
| 11 | 3% | Dockerfile e imágenes | Imágenes verificadas reutilizadas en EC2; SHA-256 de traslado y Java real | Presentación individual |
| 12 | 3% | Compose/Swarm | Stack real EC2: 3 servicios, secreto, overlay y volumen persistente | Presentación individual |
| 13 | 6% | Pipeline CI/CD cloud | Workflow Academy implementado; CD manual en runner dedicado | Publicar, registrar runner y ejecutar GitHub Actions |
| 14 | 3% | Configuración cloud en pipeline | CloudFormation desplegado realmente; CD usa SSM y perfil Academy; IaC validada | Validar job desde GitHub con autorización |
| 15 | 5% | Pipeline exitoso en nube | Despliegue SSM aprobado; corrida GitHub Actions pendiente | Autorización de publicación y ejecución real |
| 16 | 6% | Swarm manager/worker | Dos EC2 independientes Ready/Active y servicios comunicados | Explicar límite de una AZ y PG sin réplica |
| 17 | 3% | Escalabilidad bajo carga | 1/2/3 réplicas en EC2; 30/60/90 peticiones sin errores; p50/p95 registrados | No inferir mejora estadística; exposición individual |
| 18 | 10% | FaaS y colas | SQS, Lambda, DynamoDB, duplicados y traslado de mensaje inválido a DLQ comprobados | Demostración individual |
| 19 | 8% | Video estructurado | Pendiente | Video individual de 5–15 minutos, voz y explicación propias |
| 20 | 5% | Audio claro | Pendiente | Grabación y revisión de volumen/ruido |

IE18 reúne FaaS y cola en un único indicador del 10%. No corresponde atribuir 20/20 sin la corrida CI/CD remota y las evidencias personales faltantes.

## Estado final y límites

Fase 09 cloud y componente serverless de Fase 10 comprobados. Fase 11 reúne evidencias reales, regresiones, diagrama y matriz. La corrida GitHub Actions y los indicadores personales requieren intervención/autorización; no se atribuye 20/20 ni una calificación académica.

La retirada presupuestaria del entorno temporal, el respaldo local y los IDs de recursos se documentan en [Fases 09–11 Academy](FASES-09-11-ACADEMY.md). Las evidencias sobreviven al retiro de recursos. Los entornos Docker de otras fases y proyectos se conservan.

## Uso de IA

OpenAI Codex se utilizó para integrar código, configurar contenedores, corregir defectos, automatizar pruebas y registrar resultados. Los estudiantes deben revisar el contenido y declarar este uso. Las justificaciones, conclusiones y reflexiones individuales exigidas por la pauta deben elaborarlas los estudiantes; este documento es un registro técnico de ejecución.
