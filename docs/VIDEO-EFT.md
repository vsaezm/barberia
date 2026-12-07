# Guion de demostración EFT JVY0101

Entrega: 7 diciembre 2026, 19:00 America/Santiago. Duración individual: 5–15 minutos. Explicar con voz propia; no mostrar perfiles de credenciales, tokens, archivos `.credentials`, contraseñas ni comandos de unión Swarm.

| Minutos | Mostrar y explicar | Indicadores |
|---|---|---|
| 0–2 | `docs/arquitectura-academy.png`: dos EC2, Swarm, PostgreSQL, outbox, SQS, Lambda y DynamoDB. Distinguir persistencia de alta disponibilidad. | 1–3, 16, 18 |
| 2–5 | Controladores, servicios, repositorios JPA, relación barbero/cita, validaciones, migraciones y configuración por perfiles. | 4–8 |
| 5–7 | POM con release 17, Dockerfiles multietapa, Java real y healthchecks de las evidencias. | 9, 11–12 |
| 7–10 | Git y ejecución GitHub Actions: jobs, pasos, artefactos, autenticación Academy y restricciones del runner efímero. | 10, 13–15 |
| 10–12 | Resultado cloud, mensaje procesado y DLQ, carga 1/2/3 y límites de las mediciones. | 5, 7, 17–18 |
| 12–14 | Correcciones encontradas, presupuesto, respaldo, apagado y conclusiones propias. | 19–20 |

Comandos locales seguros para la grabación:

```powershell
git log --oneline -15
git status --short
git remote -v
Get-Content docs/evidencias/academy/integration-result.json
Get-Content docs/evidencias/academy/flyway.txt
Get-Content docs/evidencias/academy/java-runtime.txt
Get-Content docs/evidencias/academy/swarm-nodes.txt
Get-Content docs/evidencias/academy/swarm-services.txt
Get-Content docs/evidencias/academy/prepublication-secret-scan.json
```

En GitHub abrir `https://github.com/vsaezm/barberia/actions`, seleccionar la ejecución fechada de CI/CD y mostrar su commit y conclusión. No presentar una corrida fallida o pendiente como aprobada.

Si los recursos siguen activos y existe una ventana de presupuesto aprobada:

```powershell
.tools/python/python.exe scripts/academy.py status
# SSM permite ejecutar únicamente una comprobación explícita preparada y revisada:
.tools/python/python.exe scripts/academy.py remote manager .local/academy/inspect.sh
```

No recrear infraestructura sólo para grabar: se pueden mostrar las evidencias fechadas y explicar que el entorno temporal fue retirado para conservar crédito. Para una demostración adicional en vivo, comprobar antes presupuesto acumulado y sesión Academy.

Apagado y retirada de los stacks propios, después del respaldo:

```powershell
.tools/python/python.exe scripts/academy.py stop
.tools/python/python.exe scripts/academy.py delete compute
# Confirmar la eliminación de compute antes de retirar serverless.
.tools/python/python.exe scripts/academy.py delete cloud
```

Detener EC2 conserva discos y su costo; eliminar compute destruye sus discos. El respaldo local está en `.local/academy/postgres-backup.dump`, fuera de Git, con hash en las evidencias. No ejecutar comandos de limpieza global Docker/AWS.

Revisar antes de entregar: duración, explicación individual, legibilidad de pantalla, voz audible, ruido bajo y ausencia de secretos en el video. Los IE19 y IE20 sólo quedan acreditados después de grabar y revisar el archivo real.
