# Runner local de evaluación (Windows).
# Detiene el servidor :8508 (por el lock de DuckDB), corre las suites + gate,
# y reinicia el servidor. El gate devuelve el código de salida del pipeline.
#
# Uso:
#   powershell -ExecutionPolicy Bypass -File scripts/run_evaluacion.ps1

$ErrorActionPreference = "Stop"
$env:CAVA_TEST_MODE = "false"
$env:PYTHONIOENCODING = "utf-8"

$raiz = Split-Path -Parent $PSScriptRoot
Set-Location $raiz

# 1. Detener Streamlit (libera data/cava.duckdb)
$conn = Get-NetTCPConnection -LocalPort 8508 -State Listen -ErrorAction SilentlyContinue
if ($conn) {
    $conn | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }
    Start-Sleep -Seconds 3
}

$gate = 0
try {
    Write-Host "== pytest =="
    python -m pytest tests/ -q
    if ($LASTEXITCODE -ne 0) { $gate = 1 }

    Write-Host "== Golden Dataset =="
    python scripts/evaluar_golden.py --salida docs/golden_resultados.json

    Write-Host "== Juez LLM =="
    python scripts/juez_llm.py --resultados docs/golden_resultados.json --salida docs/juez_resultados.json

    Write-Host "== Caos y degradacion =="
    python scripts/chaos_resilience.py --salida docs/chaos_resultados.json

    Write-Host "== Adversarial =="
    python scripts/adversarial_injection.py --salida docs/adversarial_resultados.json

    Write-Host "== Gate =="
    python scripts/ci_gate.py
    if ($LASTEXITCODE -ne 0) { $gate = 1 }
}
finally {
    # 2. Reiniciar Streamlit
    Start-Process python -ArgumentList "-m","streamlit","run","streamlit_app/app.py",
        "--server.port","8508","--server.headless","true" -WindowStyle Hidden
    Start-Sleep -Seconds 20
}

exit $gate
