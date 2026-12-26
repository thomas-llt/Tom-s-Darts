# Installe la version publiée d'avant, puis clique sur « Mettre à jour » comme le ferait un joueur.
param([string]$Ancien, [string]$Numero)
$ErrorActionPreference = "Stop"
trap { Write-Host "::error::$_"; exit 1 }
$U = "http://127.0.0.1:8180"
function Attendre($test) { foreach ($i in 1..90) { try { if (& $test) { return $true } } catch {}; Start-Sleep -Seconds 1 }; return $false }
$p = Start-Process $Ancien "/S" -PassThru; $p.WaitForExit(120000) | Out-Null
Start-Process "$([Environment]::GetFolderPath('Desktop'))\Tom's Darts.lnk"
if (-not (Attendre { Invoke-RestMethod "$U/api/action" -Method Post -ContentType "application/json" -Body '{"action":"mettre_a_jour"}' })) { throw "La mise à jour n'est pas proposée." }
if (-not (Attendre { (Invoke-RestMethod "$U/api/fixe" -TimeoutSec 2).version -match "$([regex]::Escape($Numero))$" })) { throw "La nouvelle version n'a pas redémarré." }
Write-Host "::notice::Mise à jour en un clic réussie vers la bêta $Numero"
