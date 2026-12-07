# Fases 09–11: despliegue real en AWS Academy

Fecha de trabajo: 6 de diciembre de 2026, America/Santiago. Los servicios AWS registran los eventos en UTC, por lo que sus marcas posteriores a las 21:00 locales corresponden al 7 de diciembre UTC.

Se retoma `main` desde `2d1c30e`; la Fase 08 (`0dd1f75`) y la validación Swarm local se conservan. No se reconstruyen imágenes ni se repiten las pruebas Java/Postman anteriores porque no cambió el código Java. Compilación original JDK 21, objetivo y ejecución Java 17.

## Identidad, permisos y presupuesto

Todas las llamadas locales usan explícitamente `--profile barberia-academy --region us-east-1` y verifican la cuenta `214325065388`. El inventario inicial mostró cero EC2 y ningún recurso Barbería; el stack del laboratorio se conservó intacto. `LabRole` y `LabInstanceProfile` estaban disponibles. La lectura detallada de políticas IAM fue denegada por el laboratorio; los permisos necesarios se verificaron mediante las operaciones reales de CloudFormation, EC2, SSM y los servicios de aplicación.

No se crearon roles IAM ni proveedores OIDC. Lambda usa LabRole; las EC2 usan LabInstanceProfile. Los SDK Java obtienen credenciales de IMDSv2; las credenciales temporales no se incorporan a imágenes, repositorio ni artefactos. El token operativo de unión Swarm se transmite al worker por SSM, sin imprimirlo ni guardarlo en las evidencias locales; no se exportan claves AWS ni claves SSH.

El presupuesto previo está en [COSTOS-ACADEMY.md](COSTOS-ACADEMY.md): 1,2928 USD previstos con reserva para tres horas, por debajo de los 5 USD autorizados. No se interpreta el crédito educativo mostrado como un saldo verificado mediante facturación.

## Infraestructura y despliegue

Stacks propios: `barberia-eft-academy-cloud` y `barberia-eft-academy-compute`, identificados con `Project=barberia-eft-academy`.

| Recurso | Configuración |
|---|---|
| EC2 manager | `i-0f6b207e80f0ef1a9`, t3.medium, IP privada 172.31.0.62 |
| EC2 worker | `i-08877371990ecd348`, t3.medium, IP privada 172.31.15.215 |
| Red | VPC existente, subred us-east-1a, grupo exclusivo sin entrada desde Internet |
| Swarm | Docker 25.0.18 instalado por Amazon Linux; manager y worker Ready/Active |
| Persistencia | PostgreSQL 16.16, volumen local del manager sobre gp3 cifrado |
| Aplicaciones | API y notificaciones Spring Boot 3.5.6, JRE 17.0.21.1, perfil cloud |
| Mensajería | SQS con cifrado SSE, visibilidad 120 s, reintentos 5 y DLQ |
| FaaS | Lambda Python 3.12, 128 MiB, timeout 15 s, lotes parciales, concurrencia del consumidor máxima 2 |
| NoSQL | DynamoDB on-demand, clave eventId y GSI CitaIndex; escritura idempotente |
| Artefactos | S3 privado cifrado, bloqueo público y expiración de un día |

Las imágenes existentes se transfieren mediante `docker save` → S3 privado → `docker load`, con SHA-256 del archivo verificado en ambos nodos. Docker Desktop almacena imágenes OCI; los identificadores de manifiesto pueden diferir de los identificadores de configuración mostrados por Docker 25 al cargarlas. La evidencia del archivo conserva la correspondencia.

No hay ingreso público SSH, HTTP, PostgreSQL ni Swarm. Los únicos ingresos del grupo son 2377/TCP, 7946/TCP/UDP, 4789/UDP y ESP entre miembros del propio grupo. Las APIs publicadas por Swarm se prueban desde loopback mediante SSM. Las IPv4 dinámicas sirven para salida a AWS y descarga de paquetes. No hay NAT Gateway, ALB, EIP ni RDS.

Los dos nodos son EC2 independientes en la misma AZ; no se afirma tolerancia a caída de zona. PostgreSQL tiene persistencia, pero no replicación ni failover automático ante pérdida del manager.

## Correcciones encontradas en AWS

1. SQS rechazó una política cuya sentencia contenía dos recursos. Se separaron las políticas TLS por cola tanto en la plantilla general como en la variante Academy. El primer stack fallido se retiró automáticamente; el segundo terminó `CREATE_COMPLETE`. Se conserva el intento fallido.
2. Un archivo de entorno generado en Windows introdujo CRLF en las etiquetas de imagen. El generador ahora escribe LF explícito.
3. La comprobación HTTP sin timeout quedó esperando durante el arranque. Se canceló esa comprobación, conservando los servicios, y se usaron IPv4 loopback y tiempos acotados. No se atribuye una causa de red que no haya sido demostrada.
4. La prueba Flyway contaba también la fila interna de creación de esquema. Se cuentan versiones no nulas, conservando los checksums reales de las tres migraciones.
5. En Python 3.9 se captura explícitamente `socket.timeout`; las respuestas vacías válidas de AWS CLI se interpretan como objeto vacío.
6. `docker restart` sobre una tarea Swarm terminó su estado administrado con código cero; `on-failure` no la reemplazó y el contenedor arrancado directamente quedó sin DNS de servicio. Se detuvo únicamente esa tarea huérfana, se recuperó PostgreSQL con `docker service update --force` y se cambió su política a `any`. La aplicación recuperó cita y lectura previas; los checksums Flyway permanecieron idénticos. Las futuras pruebas recrean el servicio, no el contenedor administrado.
7. La lectura remota de logs históricos de Swarm no terminó; se canceló sólo esa lectura. El capturador incorpora ahora timeout y marca los logs parciales. Los resultados de pruebas y el respaldo PostgreSQL se conservaron completos.

## Resultados comprobados

La integración terminó `PASS` el **7 de diciembre a las 02:07:03 UTC** (6 de diciembre, 23:07:03 en Santiago), con **11 comprobaciones aprobadas**. El flujo inicial comenzó a las 01:56:33 UTC y se reanudó exclusivamente desde las interrupciones registradas.

- Ambos endpoints `UP`; tres migraciones Flyway exitosas, sin cambiar SQL ni checksums.
- Cita 4 y evento `9e7b82f4-dfc7-4bb2-a84b-00e0d7c22d22`: API/outbox → SQS → Lambda → DynamoDB → consulta de notificaciones.
- Dos entradas Lambda de procesamiento del mismo evento; el registro DynamoDB y su timestamp permanecieron idénticos.
- Escalado 1/2/3: 30/60/90 peticiones con concurrencia 2/4/6; cero errores. No se afirma mejora de latencia ni significación estadística.
- Cita y lectura de las 01:56:41 UTC conservadas tras la recuperación del servicio PostgreSQL y posterior recreación de notificaciones.
- Mensaje inválido `cfa9043d-80ab-408b-97c5-e74c6c7625d1`: cinco fallos registrados por Lambda y recepción real desde la DLQ; luego eliminado por la prueba.
- Limpieza CRUD de datos sintéticos y respuestas 404 posteriores verificadas. Estado final del stack: API 2/2, PostgreSQL 1/1, notificaciones 1/1.

Durante las pruebas las tareas se distribuyeron entre ambos nodos. Tras las recuperaciones, el cierre dejó dos API en worker y PostgreSQL/notificaciones en manager. La preferencia `spread` no garantiza redistribución automática de tareas ya existentes; el diagrama representa ese estado final.

## CI/CD y restricciones Academy

`.github/workflows/ci-cd.yml` mantiene CI en PR/push: compilación JDK 21/Java 17, pruebas Java, Postman, Lambda, persistencia y validación IaC. Incluye tres regresiones nuevas de infraestructura: política SQS válida, ausencia de IAM nuevo y aislamiento/temporizador de presupuesto.

CD se inicia manualmente, requiere CI correcto, rama main y entorno protegido `academy`. Usa un runner Windows **dedicado y de confianza**, con etiquetas `self-hosted`, `Windows`, `barberia-academy`, Docker Desktop y Python/AWS CLI disponibles. El perfil local Academy debe estar vigente en la cuenta del usuario que ejecuta el runner. No instalar el runner como servicio bajo una cuenta distinta sin verificar su perfil. No ejecutar PR de terceros en este runner.

`scripts/academy_pipeline.py` verifica la cuenta, exige nodos ya activos, construye imágenes etiquetadas por commit, las transfiere al bucket privado, despliega mediante SSM y ejecuta smoke real. No crea nuevas EC2 ni registra runners. El límite de tiempo del job es 35 minutos; cada nuevo encendido requiere revisar presupuesto y expiración de la sesión del laboratorio.

**Estado histórico al 6 de diciembre: no se había publicado ni ejecutado GitHub Actions**: el usuario no autorizó publicación. Quedan pendientes publicar los commits, configurar el entorno con aprobación, registrar el runner y ejecutar una corrida real. No se presenta la ejecución local/SSM como una ejecución GitHub Actions exitosa.

## Operación y conservación del crédito

Usar desde el repositorio con Python instalado o `.tools/python/python.exe`:

```powershell
python scripts/academy.py status
python scripts/academy.py stop
```

`stop` actúa sólo sobre los IDs obtenidos del stack propio y comprueba identidad y etiqueta. Detiene cómputo e IPv4 dinámica, pero **EBS sigue cobrando**. El temporizador `barberia-autostop.timer` apaga cada nodo a las tres horas de su arranque; se activa también en futuros arranques.

Para retirar completamente esta instalación temporal, guardar primero respaldo y evidencias; luego:

```powershell
python scripts/academy.py delete compute
# Esperar DELETE_COMPLETE antes de retirar el bucket/serverless.
python scripts/academy.py delete cloud
```

La eliminación de compute termina ambos nodos y borra sus discos. La eliminación de cloud vacía exclusivamente el bucket obtenido del stack propio y retira sus colas, Lambda, logs y DynamoDB. Las plantillas Academy tienen eliminación de datos deliberada; la plantilla general conserva su estrategia de retención de DynamoDB. No ejecutar esta limpieza si se desea conservar datos sin respaldarlos.

## Evidencias y alcance de la entrega

Las respuestas seleccionadas AWS/SSM están en [evidencias/academy](evidencias/academy/); contienen IDs, estados, timestamps y resultados, no secretos. Los intentos fallidos o cancelados no se reclasifican como aprobados. La matriz actual está en [INFORME-EFT.md](INFORME-EFT.md). El [diagrama Academy](arquitectura-academy.png) representa la topología desplegada; draw.io conserva también las páginas históricas.

La presentación individual, el video de 5–15 minutos y su audio requieren participación de los estudiantes. No corresponde afirmar aprobación académica automática de los veinte indicadores.

## Continuación autorizada — 7 diciembre 2026

El propietario autorizó publicación sin force push y ejecución real CI/CD. Auditoría previa: 180 blobs históricos y evidencias pendientes examinados, sin patrones de secretos detectados. El único colaborador con escritura es vsaezm. Se utiliza runner efímero, con etiqueta exclusiva, para despacho manual por el propietario desde main; los PR usan runners hospedados sin perfil AWS local. Se retirará el runner al concluir.

Cost Explorer mostró 0 USD, dato sujeto a retraso. La sesión EC2 anterior duró aproximadamente 31 minutos (cómputo/IPv4/EBS estimados 0,052 USD); se conserva una reserva acumulada de 2,60 USD para ambas sesiones, serverless y artefactos, inferior al máximo de 5 USD. Se recrean sólo dos EC2 y se reutiliza el stack serverless existente.

## Resultado final CI/CD — 7 diciembre 2026

Publicación autorizada sin force push. CI run `47831877126` aprobado. Run manual `47832012765` aprobado, incluyendo CD real del commit `79ab951`: imágenes de ambos microservicios, transferencia privada S3, manager/worker Swarm, healthchecks y smoke CRUD/serverless real. Primer intento CD falló por `AWS_IO_SOCKET_NOT_CONNECTED`; se reintentó sólo ese job con `s3.preferred_transfer_client=classic` y concurrencia 2 en configuración local sin claves. CI no se repitió durante el reintento.

Runner Windows 2.338.2, efímero de un job; registro retirado automáticamente y cero runners confirmados por API. Entorno Academy limitado a main; job exige propietario vsaezm, repositorio esperado y despacho manual; todos los colaboradores externos requieren aprobación. No se almacenaron credenciales AWS en GitHub.

El estado anterior de los apartados de preparación se conserva como contexto histórico y queda actualizado por este cierre. Los recursos nuevos y pasos reales están en `docs/evidencias/cicd/`; el diagrama del 6 de diciembre sigue siendo una evidencia histórica, con IDs distintos de la sesión CD del día 7.

Cierre reforzado: [run 47835983633](https://github.com/vsaezm/barberia/actions/runs/47835983633) **success**, commit `28bf7f3`. Evento nuevo `61c5197f-c4a0-424b-8a6a-317121b56484`, procesado a las **14:02:24 UTC / 11:02:24 Santiago del 7 diciembre 2026**. Evidencia SSM `ssm-b774bec2-8068-4da3-a749-98cf22704a1c.json` y logs Lambda guardados en `docs/evidencias/cicd/`. Esta ejecución sustituye al smoke anterior para acreditar la integración de un evento fresco.

Retirada final confirmada el 7 diciembre 2026 a las 14:07:38 UTC / 11:07:38 Santiago: ambos stacks propios `DELETE_COMPLETE`, instancias terminadas sin discos adjuntos, cero runners registrados. Se conserva solamente el stack del laboratorio. Evidencia: `docs/evidencias/cicd/final-cleanup.json`.
