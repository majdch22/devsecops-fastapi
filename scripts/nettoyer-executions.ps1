<#
.SYNOPSIS
    Supprime les anciennes executions du pipeline, pour ne garder que les deux
    qui servent a la demonstration : la derniere sur `main` et la derniere sur
    `fix/durcissement-securite`.

.DESCRIPTION
    L'onglet Actions accumule les executions : les iterations de mise au point
    du pipeline, et celles des branches Dependabot. Avant une presentation, on
    veut n'y voir que deux executions : « avant » et « apres ».

    Ce script a besoin d'un jeton GitHub, que vous fournissez vous-meme.

    Creer le jeton :
      https://github.com/settings/tokens?type=beta
      -> Generate new token
      -> Repository access : Only select repositories -> devsecops-fastapi
      -> Permissions -> Repository permissions -> Actions : Read and write
      -> Generate

.EXAMPLE
    ./scripts/nettoyer-executions.ps1
    # Affiche ce qui serait supprime, sans rien supprimer.

.EXAMPLE
    ./scripts/nettoyer-executions.ps1 -Supprimer
    # Supprime reellement.
#>
param(
    [string]$Depot = "majdch22/devsecops-fastapi",
    [switch]$Supprimer
)

$ErrorActionPreference = "Stop"

$jeton = Read-Host -AsSecureString "Collez votre jeton GitHub (il reste masque)"
$jetonClair = [Runtime.InteropServices.Marshal]::PtrToStringAuto(
    [Runtime.InteropServices.Marshal]::SecureStringToBSTR($jeton))

if ([string]::IsNullOrWhiteSpace($jetonClair)) {
    Write-Host "Aucun jeton fourni. Abandon." -ForegroundColor Red
    exit 1
}

$entetes = @{
    Authorization          = "Bearer $jetonClair"
    Accept                 = "application/vnd.github+json"
    "X-GitHub-Api-Version" = "2022-11-28"
}

Write-Host ""
Write-Host "Recuperation des executions de $Depot ..." -ForegroundColor Cyan

$executions = @()
$page = 1
while ($true) {
    $reponse = Invoke-RestMethod -Headers $entetes `
        -Uri "https://api.github.com/repos/$Depot/actions/runs?per_page=100&page=$page"
    if ($reponse.workflow_runs.Count -eq 0) { break }
    $executions += $reponse.workflow_runs
    if ($reponse.workflow_runs.Count -lt 100) { break }
    $page++
}

Write-Host "  $($executions.Count) execution(s) au total."

# Les deux a garder : la plus recente execution terminee de chaque branche.
$aGarder = @()
foreach ($branche in @("main", "fix/durcissement-securite")) {
    $derniere = $executions |
        Where-Object { $_.head_branch -eq $branche -and $_.status -eq "completed" } |
        Sort-Object -Property run_number -Descending |
        Select-Object -First 1
    if ($derniere) {
        $aGarder += $derniere.id
        Write-Host ("  GARDEE  #{0,-4} {1,-28} {2}" -f `
            $derniere.run_number, $branche, $derniere.conclusion) -ForegroundColor Green
    } else {
        Write-Host "  ATTENTION : aucune execution terminee sur $branche" -ForegroundColor Yellow
    }
}

$aSupprimer = $executions | Where-Object { $aGarder -notcontains $_.id }

Write-Host ""
Write-Host "$($aSupprimer.Count) execution(s) a supprimer :" -ForegroundColor Yellow
foreach ($e in $aSupprimer) {
    Write-Host ("   #{0,-4} {1,-44} {2}" -f $e.run_number, $e.head_branch, $e.conclusion)
}

if (-not $Supprimer) {
    Write-Host ""
    Write-Host "Essai a blanc : rien n'a ete supprime." -ForegroundColor Cyan
    Write-Host "Relancez avec -Supprimer pour supprimer reellement." -ForegroundColor Cyan
    exit 0
}

Write-Host ""
$ok = Read-Host "Supprimer ces $($aSupprimer.Count) execution(s) ? Cette action est definitive. (oui/non)"
if ($ok -ne "oui") { Write-Host "Abandon."; exit 0 }

$n = 0
foreach ($e in $aSupprimer) {
    try {
        Invoke-RestMethod -Method Delete -Headers $entetes `
            -Uri "https://api.github.com/repos/$Depot/actions/runs/$($e.id)" | Out-Null
        $n++
        Write-Host "  supprimee #$($e.run_number)"
    } catch {
        Write-Host "  echec #$($e.run_number) : $($_.Exception.Message)" -ForegroundColor Red
    }
}

Write-Host ""
Write-Host "$n execution(s) supprimee(s). Il en reste $($aGarder.Count)." -ForegroundColor Green
Write-Host "Verifiez : https://github.com/$Depot/actions" -ForegroundColor Cyan
