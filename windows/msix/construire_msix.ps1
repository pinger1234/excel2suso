# Construit les paquets MSIX à partir de dist\excel2suso (produit par windows\construire.bat).
#   dist\excel2suso-store.msix   à déposer dans Partner Center : non signé, le Microsoft Store le signe lui-même
#   dist\excel2suso-test.msix    signé avec un certificat de test, pour essayer l'installation avant le Store
#   dist\excel2suso-test.cer     ce certificat, à approuver sur le PC d'essai
# Identité Partner Center : variables d'environnement MSIX_IDENTITY_NAME, MSIX_PUBLISHER, MSIX_PUBLISHER_NAME
# (sans elles, des valeurs d'essai sont utilisées : le paquet « store » sera alors refusé par Partner Center).
param([string]$Racine = (Resolve-Path "$PSScriptRoot\..\.."))
$ErrorActionPreference = "Stop"
Set-Location $Racine

$identite = if ($env:MSIX_IDENTITY_NAME) { $env:MSIX_IDENTITY_NAME } else { "excel2suso.essai" }
$editeur = if ($env:MSIX_PUBLISHER) { $env:MSIX_PUBLISHER } else { "CN=excel2suso-essai" }
$nomEditeur = if ($env:MSIX_PUBLISHER_NAME) { $env:MSIX_PUBLISHER_NAME } else { "excel2suso" }
$version = (Select-String -Path pyproject.toml -Pattern '^version\s*=\s*"([0-9.]+)"').Matches[0].Groups[1].Value
$parts = $version.Split(".") + @("0", "0", "0")
$version4 = ($parts[0..2] -join ".") + ".0"     # le Store exige un dernier chiffre à 0
Write-Host "Identité : $identite / $editeur / $nomEditeur / version $version4"

$kits = "${env:ProgramFiles(x86)}\Windows Kits\10\bin"
$outil = { param($nom) Get-ChildItem $kits -Recurse -Filter $nom | Where-Object { $_.FullName -match "\\x64\\" } |
           Sort-Object FullName -Descending | Select-Object -First 1 -ExpandProperty FullName }
$makeappx = & $outil "makeappx.exe"
$signtool = & $outil "signtool.exe"
if (-not $makeappx) { throw "makeappx.exe introuvable : installez le SDK Windows 10/11." }

$staging = "build\msix"
if (Test-Path $staging) { Remove-Item $staging -Recurse -Force }
New-Item -ItemType Directory -Path $staging | Out-Null
Copy-Item -Recurse dist\excel2suso "$staging\excel2suso"
Copy-Item -Recurse windows\msix\Assets "$staging\Assets"
$manifeste = Get-Content windows\msix\AppxManifest.xml -Raw -Encoding UTF8
$manifeste = $manifeste.Replace("{{IDENTITY_NAME}}", $identite)
$manifeste = $manifeste.Replace("{{PUBLISHER}}", $editeur)
$manifeste = $manifeste.Replace("{{PUBLISHER_NAME}}", $nomEditeur)
$manifeste = $manifeste.Replace("{{VERSION}}", $version4)
[IO.File]::WriteAllText("$Racine\$staging\AppxManifest.xml", $manifeste, (New-Object Text.UTF8Encoding $false))

& $makeappx pack /o /d $staging /p dist\excel2suso-store.msix
if ($LASTEXITCODE) { throw "makeappx a échoué" }

# copie de test signée avec un certificat auto-signé dont le sujet est l'éditeur du paquet
$cert = New-SelfSignedCertificate -Type Custom -Subject $editeur -KeyUsage DigitalSignature -FriendlyName "excel2suso essai" `
        -CertStoreLocation "Cert:\CurrentUser\My" -TextExtension @("2.5.29.37={text}1.3.6.1.5.5.7.3.3", "2.5.29.19={text}")
$mdp = ConvertTo-SecureString -String "excel2suso" -Force -AsPlainText
Export-PfxCertificate -Cert $cert -FilePath build\essai.pfx -Password $mdp | Out-Null
Export-Certificate -Cert $cert -FilePath dist\excel2suso-test.cer | Out-Null
Copy-Item dist\excel2suso-store.msix dist\excel2suso-test.msix
& $signtool sign /fd SHA256 /f build\essai.pfx /p excel2suso dist\excel2suso-test.msix
if ($LASTEXITCODE) { throw "signtool a échoué" }
Write-Host "Terminé : dist\excel2suso-store.msix (Partner Center), dist\excel2suso-test.msix + .cer (essai)"
