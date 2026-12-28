# Vérifie l'installateur sur un vrai Windows : installer, jouer, mettre à jour, désinstaller.
param([string]$Exe)
$ErrorActionPreference = "Stop"
trap { Write-Host "::error::$_"; exit 1 }
$App = "$env:LOCALAPPDATA\Programs\TomsDarts"; $Donnees = "$env:LOCALAPPDATA\TomsDarts"; $U = "http://127.0.0.1:8180"
function Verifier($nom, $ok) { if (-not $ok) { throw "ÉCHEC : $nom" }; Write-Host "ok : $nom" }
function Attendre($test) { foreach ($i in 1..60) { try { if (& $test) { return $true } } catch {}; Start-Sleep -Milliseconds 500 }; return $false }
function Action($c) { Invoke-RestMethod "$U/api/action" -Method Post -ContentType "application/json" -Body ([Text.Encoding]::UTF8.GetBytes(($c | ConvertTo-Json))) | Out-Null }
# « -Wait » attendrait aussi l'application relancée par l'installateur.
function Installer($o) { $p = Start-Process $Exe $o -PassThru; if (-not $p.WaitForExit(120000)) { throw "ÉCHEC : installateur bloqué ($o)" } }
function Repond { (Invoke-RestMethod "$U/api/bonjour" -TimeoutSec 2).application -eq "flechettes" }

# Une ancienne version en zip, dont les joueurs doivent être repris.
$Vieux = "$env:USERPROFILE\Downloads\Toms-Darts-beta-0.4\Toms-Darts"
New-Item -ItemType Directory -Force "$Vieux\donnees", "$Vieux\application" | Out-Null
Set-Content "$Vieux\application\serveur.py" ""
[IO.File]::WriteAllText("$Vieux\donnees\reglages.json", '{"joueurs":[{"id":"a1","nom":"Ancien","couleur":"#e8503a"}],"salon":{"presents":["a1"]}}')

Installer "/S"
Verifier "programme installé" (Test-Path "$App\python\pythonw.exe")
$Lien = "$([Environment]::GetFolderPath('Desktop'))\Tom's Darts.lnk"
Verifier "icône sur le bureau" (Test-Path $Lien)
Start-Process $Lien
Verifier "l'application démarre par son icône" (Attendre { Repond })
Verifier "joueurs repris" ((Get-Content "$Donnees\reglages.json" -Raw -Encoding UTF8) -match "Ancien")
Action @{ action = "demarrer" }; Action @{ action = "flechette"; x = 0; y = 103 }
$Prenoms = "$Donnees\voix\prenoms"
Verifier "le commentateur connaît les prénoms" (& { foreach ($i in 1..240) { if ((Get-ChildItem "$Prenoms\*.wav" -ErrorAction SilentlyContinue).Count -ge 3) { return $true }; Start-Sleep -Seconds 1 }; Get-Content "$Donnees\journal.txt"; return $false })
Verifier "lancer enregistré" ((Get-Content "$Donnees\partie.json" -Raw) -match "103")
Verifier "Edge ouvert sur l'écran" (Attendre { Get-CimInstance Win32_Process -Filter "name='msedge.exe'" | Where-Object CommandLine -match "8180/ecran" })
try { Write-Host "::notice::toms-darts.local =" (Resolve-DnsName toms-darts.local -Type A -ErrorAction Stop | Select-Object -First 1).IPAddress } catch { Write-Host "::notice::toms-darts.local non résolu ici ($_)" }

$avant = (Get-CimInstance Win32_Process -Filter "name='pythonw.exe'").ProcessId
Installer "/S /RELANCER"
Verifier "relancée après mise à jour" (Attendre { (Repond) -and ((Get-CimInstance Win32_Process -Filter "name='pythonw.exe'").ProcessId -ne $avant) })
Verifier "partie conservée" ((Get-Content "$Donnees\partie.json" -Raw) -match "103")
Get-Content "$Donnees\journal.txt" -Encoding UTF8

Start-Process "$App\Desinstaller.exe" "/S" -Wait
Verifier "programme retiré" (Attendre { -not (Test-Path "$App\python") })
Verifier "données gardées" (Test-Path "$Donnees\reglages.json")
