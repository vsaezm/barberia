# Informe técnico EFT JVY0101 — Fases 08 a 11

Actualizado el **7 de diciembre de 2026**, America/Santiago. La Fase 08 está cerrada en `0dd1f75`; la Fase 09 local se integró en `2d1c30e`. El despliegue real posterior en AWS Academy completó **11 comprobaciones de integración**, conservadas en [resultado cloud](evidencias/academy/integration-result.json).

Se desplegaron dos EC2 independientes con Docker Swarm, PostgreSQL y ambos microservicios Java 17. Se verificó el flujo API → outbox → SQS → Lambda → DynamoDB → notificaciones, idempotencia, DLQ, migraciones y persistencia. La infraestructura usa exclusivamente la cuenta Academy `214325065388`, perfil `barberia-academy`, región `us-east-1`, LabRole y LabInstanceProfile existentes.

| Réplicas API | Peticiones | Errores | p50 ms | p95 ms |
|---|---:|---:|---:|---:|
| 1 | 30 | 0 | 14,51 | 36,25 |
| 2 | 60 | 0 | 17,92 | 304,45 |
| 3 | 90 | 0 | 29,39 | 349,40 |

Son muestras breves con concurrencia 2/4/6, no una prueba estadística de mejora: las latencias aumentaron en estos escenarios. Se comprobó distribución entre nodos durante el escalado y persistencia de datos. PostgreSQL permanece fijado al manager; no hay replicación de base de datos ni tolerancia demostrada a caída de AZ.

Se corrigieron errores reales de políticas SQS, generación CRLF, comprobaciones HTTP sin timeout, conteo Flyway y parser AWS CLI. La prueba inicial de reinicio directo del contenedor PostgreSQL dejó una tarea fuera del control de Swarm. Se recuperó el volumen mediante actualización del servicio y se cambió su política a `condition: any`; se verificaron después cita, lectura y checksums. Los intentos fallidos se conservan y la reanudación no repitió los escenarios de carga aprobados.

**CI/CD aprobado en GitHub Actions:** [CI](https://github.com/vsaezm/barberia/actions/runs/47831877126) y [CI + CD real](https://github.com/vsaezm/barberia/actions/runs/47832012765), commit `79ab951`. El primer intento CD falló al transferir a S3; se reintentó sólo CD con cliente clásico, reutilizando CI aprobado. El despliegue y smoke cloud terminaron correctamente. El runner efímero se retiró y GitHub confirmó cero runners registrados.

Presupuesto inicial: **1,2928 USD con reserva**; reserva conservadora acumulada de las tres sesiones: **3,90 USD**, inferior al máximo autorizado de 5 USD. Facturación definitiva pendiente de consolidación. Véanse [costos](COSTOS-ACADEMY.md), [operación y apagado](FASES-09-11-ACADEMY.md) y [diagrama de arquitectura real](arquitectura-academy.png). Se conserva el historial original `9a6f6a175015574ab365a15bd112a7082938884c`. La rama main se publicó mediante push normal en [vsaezm/barberia](https://github.com/vsaezm/barberia).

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
| 10 | 3% | Git, ramas y commits | Historial y commits publicados sin force push en vsaezm/barberia | Presentación individual |
| 11 | 3% | Dockerfile e imágenes | Imágenes verificadas reutilizadas en EC2; SHA-256 de traslado y Java real | Presentación individual |
| 12 | 3% | Compose/Swarm | Stack real EC2: 3 servicios, secreto, overlay y volumen persistente | Presentación individual |
| 13 | 6% | Pipeline CI/CD cloud | CI y CD real GitHub Actions aprobados; runner efímero y entorno academy restringido a main | Presentación individual |
| 14 | 3% | Configuración cloud en pipeline | Despliegue por perfil Academy/SSM, imágenes por commit, infraestructura validada | Explicación individual |
| 15 | 5% | Pipeline exitoso en nube | Run 47835983633 success: construcción, traslado privado, Swarm y evento nuevo | Presentación individual |
| 16 | 6% | Swarm manager/worker | Dos EC2 independientes Ready/Active y servicios comunicados | Explicar límite de una AZ y PG sin réplica |
| 17 | 3% | Escalabilidad bajo carga | 1/2/3 réplicas en EC2; 30/60/90 peticiones sin errores; p50/p95 registrados | No inferir mejora estadística; exposición individual |
| 18 | 10% | FaaS y colas | SQS, Lambda, DynamoDB, duplicados y traslado de mensaje inválido a DLQ comprobados | Demostración individual |
| 19 | 8% | Video estructurado | Pendiente | Video individual de 5–15 minutos, voz y explicación propias |
| 20 | 5% | Audio claro | Pendiente | Grabación y revisión de volumen/ruido |

IE18 reúne FaaS y cola en un único indicador del 10%. No corresponde atribuir 20/20 sin las evidencias personales de video y audio faltantes.

## Estado final y límites

Fase 09 cloud y componente serverless de Fase 10 comprobados. Fase 11 reúne evidencias reales, regresiones, diagrama y matriz. La corrida GitHub Actions ya está aprobada. Los indicadores 1–18 tienen evidencia técnica; su explicación individual sigue formando parte de la evaluación. IE19 y IE20 requieren grabar y revisar video/audio; no se atribuye una nota académica.

La retirada presupuestaria del entorno temporal, el respaldo local y los IDs de recursos se documentan en [Fases 09–11 Academy](FASES-09-11-ACADEMY.md). Las evidencias sobreviven al retiro de recursos. Los entornos Docker de otras fases y proyectos se conservan.

## Uso de IA

OpenAI Codex se utilizó para integrar código, configurar contenedores, corregir defectos, automatizar pruebas y registrar resultados. Los estudiantes deben revisar el contenido y declarar este uso. Las justificaciones, conclusiones y reflexiones individuales exigidas por la pauta deben elaborarlas los estudiantes; este documento es un registro técnico de ejecución.

## Cierre de la entrega — 7 diciembre 2026

Evidencias nuevas: `docs/evidencias/cicd/`. La ejecución CD terminó el 7 de diciembre a las 13:48 UTC (10:48 en Santiago), antes del plazo de 19:00. La entrega técnica conserva los intentos fallidos y su corrección. El guion y comandos de grabación están en [VIDEO-EFT.md](VIDEO-EFT.md). Se retiran los recursos temporales después de la validación; las evidencias y el respaldo local sobreviven a esa retirada.

Cierre reforzado: [run 47835983633](https://github.com/vsaezm/barberia/actions/runs/47835983633) **success**, commit `28bf7f3`. Evento nuevo `61c5197f-c4a0-424b-8a6a-317121b56484`, procesado a las **14:02:24 UTC / 11:02:24 Santiago del 7 diciembre 2026**. Evidencia SSM `ssm-b774bec2-8068-4da3-a749-98cf22704a1c.json` y logs Lambda guardados en `docs/evidencias/cicd/`. Esta ejecución sustituye al smoke anterior para acreditar la integración de un evento fresco.

Retirada final confirmada el 7 diciembre 2026 a las 14:07:38 UTC / 11:07:38 Santiago: ambos stacks propios `DELETE_COMPLETE`, instancias terminadas sin discos adjuntos, cero runners registrados. Se conserva solamente el stack del laboratorio. Evidencia: `docs/evidencias/cicd/final-cleanup.json`.
