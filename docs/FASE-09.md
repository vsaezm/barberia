# Fase 09: Swarm local y preparación AWS

## Alcance y aislamiento

Se reutilizan las imágenes Java 17 aprobadas en Fase 08. El clúster local usa dos contenedores oficiales `docker:29-dind` con motores independientes: `eft-manager` y `eft-worker`. La red de control es interna, no se publica ningún puerto y no se monta el socket Docker del host. DinD requiere contenedores privilegiados; esta configuración se limita al laboratorio local, no al despliegue EC2.

El motor principal de Docker Desktop permanece fuera de Swarm. Los recursos de esta fase llevan el prefijo `barberia-eft-phase09`; las tareas del clúster interno pertenecen al stack `eft09`. No se reinician ni eliminan los contenedores, imágenes o volúmenes de otros proyectos. Los contenedores de Fase 08 estaban detenidos al comenzar y se conservaron en ese estado.

PostgreSQL está fijado al manager y notificaciones al worker, por lo que las operaciones de lectura verifican comunicación y persistencia entre nodos. La API usa preferencias de distribución y se prueba con 1, 2 y 3 réplicas, terminando en 2. Son dos motores/nodos, pero comparten un equipo físico: no equivale a alta disponibilidad entre máquinas independientes.

## Reproducir sólo cuando sea necesario

```powershell
$docker = "$env:LOCALAPPDATA\Programs\DockerDesktop\resources\bin\docker.exe"
$env:BARBERIA_EFT_WORKSPACE = (Get-Location).Path
& $docker --context desktop-linux compose -p barberia-eft-phase09 -f compose.phase09-nodes.yml up -d --wait
.\.tools\python\python.exe scripts/phase09.py --docker $docker
```

El script inicializa sólo los motores internos, incorpora el worker sin registrar el token, transfiere las imágenes por stdin, crea un secreto propio y despliega `stack.phase09.yml`. La carga mide `curl time_total` por el VIP, excluyendo el tiempo del cliente Docker. Cada escenario se ejecuta una vez; no demuestra mejora estadística ni autoescalado. Las muestras CPU/memoria son instantáneas posteriores, no series temporales del pico de carga.

La ejecución final completó 16 comprobaciones. Se corrigieron dos defectos de automatización: la copia de archivos al namespace DinD se reemplazó por stdin, y el parser de HTTP 204 se ajustó para respuestas sin cuerpo. El último cierre se reanudó sólo para limpieza/evidencias con `--resume-finalize`; las tres cargas aprobadas no se repitieron. El resultado conserva esta trazabilidad y el intento anterior permanece en `evidence/phase09/result-before-cleanup-fix.json`.

| Réplicas API | Concurrencia | Peticiones / errores | p50 | p95 |
|---|---|---|---|---|
| 1 | 2 | 20 / 0 | 7,762 ms | 28,083 ms |
| 2 | 4 | 40 / 0 | 11,124 ms | 31,262 ms |
| 3 | 6 | 60 / 0 | 12,866 ms | 97,421 ms |

Estado final: API 2/2, PostgreSQL 1/1 y notificaciones 1/1; ambos nodos Ready/Active y el motor exterior continúa con Swarm inactivo. El aumento de latencia bajo mayor concurrencia no se presenta como una mejora de rendimiento. Evidencias versionadas: `docs/evidencias/fase09/`.

Para inspeccionar sin repetir pruebas:

```powershell
& $docker --context desktop-linux exec barberia-eft-phase09-manager-1 docker node ls
& $docker --context desktop-linux exec barberia-eft-phase09-manager-1 docker stack services eft09
& $docker --context desktop-linux exec barberia-eft-phase09-manager-1 docker stack ps eft09
```

## Infraestructura AWS preparada, sin desplegar

`infra/cloud.yml` prepara SQS/DLQ cifradas, política que exige TLS, Lambda con respuesta por mensaje fallido, DynamoDB con índice por cita, cifrado, recuperación a un punto en el tiempo y protección contra eliminación. La tabla se retiene al eliminar o reemplazar el stack. Los permisos de Lambda se limitan a su cola, tabla y grupo de logs; el perfil de nodos permite enviar a SQS, consultar DynamoDB y usar Systems Manager. La función tiene nombre derivado de `ProjectName` para poder delimitar los logs sin dependencia circular.

`infra/compute.yml` prepara dos EC2 Amazon Linux 2023 x86_64 en subredes existentes, rol/perfil del stack anterior, IMDSv2 obligatorio y hop limit 2 para los contenedores. Configura disco gp3 cifrado de 20 GB, CPU T3 Standard y conservación del disco al terminar la instancia. Instala Docker/Python/OpenSSL, pero no inicia Swarm ni imprime tokens en user-data.

El security group sólo permite SSH desde una IPv4 /32 autorizada y tráfico Swarm entre sus propios miembros: 2377/TCP, 7946/TCP+UDP, 4789/UDP y ESP (protocolo 50). No abre las APIs 8080/8081 a Internet. Se usan IPs públicas para salida/SSH, por lo que las subredes elegidas deben tener rutas adecuadas. EC2, EBS, IPv4 pública, DynamoDB/PITR, SQS, Lambda y logs pueden generar costes; no se ha creado ninguno.

La configuración de PostgreSQL ya está comprobada localmente. La integración cloud usa el mismo esquema, más el publicador SQS y el repositorio DynamoDB reales. No se envía email/SMS: Lambda registra el evento. Las credenciales se obtienen del perfil EC2, no de claves incluidas en imágenes.

## Secuencia posterior a autorización

Estos comandos son un procedimiento preparado; **no se han ejecutado contra AWS**. Antes de utilizarlos hay que aprobar gasto, cuenta/región y publicación de imágenes, y completar los parámetros reales. El archivo `infra/parameters.compute.example.json` contiene marcadores y una IP reservada de ejemplo, no valores desplegables.

1. Preparar VPC, subredes, key pair, IPv4 /32 administrativa y límite/presupuesto de gasto. Confirmar rutas de salida a AWS, paquetes y registro de imágenes. Elegir `ProjectName` único por ambiente.
2. Usar una identidad autorizada y credenciales temporales para validar/desplegar el stack core; obtener su output `InstanceProfile`. Validar/desplegar compute con los parámetros completados. Conservar y revisar el change set antes de ejecutarlo.
3. Esperar finalización de `cloud-init` en ambos EC2. Verificar las claves SSH de los hosts por un canal confiable, conservar `known_hosts` y copiar `scripts/bootstrap-swarm.sh`.
4. En el manager, ejecutar `bash bootstrap-swarm.sh manager IP_PRIVADA_MANAGER`. El script rechaza un clúster ajeno ya activo y conserva su secreto `barberia-eft-db-password`.
5. Obtener el token worker del manager por SSH, enviarlo por stdin a `bash bootstrap-swarm.sh worker IP_PRIVADA_MANAGER` en el worker y descartarlo de la variable local. No grabar el token ni guardarlo en Git. El script no imprime el token.
6. Configurar OIDC/rol de despliegue, environment `production`, variables y secretos descritos abajo. Publicar imágenes inmutables por SHA sólo después de autorización.
7. Ejecutar el workflow manual con `deploy_cloud=true` o desplegar el stack con `scripts/deploy.sh`. Este exige manager y al menos un worker Ready/Active, valida Compose y espera convergencia.
8. Ejecutar `scripts/smoke.py` desde manager: cita → outbox → SQS → Lambda → DynamoDB → consulta y lectura. Confirmar reintentos, mensajes inválidos/DLQ, persistencia y logs reales antes de dar por acreditado AWS.

Ejemplo de preparación de change sets, tras completar parámetros y contar con autorización:

```bash
aws cloudformation validate-template --template-body file://infra/cloud.yml
aws cloudformation validate-template --template-body file://infra/compute.yml
aws cloudformation deploy --stack-name barberia-eft --template-file infra/cloud.yml \
  --capabilities CAPABILITY_IAM --no-execute-changeset
aws cloudformation deploy --stack-name barberia-eft-compute --template-file infra/compute.yml \
  --parameter-overrides VpcId=VALOR ManagerSubnetId=VALOR WorkerSubnetId=VALOR \
  AdminCidr=IP/32 KeyName=VALOR InstanceProfileName=OUTPUT_CORE --no-execute-changeset
```

El stack compute necesita el perfil ya creado por core. Preparar sus cambios después de ejecutar core y disponer de ese output. No se puede inferir ni inventar una cuenta, VPC o presupuesto.

## GitHub Actions e IAM

`infra/github-oidc-trust.example.json` muestra una confianza restringida a audiencia `sts.amazonaws.com` y `repo:vsaezm/barberia:environment:production`. Sustituir la cuenta ficticia y confirmar el repositorio real. Es sólo la política de confianza: un administrador debe autorizar los permisos de despliegue/CloudFormation/IAM para los stacks concretos, con los límites de la cuenta. No se adjunta una política AdministratorAccess como atajo.

Variables: `AWS_REGION`, `SWARM_HOST` (IP/host manager), `SWARM_USER=ec2-user` para estas AMI, y `GHCR_USER` si se usan imágenes privadas. Secretos: `AWS_DEPLOY_ROLE_ARN`, `SWARM_SSH_KEY`, `SWARM_KNOWN_HOSTS` y, si corresponde, `GHCR_READ_TOKEN`. Nunca incluir los valores en Git. El workflow sólo publica/despliega con activación manual en main. El build añade cfn-lint offline y comprobación Bash.

El runner debe alcanzar SSH desde la IP /32 autorizada: usar un runner con salida fija o un mecanismo de conectividad aprobado. El runner público estándar tiene IP variable y no queda habilitado por esta plantilla. Cambiar `SWARM_USER` de guías antiguas de Ubuntu a `ec2-user` al usar `compute.yml`.

## Límites y decisiones pendientes

- PostgreSQL tiene un volumen local en manager: no hay failover de base de datos ni quorum de managers redundante.
- Ambos microservicios sobre EC2 comparten el rol del nodo; Swarm no aporta roles IAM por tarea. Usar sólo nodos dedicados a la demo; para aislamiento fuerte por servicio hace falta otra estrategia de identidad.
- Se retienen discos y tabla al retirar recursos; esa protección evita borrados accidentales, pero los recursos retenidos pueden seguir cobrando. Cualquier eliminación requiere respaldo y aprobación.
- cfn-lint verifica estructura y especificaciones, no permisos efectivos, cuotas, rutas de red, disponibilidad de AMI o ejecución de user-data. Falta validación AWS real.
- Bloqueo para avanzar a cloud: autorización de gasto/publicación y datos de cuenta, región, VPC/subredes, key pair, /32 administrativa, presupuesto y rol/OIDC autorizado.

Referencias técnicas consultadas: [Docker-in-Docker oficial](https://github.com/docker-library/docs/blob/master/docker/README.md), [metadatos EC2/IMDS](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-IMDS-new-instances.html), [CloudFormation QueuePolicy](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-sqs-queuepolicy.html).
