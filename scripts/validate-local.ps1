param(
    [string]$JdkPath = 'C:\Users\vicen\.jdks\temurin-21.0.12',
    [string]$Python = '',
    [int]$Port = 18080
)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root
if (-not (Test-Path "$JdkPath\bin\java.exe")) { throw "JDK inexistente: $JdkPath" }
$env:JAVA_HOME = $JdkPath
$env:PATH = "$JdkPath\bin;$env:PATH"
if (-not $Python) {
    if (Test-Path '.tools/python/python.exe') { $Python = Join-Path $root '.tools/python/python.exe' }
    else { $Python = (Get-Command python -ErrorAction Stop).Source }
}
New-Item -ItemType Directory -Force evidence | Out-Null
# Windows PowerShell 5 convierte stderr nativo en ErrorRecord incluso para warnings.
$ErrorActionPreference = 'Continue'
& .\mvnw.cmd -B clean verify *> evidence/build-api.log
if ($LASTEXITCODE -ne 0) { throw 'Falló Maven API: evidence/build-api.log' }
& .\mvnw.cmd -B -f notificaciones/pom.xml clean verify *> evidence/build-notificaciones.log
if ($LASTEXITCODE -ne 0) { throw 'Falló Maven notificaciones: evidence/build-notificaciones.log' }
& $Python scripts/test_lambda.py *> evidence/lambda-tests.log
if ($LASTEXITCODE -ne 0) { throw 'Fallaron pruebas Lambda' }
& $Python scripts/test_persistence.py "$JdkPath\bin\java.exe" ($Port + 2) *> evidence/persistence.log
if ($LASTEXITCODE -ne 0) { throw 'Falló persistencia tras reinicio' }
$ErrorActionPreference = 'Stop'
$server = Start-Process "$JdkPath\bin\java.exe" -ArgumentList '-jar','target/api_barberia-0.0.1-SNAPSHOT.jar',"--server.port=$Port",'--server.address=127.0.0.1' -WindowStyle Hidden -PassThru -RedirectStandardOutput evidence/api.log -RedirectStandardError evidence/api-error.log
try {
    $ready = $false
    for ($attempt = 0; $attempt -lt 90; $attempt++) {
        if ($server.HasExited) { throw 'El servidor terminó antes de arrancar' }
        try {
            $health = Invoke-RestMethod "http://127.0.0.1:$Port/actuator/health" -TimeoutSec 2
            if ($health.status -eq 'UP') { $ready = $true; break }
        } catch { }
        Start-Sleep -Seconds 1
    }
    if (-not $ready) { throw 'Timeout esperando la API' }
    $ErrorActionPreference = 'Continue'
    if (Test-Path '.tools/node_modules/.bin/newman.cmd') {
        & .\.tools\node_modules\.bin\newman.cmd run postman/API_Barberia.postman_collection.json --env-var "baseUrl=http://127.0.0.1:$Port" --reporters cli,junit --reporter-junit-export evidence/postman.xml *> evidence/postman.log
    } else {
        & npx.cmd --yes newman@6 run postman/API_Barberia.postman_collection.json --env-var "baseUrl=http://127.0.0.1:$Port" --reporters cli,junit --reporter-junit-export evidence/postman.xml *> evidence/postman.log
    }
    if ($LASTEXITCODE -ne 0) { throw 'Falló Postman/Newman' }
    & $Python scripts/load.py "http://127.0.0.1:$Port/api/barberos" 5 100 *> evidence/load-5.log
    if ($LASTEXITCODE -ne 0) { throw 'Falló carga de 5 clientes' }
    & $Python scripts/load.py "http://127.0.0.1:$Port/api/barberos" 50 1000 *> evidence/load-50.log
    if ($LASTEXITCODE -ne 0) { throw 'Falló carga de 50 clientes' }
} finally {
    if (-not $server.HasExited) { Stop-Process -Id $server.Id }
}
Write-Output 'VALIDACION LOCAL OK. Evidencias en evidence/. AWS y Docker no fueron ejecutados.'
