<#
.SYNOPSIS
    Rejoue en local toute la chaine de securite du pipeline.

.DESCRIPTION
    Les memes outils, les memes commandes et les memes regles que
    .github/workflows/ci.yml, mais sur le poste de developpement. Aucun outil
    n'a besoin d'etre installe : tout tourne en conteneur.

    Interet : corriger un finding sans attendre un aller-retour complet de
    pipeline, et produire les sorties a joindre au rapport.

.PARAMETER Skip
    Etapes a ne pas executer : semgrep, trivy-fs, hadolint, trivy-image, zap.
    Exemple : -Skip zap,trivy-image   (les deux plus longues)

.EXAMPLE
    .\scripts\scan-local.ps1
    .\scripts\scan-local.ps1 -Skip zap
#>
[CmdletBinding()]
param(
    [string[]] $Skip = @()
)

$ErrorActionPreference = 'Continue'

$racine = Split-Path -Parent $PSScriptRoot
$sorties = Join-Path $racine 'docs\security\local'
New-Item -ItemType Directory -Force -Path $sorties | Out-Null

$image = 'devsecops-fastapi:local'
$resultats = [ordered]@{}

function Write-Etape {
    param([string] $Titre)
    Write-Host ''
    Write-Host ('=' * 78) -ForegroundColor Cyan
    Write-Host "  $Titre" -ForegroundColor Cyan
    Write-Host ('=' * 78) -ForegroundColor Cyan
}

function Test-Ignore {
    param([string] $Nom)
    if ($Skip -contains $Nom) {
        Write-Host "  (ignore : -Skip $Nom)" -ForegroundColor DarkGray
        return $true
    }
    return $false
}

# --- Verification du prerequis ---------------------------------------------
docker info --format '{{.ServerVersion}}' 2>&1 | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Docker ne repond pas. Demarrez Docker Desktop puis relancez." -ForegroundColor Red
    exit 1
}

# Le cache Trivy est persiste dans un volume : la base de CVE (environ 150 Mo)
# n'est ainsi telechargee qu'une seule fois, et non a chaque execution.
docker volume create trivy-cache | Out-Null

# ---------------------------------------------------------------------------
#  1. Semgrep - SAST
# ---------------------------------------------------------------------------
Write-Etape '1/5  SEMGREP  (SAST - analyse statique du code source)'
if (-not (Test-Ignore 'semgrep')) {
    docker run --rm -v "${racine}:/src" -w /src semgrep/semgrep `
        semgrep scan --config=p/python --config=p/security-audit `
                     --config=p/secrets --config=.semgrep/rules `
                     --metrics=off . 2>&1 |
        Tee-Object -FilePath (Join-Path $sorties 'semgrep.txt')
    $resultats['Semgrep (SAST)'] = $LASTEXITCODE
}

# ---------------------------------------------------------------------------
#  2. Trivy filesystem - dependances, secrets, configuration
# ---------------------------------------------------------------------------
Write-Etape '2/5  TRIVY FS  (dependances + secrets + configuration)'
if (-not (Test-Ignore 'trivy-fs')) {
    docker run --rm -v trivy-cache:/root/.cache/trivy -v "${racine}:/src" -w /src `
        aquasec/trivy fs --no-progress --scanners vuln,secret,misconfig . 2>&1 |
        Tee-Object -FilePath (Join-Path $sorties 'trivy-fs.txt')
    $resultats['Trivy filesystem'] = $LASTEXITCODE
}

# ---------------------------------------------------------------------------
#  3. Hadolint - bonnes pratiques Dockerfile
# ---------------------------------------------------------------------------
Write-Etape '3/5  HADOLINT  (lint du Dockerfile)'
if (-not (Test-Ignore 'hadolint')) {
    Get-Content (Join-Path $racine 'Dockerfile') -Raw |
        docker run --rm -i hadolint/hadolint 2>&1 |
        Tee-Object -FilePath (Join-Path $sorties 'hadolint.txt')
    $resultats['Hadolint'] = $LASTEXITCODE
    if ($LASTEXITCODE -eq 0) { Write-Host '  Aucun probleme releve.' -ForegroundColor Green }
}

# ---------------------------------------------------------------------------
#  4. Trivy image - CVE de l'image construite
# ---------------------------------------------------------------------------
Write-Etape '4/5  TRIVY IMAGE  (CVE de l''image de conteneur)'
if (-not (Test-Ignore 'trivy-image')) {
    docker build -t $image $racine
    if ($LASTEXITCODE -eq 0) {
        $taille = docker images --format '{{.Size}}' $image
        Write-Host "  Taille de l'image : $taille" -ForegroundColor Yellow

        docker run --rm -v trivy-cache:/root/.cache/trivy `
            -v /var/run/docker.sock:/var/run/docker.sock `
            aquasec/trivy image --no-progress --severity HIGH,CRITICAL `
                                --ignore-unfixed $image 2>&1 |
            Tee-Object -FilePath (Join-Path $sorties 'trivy-image.txt')
        $resultats['Trivy image'] = $LASTEXITCODE
    } else {
        Write-Host '  Build en echec : scan d''image ignore.' -ForegroundColor Red
        $resultats['Trivy image'] = 1
    }
}

# ---------------------------------------------------------------------------
#  5. OWASP ZAP - DAST contre l'application reellement demarree
# ---------------------------------------------------------------------------
Write-Etape '5/5  OWASP ZAP  (DAST - application demarree)'
if (-not (Test-Ignore 'zap')) {
    Write-Host '  Attention : l''image ZAP pese environ 1,5 Go au premier lancement.' -ForegroundColor DarkGray

    docker rm -f zap-cible 2>&1 | Out-Null
    docker run -d --name zap-cible -p 8000:8000 -e API_KEY=cle-de-scan-uniquement $image | Out-Null

    # Attente active : lancer ZAP sur une application pas encore prete produit
    # un rapport vide, donc faussement rassurant.
    $prete = $false
    foreach ($i in 1..30) {
        try {
            Invoke-WebRequest -Uri 'http://localhost:8000/' -TimeoutSec 2 -UseBasicParsing | Out-Null
            Write-Host "  Application prete apres $i s." -ForegroundColor Green
            $prete = $true
            break
        } catch { Start-Sleep -Seconds 1 }
    }

    if ($prete) {
        $zapOut = Join-Path $racine 'zap-out'
        New-Item -ItemType Directory -Force -Path $zapOut | Out-Null

        # zap-api-scan.py pilote par la specification OpenAPI que FastAPI
        # expose : ZAP recoit la liste exacte des endpoints au lieu de devoir
        # les deviner en explorant des liens HTML (il n'y en a pas).
        docker run --rm --network host -v "${zapOut}:/zap/wrk:rw" `
            -t ghcr.io/zaproxy/zaproxy:stable `
            zap-api-scan.py -t http://localhost:8000/openapi.json -f openapi `
                            -r zap-report.html -J zap-report.json -w zap-report.md 2>&1 |
            Tee-Object -FilePath (Join-Path $sorties 'zap.txt')
        $resultats['OWASP ZAP'] = $LASTEXITCODE
        Write-Host "  Rapport HTML : $zapOut\zap-report.html" -ForegroundColor Yellow
    } else {
        Write-Host '  L''application n''a pas demarre : scan ZAP ignore.' -ForegroundColor Red
        docker logs zap-cible
        $resultats['OWASP ZAP'] = 1
    }

    docker rm -f zap-cible 2>&1 | Out-Null
}

# ---------------------------------------------------------------------------
#  Recapitulatif
# ---------------------------------------------------------------------------
Write-Etape 'RECAPITULATIF'
foreach ($cle in $resultats.Keys) {
    $code = $resultats[$cle]
    if ($code -eq 0) {
        Write-Host ('  {0,-22} PASS' -f $cle) -ForegroundColor Green
    } else {
        Write-Host ('  {0,-22} FINDINGS (code {1})' -f $cle, $code) -ForegroundColor Red
    }
}
Write-Host ''
Write-Host "  Sorties completes : $sorties"
Write-Host ''
