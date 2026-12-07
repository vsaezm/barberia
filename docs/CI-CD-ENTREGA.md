# Entrega técnica — 7 diciembre 2026

Repositorio: https://github.com/vsaezm/barberia. Se publicaron los commits locales mediante push normal; se conservó el historial original y no se utilizó force push.

## Ejecuciones reales

| Ejecución | Alcance | Resultado |
|---|---|---|
| [47831877126](https://github.com/vsaezm/barberia/actions/runs/47831877126) | CI del commit 79ab951 | Aprobado |
| [47832012765](https://github.com/vsaezm/barberia/actions/runs/47832012765) | CI/CD del commit 79ab951 | Aprobado tras reintentar sólo CD por fallo de conexión S3 |
| [47835824679](https://github.com/vsaezm/barberia/actions/runs/47835824679) | CI del commit 28bf7f3 | Aprobado |
| [47835983633](https://github.com/vsaezm/barberia/actions/runs/47835983633) | CI/CD del commit 28bf7f3, smoke con evento nuevo obligatorio | Consultar conclusión en evidencia JSON |

El análisis final detectó que recrear PostgreSQL reiniciaba IDs de citas mientras DynamoDB conservaba registros. El smoke anterior podía consultar una notificación histórica. Se corrigió para exigir `procesadoEn` posterior al inicio de la ejecución y se repite CD por esta regresión concreta. No se repiten las pruebas históricas de escalado 1/2/3: permanecen sus 180 peticiones sin errores y las 11 comprobaciones originales.

## Seguridad efectiva

- Perfil local exclusivo `barberia-academy`, región `us-east-1`, cuenta verificada `214325065388`.
- LabRole/LabInstanceProfile existentes; credenciales AWS resueltas localmente e IMDSv2 en EC2, sin claves AWS en secretos GitHub ni imágenes.
- Runner Windows oficial efímero de un solo job, etiqueta exclusiva del commit revisado y registro retirado al terminar.
- CD sólo por `workflow_dispatch`, actor `vsaezm`, repositorio esperado y rama main. Entorno `academy` limitado a main.
- Aprobación obligatoria para todos los colaboradores externos de forks; único colaborador con escritura: vsaezm. PR/CI usan runner hospedado sin perfil Academy.
- Sin ingreso público SSH, PostgreSQL, HTTP ni puertos internos Swarm. Administración SSM y grupo de seguridad propio con ingreso Swarm exclusivamente desde sí mismo.
- Escaneo del historial alcanzable y nuevas evidencias sin patrones de claves AWS, tokens GitHub, claves privadas o tokens de unión Swarm. No garantiza detectar cualquier secreto imaginable; también se revisaron las referencias a contraseñas y configuración.

## Presupuesto y conservación

Cost Explorer consultado devolvió 0 USD, sujeto a retraso y créditos del laboratorio; no se presenta como costo final facturado. La sesión original de EC2 fue de aproximadamente 31 minutos. Dos sesiones adicionales breves permitieron ejecutar CD y corregir la prueba de frescura. Una reserva conservadora acumulada de **3,90 USD** cubre tres ventanas máximas de tres horas (1,2928 USD cada una), sin suponer capa gratuita y dentro del máximo autorizado de **5 USD**. No se mantendrá almacenamiento cloud indefinidamente.

Los recursos temporales del proyecto se retiran después de la validación. El stack del laboratorio, VPC/subred, roles del laboratorio y recursos Docker de otros proyectos no se modifican. El respaldo PostgreSQL original permanece en `.local/academy/postgres-backup.dump`, con SHA-256 verificado; no contiene credenciales y queda fuera de Git.

Procedimientos de apagado y retirada: [FASES-09-11-ACADEMY.md](FASES-09-11-ACADEMY.md). Guion, comandos y correspondencia de indicadores para la grabación: [VIDEO-EFT.md](VIDEO-EFT.md). Matriz completa de los 20 indicadores: [INFORME-EFT.md](INFORME-EFT.md).

IE19 e IE20 requieren video y revisión real de audio. Los demás indicadores tienen evidencia técnica y requieren su explicación individual según la pauta; no se atribuye una calificación académica automática.

Cierre reforzado: [run 47835983633](https://github.com/vsaezm/barberia/actions/runs/47835983633) **success**, commit `28bf7f3`. Evento nuevo `61c5197f-c4a0-424b-8a6a-317121b56484`, procesado a las **14:02:24 UTC / 11:02:24 Santiago del 7 diciembre 2026**. Evidencia SSM `ssm-b774bec2-8068-4da3-a749-98cf22704a1c.json` y logs Lambda guardados en `docs/evidencias/cicd/`. Esta ejecución sustituye al smoke anterior para acreditar la integración de un evento fresco.

Retirada final confirmada el 7 diciembre 2026 a las 14:07:38 UTC / 11:07:38 Santiago: ambos stacks propios `DELETE_COMPLETE`, instancias terminadas sin discos adjuntos, cero runners registrados. Se conserva solamente el stack del laboratorio. Evidencia: `docs/evidencias/cicd/final-cleanup.json`.
