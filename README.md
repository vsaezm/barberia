# api_barberia

API REST para una barbería, hecha en Java 17 con Spring Boot 3. Se compila localmente con JDK 21 y objetivo `--release 17`; los contenedores ejecutan Java 17. Guarda barberos y sus citas, y permite crearlos, modificarlos, buscarlos y borrarlos.

La extensión EFT agrega un servicio de notificaciones, outbox transaccional, infraestructura AWS y despliegue Docker Swarm. Resultados reales y revisión de los 20 indicadores: [informe EFT](docs/INFORME-EFT.md). Instrucciones cloud: [guía](docs/GUIA-EJECUCION.md).

Validación Docker/PostgreSQL: [Fase 08](docs/FASE-08.md). Swarm local manager/worker y preparación AWS: [Fase 09](docs/FASE-09.md). El proyecto se publicó en GitHub y ambos microservicios se desplegaron en AWS Academy. Los recursos temporales se retiraron tras la [validación final de CI/CD](docs/CI-CD-ENTREGA.md).

La base de datos es H2 en memoria, así que no hay que instalar nada: los datos viven mientras la API está encendida y se borran al apagarla.

## Cómo levantarla

Puedes compilar con JDK 17 o 21. Maven viene incluido en el proyecto. En este equipo usamos JDK 21:

```powershell
$env:JAVA_HOME='C:\Users\vicen\.jdks\temurin-21.0.12'
$env:PATH="$env:JAVA_HOME\bin;$env:PATH"
.\scripts\validate-local.ps1
```

La validación requiere Node.js/Newman y Python 3; admite Python portable en `.tools/python/` o `-Python RUTA`. Guarda resultados en `evidence/` y detiene sus procesos al terminar. No despliega cloud. Para compilar y arrancar manualmente:

```
mvnw clean package
java -jar target/api_barberia-0.0.1-SNAPSHOT.jar
```

En Mac o Linux es `./mvnw`, y en PowerShell `.\mvnw`. Cuando aparezca `Started ApiBarberiaApplication`, la API está corriendo en http://localhost:8080.

## Rutas

| Método | Ruta |
|---|---|
| GET, POST | `/api/barberos` |
| GET, PUT, DELETE | `/api/barberos/{id}` |
| GET, POST | `/api/citas` |
| GET, PUT, DELETE | `/api/citas/{id}` |

Al abrir http://localhost:8080 aparece la lista completa de rutas.

Para crear una cita, el barbero se manda solo con su id:

```json
{
  "nombreCliente": "Juan Pérez",
  "servicio": "Corte fade",
  "fechaHora": "2026-12-20T15:30:00",
  "precio": 12000,
  "barbero": { "id": 1 }
}
```

Al borrar un barbero se borran sus citas también. Hay 22 pruebas en la colección `postman/` que se pueden importar directo a Postman.

## Base de datos

La consola de H2 está en http://localhost:8080/h2-console. El JDBC URL es `jdbc:h2:mem:barberia_db`, el usuario `sa` y la contraseña queda vacía. Los datos de ejemplo los carga `data.sql` al arrancar.

Para conservar datos entre reinicios en una demo local, ejecutar `java -jar target/api_barberia-0.0.1-SNAPSHOT.jar --spring.profiles.active=persistent`. Este perfil usa `data/barberia`, escritura síncrona y comienza sin datos de ejemplo. PostgreSQL y Flyway ya se validaron en Docker/Swarm local; el perfil cloud también se validó en AWS Academy con PostgreSQL, SQS, Lambda y DynamoDB.

## Notificaciones y despliegue

Compilar con `.\mvnw.cmd -B -f notificaciones/pom.xml clean verify`. El JAR está en `notificaciones/target/`; escucha en 8081. La consulta `/api/notificaciones/{citaId}` requiere DynamoDB y credenciales AWS; sus pruebas locales sustituyen ese acceso por un mock. Las lecturas usan JPA y se prueban contra H2 real.

El pipeline ejecuta pruebas con push/PR. El despliegue validado en Academy se inició manualmente desde `main` con `deploy_cloud=true` en el entorno `academy`. Un runner efímero transfirió las imágenes mediante S3 privado y desplegó el stack por SSM. [Ejecución aprobada](https://github.com/vsaezm/barberia/actions/runs/47835983633).

## Estructura

El código está en `src/main/java/com/example/api_barberia/` y sigue 4 capas:

- `controller` — recibe la petición HTTP y responde con el código que corresponda.
- `service` — valida los datos y tiene la lógica.
- `repository` — habla con la base de datos.
- `model` — las entidades (barbero y cita, relación 1 a N).
