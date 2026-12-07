# Barbería EFT — Guía de ejecución y evidencias

Actualización: [Fase 08](FASE-08.md) documenta Docker/PostgreSQL aprobados y [Fase 09](FASE-09.md) el Swarm local validado y AWS preparado. Los apartados 2–5 conservan la configuración histórica con Ubuntu, SSH, GHCR y OIDC. El despliegue final en Academy usó Amazon Linux 2023, LabRole y LabInstanceProfile, S3 privado y administración por SSM. GitHub Actions ejecutó el CD desde main en el entorno academy con un runner Windows efímero. [Configuración y ejecución validadas](CI-CD-ENTREGA.md).

Base auditada: vsaezm/barberia, main, commit 9a6f6a175015574ab365a15bd112a7082938884c.
La extensión se publicó en la rama main de GitHub conservando el historial original. Consultar INFORME-EFT.md para resultados reales. Antes de entregar, revisar y validar en equipo. La pauta exige justificaciones y reflexiones personales propias, y declaración de IA.

## 1. Preparación local (Windows PowerShell)
Usar JDK 17 o 21, con objetivo Java 17; Git, Docker Desktop, Node.js para Newman y AWS CLI v2 sólo para tareas cloud autorizadas. En este equipo el JDK está en `C:\Users\vicen\.jdks\temurin-21.0.12`. Desde raíz:

```powershell
java -version
.\scripts\validate-local.ps1
.\mvnw.cmd clean compile
.\mvnw.cmd test
.\mvnw.cmd clean package
.\mvnw.cmd -f notificaciones/pom.xml clean verify
java -jar target/api_barberia-0.0.1-SNAPSHOT.jar
```

En otra terminal:
```powershell
npx --yes newman@6 run postman/API_Barberia.postman_collection.json
docker build -t barberia-api:local .
docker build -f notificaciones/Dockerfile -t barberia-notificaciones:local .
docker run --rm -p 8080:8080 barberia-api:local
```
El último comando necesita detener antes el JAR local. Perfil por defecto H2. El perfil cloud exige PostgreSQL, una cola AWS y secretos. Las pruebas de notificaciones usan mocks y no requieren credenciales; el servicio de consulta real sí.

## 2. AWS inicial (una vez; no ejecutar sin autorización de cobros)
En la cuenta de AWS, verificar créditos y presupuesto, región us-east-1 y disponibilidad de servicios. Crear alerta AWS Budgets (no detiene recursos por sí sola). Usar credenciales temporales CLI de una identidad autorizada, nunca guardarlas en Git.
```bash
aws configure sso
aws sts get-caller-identity
export AWS_REGION=us-east-1
aws cloudformation deploy --region "$AWS_REGION" --stack-name barberia-eft --template-file infra/cloud.yml --capabilities CAPABILITY_IAM --no-fail-on-empty-changeset
aws cloudformation describe-stacks --stack-name barberia-eft --query 'Stacks[0].Outputs' --output table
```
Crear dos EC2 Linux amd64, Ubuntu 24.04 LTS, en la misma VPC y subredes con conectividad privada. Para demo recomendamos t3.medium por nodo, 15–20 GB gp3. Usar el InstanceProfile de la salida CloudFormation para ambos (consola EC2 > IAM role). Configurar IMDSv2 requerido, hop limit 2. Utilizar sólo instancias dedicadas a la demo: ambos contenedores tienen acceso al perfil de la instancia. Usar security group con 2377/TCP hacia manager, 7946 TCP/UDP y 4789 UDP entre nodos, protocolo IP ESP 50 entre nodos por overlay cifrada (reglas self-reference), nunca abrir puertos Swarm a Internet. Permitir SSH con clave sólo desde direcciones autorizadas. API 8080/8081 no se exponen a Internet: usar túnel SSH; para publicación real implementar HTTPS, autenticación y autorización.
Configurar salida HTTPS hacia AWS y GHCR. En modo T3 Standard evitar costes por créditos extra de CPU; medir rendimiento. Docker group equivale a privilegios root.

## 3. Docker Engine en ambos nodos
Instalar desde repositorio oficial con la guía https://docs.docker.com/engine/install/ubuntu/ (no Docker Desktop en VPS). Ejemplo Ubuntu:
```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
. /etc/os-release
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $VERSION_CODENAME stable" | sudo tee /etc/apt/sources.list.d/docker.list
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin python3 openssl
sudo usermod -aG docker "$USER"
```
Cerrar sesión y reconectar. En el manager (sustituir dirección privada real):
```bash
docker swarm init --advertise-addr IP_PRIVADA_MANAGER
docker swarm join-token worker
```
Copiar el comando devuelto y ejecutarlo en el worker. No publicar el token ni grabarlo.
En el manager:
```bash
docker node ls
docker node update --label-add barberia-db=true "$(docker node ls --filter role=manager -q)"
openssl rand -hex 32 | docker secret create barberia-eft-db-password -
```
El secreto se crea una sola vez. El volumen PostgreSQL es local al manager etiquetado: no constituye HA de base de datos; realizar backup antes de retirar nodos.

## 4. GitHub Actions (configuración histórica con OIDC y GHCR)
Crear Environment production en Settings > Environments, limitar a main y habilitar aprobación si corresponde. Crear variables AWS_REGION (us-east-1), SWARM_HOST (hostname/IP del manager), SWARM_USER (ubuntu) y GHCR_USER (usuario con lectura de paquetes privados, sólo si corresponde).
Secrets:
- AWS_DEPLOY_ROLE_ARN: rol de despliegue AWS que confía por OIDC en GitHub Actions; configurar proveedor token.actions.githubusercontent.com, audiencia sts.amazonaws.com, sujeto repo:vsaezm/barberia:environment:production (ajustar si fork). Rol con permisos estrictamente limitados para CloudFormation del stack y los recursos IAM/SQS/Lambda/DynamoDB/Logs del template y las consultas de verificación. Puede utilizar rol de servicio de CloudFormation restringido, adaptando --role-arn y permisos iam:PassRole; requiere administrador para preparación inicial. No usar llaves AWS permanentes en Actions. Guía: https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws
- SWARM_SSH_KEY: privada Ed25519 exclusiva para despliegue, pública en authorized_keys del usuario.
- SWARM_KNOWN_HOSTS: línea known_hosts del manager verificada contra su clave de host por canal confiable. No usar StrictHostKeyChecking=no.
- GHCR_READ_TOKEN: PAT clásico read:packages si las imágenes son privadas, y GHCR_USER del titular. Para una demo de código público, hacer públicos los paquetes GHCR una vez publicados y omitir PAT. No publicar imágenes con secretos.
El runner alojado por GitHub debe poder alcanzar SSH 22; usar acceso restringido temporal, túnel privado o runner con IP fija. No abrir Swarm hacia Internet. Si se opta por runner propio, cambiar runs-on en el job deploy y aplicar control de acceso/aislamiento. Recomendación: SSH key-only, root login deshabilitado, y revocar acceso temporal después de la prueba.

El diseño histórico de este apartado compila ambos Maven, ejecuta JUnit, Newman, pruebas de Lambda y persistencia tras reinicio, y archiva JAR y resultados. La publicación de imágenes y el despliegue sólo se habilitan mediante workflow_dispatch en main con deploy_cloud=true. Esa ejecución publica ambas imágenes por SHA, despliega CloudFormation, valida cola/tabla/Lambda, actualiza Swarm y ejecuta smoke end-to-end desde manager.
Sólo con autorización de publicación y gasto, ejecutar Actions > Build, test and cloud deploy > Run workflow > main y habilitar deploy_cloud. No anunciar éxito hasta ver todos los jobs verdes.

## 5. Despliegue manual opcional (manager)
En GitHub Actions copiar la referencia de imágenes publicada; obtener outputs de AWS desde entono autorizado. En manager guardar docker-compose.yml y scripts.
```bash
export API_IMAGE=ghcr.io/vsaezm/barberia-api:SHA_REAL
export NOTIFICATION_IMAGE=ghcr.io/vsaezm/barberia-notificaciones:SHA_REAL
export AWS_REGION=us-east-1
export QUEUE_URL=URL_REAL_DE_CLOUDFORMATION
export TABLE_NAME=NOMBRE_REAL_DE_CLOUDFORMATION
bash scripts/deploy.sh
python3 scripts/smoke.py
docker stack services barberia
docker stack ps barberia
docker service logs --tail 50 barberia_api
```
En PC:
```powershell
ssh -L 8080:localhost:8080 -L 8081:localhost:8081 ubuntu@IP_PUBLICA_MANAGER
```
Mantener sesión abierta, abrir Postman local, correr colección con baseUrl http://localhost:8080. Para FaaS usar la salida de un POST de una cita (id dinámico) y GET http://localhost:8081/api/notificaciones/ID. PUT/GET/DELETE http://localhost:8081/api/notificaciones/ID/lectura. La función guarda confirmación interna, no envía email ni SMS. El outbox evita que la API pierda el evento si SQS está caído; la entrega es al menos una vez. Lambda deduplica eventId con escritura condicional. Eliminar cita no elimina el historial de notificación; es un registro de evento, no estado actual de la cita.

## 6. Escalado y evidencia
En manager y otro terminal con túnel activo:
```bash
docker service scale barberia_api=1
docker service ps barberia_api
python3 scripts/load.py http://localhost:8080/api/barberos 5 100
python3 scripts/load.py http://localhost:8080/api/barberos 50 1000
docker service scale barberia_api=2
docker service ps barberia_api
python3 scripts/load.py http://localhost:8080/api/barberos 50 1000
docker service scale barberia_api=3
docker service ps barberia_api
python3 scripts/load.py http://localhost:8080/api/barberos 50 1000
docker service scale barberia_api=2
```
Esperar convergencia entre cambios, repetir cada carga 3 veces, registrar p50/p95, RPS, errores, CPU/memoria (docker stats ejecutado en cada nodo). No inventar resultados ni prometer mejor rendimiento: la latencia incluye red y PostgreSQL puede limitar. El escalado manual satisface el enunciado de IE17 si se demuestra; no es autoescalado. Lambda se escala según eventos con límite configurado 2.

## 7. Evidencia y seguridad
Abrir docs/arquitectura.drawio en diagrams.net, revisar y exportar PNG. Revisar la pauta y grabar con voz propia. No grabar contraseñas, claves, token join, secret values, información real de clientes. La demo usa datos ficticios. Guardar reportes Action, cluster, logs Lambda/CloudWatch, métricas SQS y resultados de carga. El pipeline ya está aprobado. Los indicadores de presentación requieren el video individual y la revisión de su audio.
Antes de la entrega probar persistencia tras reiniciar una réplica, creación/actualización/eliminación, relación y validaciones; probar un mensaje inválido en ambiente de demo y verificar DLQ sin afectar producción.

## 8. Apagado y gastos
No ejecutar eliminación antes de respaldar y contar con autorización. Detener EC2 cuando no se utilice; los discos y algunas IPs pueden seguir cobrando. Después de evaluación y si no se necesitan recursos: terminar instancias, eliminar volúmenes no usados y liberar IPs; borrar stack CloudFormation barberia-eft sólo si se acepta eliminar cola/tabla/función/historial. Revisar factura y recursos de todas las regiones. No garantía de gratuidad.

## Límites de validación
Las compilaciones, imágenes Docker, PostgreSQL real y Swarm local manager/worker ya se validaron; ver INFORME-EFT.md y las evidencias de Fases 08/09. El proyecto se publicó en GitHub y el pipeline final validó el flujo completo en dos EC2 de AWS Academy. La retención de DynamoDB y discos descrita para las plantillas generales corresponde a la configuración histórica. En Academy se confirmó la eliminación de ambos stacks temporales y sus discos. Queda pendiente la grabación individual y la revisión del audio. [Evidencia de retirada](evidencias/cicd/final-cleanup.json).
