# Downloads klasorundeki en yeni dal-proje-vNN.M.zip dosyasini projeye acar, kurar, yerelde kaydeder ve denetler.
# GitHub'a GONDERMEZ: hafta icindeki paketler (82.1, 82.2 ...) hafta sonunda 10-Haftalik-Yayin.cmd ile birlikte gider.
$ErrorActionPreference = "Stop"
$proje = Resolve-Path (Join-Path $PSScriptRoot "..")
$ust = Split-Path $proje -Parent
# Paket numarasi adin "-v" sonrasidir: hafta.sira ("dal-proje-v82.3 (2).zip" 82.3'tur). Eski tek sayililar
# ("v81") o haftanin 0. paketi sayilir. Ayni numarali birden cok indirme varsa en son indirilen secilir.
$desen = 'dal-proje-v(\d+)(?:\.(\d+))?'
$zipler = Get-ChildItem (Join-Path $env:USERPROFILE "Downloads") -Filter "dal-proje-v*.zip" |
    Where-Object { $_.BaseName -match $desen } |
    Sort-Object @{ Expression = { [int]([regex]::Match($_.BaseName, $desen).Groups[1].Value) } },
                @{ Expression = { $m = [regex]::Match($_.BaseName, $desen).Groups[2].Value; if ($m) { [int]$m } else { 0 } } },
                LastWriteTime
if (-not $zipler) { Write-Host "Downloads klasorunde dal-proje-v*.zip bulunamadi."; exit 1 }
$zip = $zipler | Select-Object -Last 1
Write-Host "En yeni surum: $($zip.Name)"
Set-Location $proje
Write-Host "Dongu calisiyorsa durduruluyor (egitimler son kayittan surer)..."
python -m dal.dongu dur | Out-Null
Start-Sleep -Seconds 8
Expand-Archive $zip.FullName -DestinationPath $ust -Force
python -m pip install -e ".[kod]" -q
if (Get-Command git -ErrorAction SilentlyContinue) {
    if (-not (Test-Path .git)) { git init -q; git config user.name "Akif"; git config user.email "akif@yerel" }
    $ad = ($zip.BaseName -replace ' \(\d+\)$', '')
    git add -A; git commit -q -m $ad; git log --oneline -1
    Write-Host "Yerelde kaydedildi. GitHub'a hafta sonunda 10-Haftalik-Yayin.cmd ile gider."
}
python -m dal.denetim --testsiz
Write-Host ""
Write-Host "Guncellendi: $($zip.BaseName). Donguyu yeniden baslatmak icin 2-Dongu-Baslat.cmd"
