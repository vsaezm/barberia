# Fase 08: Docker Desktop y PostgreSQL

## Ejecución reproducible

La definición `compose.phase08.yml` es independiente del stack Swarm. Usa el proyecto `barberia-eft-phase08`, dos imágenes propias, una red y un volumen identificados con el workspace. PostgreSQL no publica un puerto al host. Las APIs sólo se publican en `127.0.0.1:18080` y `127.0.0.1:18081`.

```powershell
.\.tools\python\python.exe scripts/phase08.py --docker "$env:LOCALAPPDATA\Programs\DockerDesktop\resources\bin\docker.exe"
```

También se puede usar `python scripts/phase08.py` con Python y Docker en PATH. El contexto por defecto es `desktop-linux`; se puede indicar `--context`. Después de una construcción correcta, `--skip-build` permite repetir sólo la integración. No ejecutarlo contra recursos de producción.

El script valida la propiedad de contenedores, red y volumen antes de reutilizarlos; si detecta una colisión, se detiene. No contiene `prune`, `down -v`, limpieza global ni publicación. Conserva el volumen y deja los tres servicios iniciados para inspección. La contraseña local se genera en `.local/phase08/db_password`, excluida de Git y del contexto de construcción; no debe borrarse mientras se conserve el volumen.

Para consultar el entorno, en PowerShell:

```powershell
$docker = "$env:LOCALAPPDATA\Programs\DockerDesktop\resources\bin\docker.exe"
$env:BARBERIA_EFT_WORKSPACE = (Get-Location).Path
& $docker --context desktop-linux compose -p barberia-eft-phase08 -f compose.phase08.yml ps
& $docker --context desktop-linux compose -p barberia-eft-phase08 -f compose.phase08.yml logs --tail 50
```

## Alcance técnico

- Compilación: Temurin JDK 21; ambos POM declaran `java.version=17`. Runtime Docker: Temurin JRE 17.
- PostgreSQL 16 real, volumen persistente, Flyway y Hibernate `validate`.
- Configuración PostgreSQL compartida entre `cloud` y `docker-local`. Migraciones originales sin modificaciones: API en `public` (V1/V2), lecturas en `notificaciones` (V1).
- El perfil `docker-local` no crea clientes AWS. La API guarda eventos en el outbox dentro de la transacción de creación de citas; no los envía a SQS.
- La consulta de notificaciones usa exclusivamente una fixture para cita 1, marcada `FIXTURE_LOCAL`. No simula ni acredita procesamiento Lambda. El CRUD de lecturas sí utiliza PostgreSQL/JPA reales.
- La precisión temporal de las lecturas se normaliza a microsegundos para que la respuesta del primer PUT coincida con las consultas posteriores a una columna SQL de precisión 6.

## Verificaciones automatizadas

El script construye ambas imágenes, levanta los tres servicios, comprueba healthchecks Docker/HTTP y Java 17, consulta los historiales Flyway, prueba CRUD/errores/relaciones/outbox y lecturas. Luego reinicia PostgreSQL y **recrea** los contenedores de ambos microservicios, comprueba la persistencia y que Flyway no repita migraciones. Finalmente prueba eliminación y cascada.

Las pruebas dejan los eventos outbox como historial, igual que el comportamiento de la aplicación. No se purgan los datos globales del volumen. Los datos CRUD creados por la prueba se eliminan mediante sus propias rutas HTTP al finalizar correctamente.

Las evidencias se guardan en `evidence/phase08/`: `result.json`, logs de build, estados de contenedores e imágenes, historiales Flyway antes/después y versiones Java. Un resultado sólo acredita éxito si `result.json` indica `PASS`; la mera presencia de un archivo de configuración no demuestra ejecución.
