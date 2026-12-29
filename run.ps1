<#
.SYNOPSIS
    One-command launcher for TradeDesk LC.
    Starts the local server, runs the zero-hardcoding check, executes all Selenium tests,
    verifies SQLite immutable audit triggers, opens the web app + HTML report, and
    stops the server cleanly when you press Enter.

.EXAMPLE
    .\run.ps1
    .\run.ps1 -SeedBugs
    .\run.ps1 -NoOpen -CloseServer
#>
param(
    [switch]$SeedBugs,
    [switch]$Headless,
    [switch]$NoOpen,
    [switch]$CloseServer,
    [string]$Filter = ""
)

$ErrorActionPreference = "Stop"
$Root = $PSScriptRoot
$Python = Join-Path $Root ".venv\Scripts\python.exe"
$ConfigPath = Join-Path $Root "data\config.json"

if (-not (Test-Path $Python)) {
    Write-Host "[ERROR] Virtual environment not found at $Python" -ForegroundColor Red
    Write-Host "Run: python -m venv .venv; .\.venv\Scripts\pip.exe install -r requirements.txt"
    exit 1
}

$Cfg = Get-Content $ConfigPath -Raw | ConvertFrom-Json
$BaseUrl = [string]$Cfg.base_url
$HealthUrl = "$BaseUrl$($Cfg.health_path)"
$ReportRel = if ($SeedBugs) { "automation\reports\seed_bugs_report.html" } else { "automation\reports\tradedesk_lc_report.html" }
$ReportPath = Join-Path $Root $ReportRel
$ReportDir = Split-Path $ReportPath -Parent
New-Item -ItemType Directory -Force -Path $ReportDir | Out-Null

$Uri = [Uri]$BaseUrl
$Existing = Get-NetTCPConnection -LocalPort $Uri.Port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if ($Existing) {
    Write-Host "[ERROR] Port $($Uri.Port) is already in use by PID $($Existing.OwningProcess)." -ForegroundColor Red
    Write-Host "Close the other TradeDesk LC terminal (press Enter there) or stop PID $($Existing.OwningProcess) before running again." -ForegroundColor Yellow
    exit 1
}

$ServerArgs = @("-u", "-m", "app.app", "--host", $Uri.Host, "--port", "$($Uri.Port)", "--reset-db")
if ($SeedBugs) {
    $ServerArgs += "--seed-bugs"
}

$ServerProc = $null
$HardcodingExit = 1
$PytestExit = 1
$TriggerOk = $false

try {
    Write-Host ""
    Write-Host "=== TradeDesk LC — One-Command Runner ===" -ForegroundColor Cyan
    Write-Host "[1/5] Starting TradeDesk LC server ($BaseUrl, seed_bugs=$SeedBugs)..." -ForegroundColor Yellow

    $ServerLog = Join-Path $ReportDir "server.log"
    $ServerErr = Join-Path $ReportDir "server_err.log"
    $ServerProc = Start-Process -FilePath $Python -ArgumentList $ServerArgs -WorkingDirectory $Root -PassThru -WindowStyle Hidden -RedirectStandardOutput $ServerLog -RedirectStandardError $ServerErr

    $Healthy = $false
    for ($i = 0; $i -lt 40; $i++) {
        if ($ServerProc.HasExited) {
            throw "Server exited early with code $($ServerProc.ExitCode). Check $ServerErr"
        }
        try {
            $Resp = Invoke-RestMethod -Uri $HealthUrl -TimeoutSec 2
            if ($Resp.status -eq "ok") {
                if ([bool]$Resp.seed_bugs -ne [bool]$SeedBugs) {
                    throw "Port $($Uri.Port) responded with seed_bugs=$($Resp.seed_bugs), expected $([bool]$SeedBugs)."
                }
                $Healthy = $true
                break
            }
        } catch {
            if ($_.Exception.Message -like "Port * responded with seed_bugs=*") {
                throw
            }
            Start-Sleep -Milliseconds 500
        }
    }
    if (-not $Healthy) {
        throw "Server did not become healthy at $HealthUrl within 20 seconds."
    }
    Write-Host "      Server ready (PID $($ServerProc.Id))." -ForegroundColor Green

    Write-Host "[2/5] Running zero-hardcoding static AST check..." -ForegroundColor Yellow
    $PrevEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    & $Python (Join-Path $Root "scripts\check_no_hardcoding.py")
    $HardcodingExit = $LASTEXITCODE
    $ErrorActionPreference = $PrevEap

    Write-Host "[3/5] Running Selenium WebDriver 4 test suite..." -ForegroundColor Yellow
    if ($Headless) {
        $env:TRADEDESK_HEADLESS = "true"
        Write-Host "      Browser mode: headless (-Headless)." -ForegroundColor Gray
    } else {
        $env:TRADEDESK_HEADLESS = "false"
        Write-Host "      Browser mode: visible Chrome (opens and closes for each test case)." -ForegroundColor Gray
    }
    $PytestArgs = @("-m", "pytest", "-c", (Join-Path $Root "automation\pytest.ini"), (Join-Path $Root "automation\tests"), "--html=$ReportPath", "--self-contained-html")
    if ($Filter -ne "") {
        $PytestArgs += @("-k", $Filter)
    }
    $ErrorActionPreference = "Continue"
    & $Python @PytestArgs
    $PytestExit = $LASTEXITCODE
    $ErrorActionPreference = $PrevEap

    Write-Host "[4/5] Verifying SQLite immutable audit-log triggers..." -ForegroundColor Yellow
    $DbPath = Join-Path $Root "app\tradedesk.db"
    $TriggerScript = @"
import sqlite3, sys
c = sqlite3.connect(r'$DbPath')
cnt = c.execute('SELECT COUNT(*) FROM audit_logs').fetchone()[0]
blocked = 0
for sql in ("UPDATE audit_logs SET action='TAMPERED' WHERE id=1", "DELETE FROM audit_logs WHERE id=1"):
    try:
        c.execute(sql)
    except sqlite3.IntegrityError:
        blocked += 1
c.close()
print(f'      Audit entries: {cnt} | Mutation probes blocked: {blocked}/2')
sys.exit(0 if blocked == 2 else 1)
"@
    $ErrorActionPreference = "Continue"
    $TriggerScript | & $Python -
    $TriggerOk = ($LASTEXITCODE -eq 0)
    $ErrorActionPreference = $PrevEap

    Write-Host "[5/5] Summary" -ForegroundColor Cyan
    Write-Host ("      Zero-Hardcoding Check : " + $(if ($HardcodingExit -eq 0) { "PASS" } else { "FAIL" }))
    Write-Host ("      Selenium Suite        : " + $(if ($PytestExit -eq 0) { "PASS" } else { "FAIL (exit $PytestExit)" }))
    Write-Host ("      Audit DB Triggers     : " + $(if ($TriggerOk) { "PASS (2/2 blocked)" } else { "FAIL" }))
    Write-Host "      Web App URL           : $BaseUrl (credentials in data\users.csv)"
    Write-Host "      HTML Test Report      : $ReportPath"
    Write-Host "      Failure Screenshots   : $(Join-Path $Root 'automation\reports\screenshots')"

    if (-not $NoOpen) {
        Start-Process $BaseUrl
        if (Test-Path $ReportPath) {
            Start-Process $ReportPath
        }
    }

    if (-not $CloseServer) {
        Write-Host ""
        Read-Host "TradeDesk LC is open. Press Enter to stop the server and exit" | Out-Null
    }
}
finally {
    Remove-Item Env:TRADEDESK_HEADLESS -ErrorAction SilentlyContinue
    if ($ServerProc -and -not $ServerProc.HasExited) {
        & taskkill.exe /T /F /PID $ServerProc.Id 2>$null | Out-Null
        Write-Host "Server process tree stopped cleanly (PID $($ServerProc.Id))." -ForegroundColor Gray
    }
}

if ($HardcodingExit -ne 0 -or $PytestExit -ne 0 -or -not $TriggerOk) {
    exit 1
}
exit 0
