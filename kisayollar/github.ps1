# Haftalik yayin: Arboris'i GitHub'a gonderir. Once yayin kopyasini kurup denetler, sorar, sonra gonderir
# ve haftayi etiketler ("v82": o haftanin 82.1, 82.2 ... paketlerinin hepsi). 6-Guncelle.cmd GitHub'a gondermez.
$ErrorActionPreference = "Continue"   # git ilerleme yazilarini hata kanalina yazar; hata sayilmasin
$proje = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $proje

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Write-Host "Git kurulu degil. Kurmak icin PowerShell'de:  winget install Git.Git"
    Write-Host "Kurduktan sonra bu pencereyi kapatip kisayolu yeniden calistir."
    exit 1
}
if (-not (Test-Path .git)) { git init -q; git config user.name "Akif"; git config user.email "akif@yerel" }

# Haftanin etiketi en son kurulan paketten gelir ("dal-proje-v82.35" -> "v82"). Once hesaplanir:
# "Yayin oncesi kayit" son kaydin adini degistirse de etiket kaybolmaz.
function SonPaket {
    $m = git log --format=%s 2>$null | Select-String -Pattern '^dal-proje-v(\d+)(\.\d+)?$' | Select-Object -First 1
    if ($m) { return $m.Line } else { return $null }
}
$sonPaket = SonPaket

Write-Host "1/4  Bekleyen degisiklikler kaydediliyor..."
# Artik depoda olmayan (.gitignore'un izin vermedigi) eski dosyalar yayindan cikar; diskteki kopyaya dokunulmaz
git ls-files -ci --exclude-standard | ForEach-Object { git rm -q --cached -- $_ }
git add -A
git diff --cached --quiet; if ($LASTEXITCODE -ne 0) { git commit -q -m "Yayin oncesi kayit" }
git rm -r -q --cached --ignore-unmatch modeller veri/anlama | Out-Null
git diff --cached --quiet; if ($LASTEXITCODE -ne 0) { git commit -q -m "Modeller ve uretilen veri depodan cikarildi" }

Write-Host "2/4  GitHub deposu..."
$uzak = git remote
if ($uzak -notcontains "origin") {
    $adres = Read-Host "GitHub deposunun adresi (ornek: https://github.com/kullaniciadi/arboris)"
    $adres = $adres.Trim().TrimEnd('/')
    if ($adres -notmatch '^https://github\.com/[^/]+/[^/]+$') { Write-Host "Adres https://github.com/ad/depo bicimiyle olmali."; exit 1 }
    if ($adres -notmatch '\.git$') { $adres += ".git" }
    git remote add origin $adres
}
git fetch -q origin 2>&1 | ForEach-Object { "$_" } | Out-Host
if ($LASTEXITCODE -ne 0) { Write-Host "GitHub'a ulasilamadi; hicbir sey gonderilmedi." -ForegroundColor Red; exit 1 }

# Giden sey bu klasorun kendisi degil, ayri kurulan yayin kopyasidir (tools/yayin.py): yerel gecmis gitmez,
# tools/yerel_kalanlar.txt icindeki bolumler (henuz dogrulanmayanlar) yalniz bu bilgisayarda kalir.
Write-Host "3/4  Yayin kopyasi hazirlaniyor ve denetleniyor..."
if (-not $sonPaket) {
    Write-Host "!! Haftanin etiketi bulunamadi: gecmiste 'dal-proje-vNN' kaydi yok. Once 6-Guncelle ile bir paket kur." -ForegroundColor Red
    exit 1
}
$kayit = (python tools/yayin.py --kaydet $sonPaket | Select-Object -Last 1)
if ($LASTEXITCODE -ne 0 -or "$kayit" -notmatch '^[0-9a-f]{40,64}$') {
    Write-Host "Hicbir sey gonderilmedi. Yukaridaki yaziyi gelistiriciye gonder." -ForegroundColor Red
    exit 1
}
git rev-parse --verify -q refs/remotes/origin/main | Out-Null
if ($LASTEXITCODE -eq 0) { git diff --stat=100 --stat-count=15 origin/main $kayit | Out-Host }
$c = Read-Host "Bu surum ($sonPaket) herkese acik olarak GitHub'a gonderilsin mi? (E/H)"
if ($c -notmatch '^[eEyY]') { Write-Host "Durduruldu; hicbir sey gonderilmedi."; exit 1 }

Write-Host "4/4  Gonderiliyor (ilk seferde tarayicida GitHub girisi istenebilir)..."
git push origin "${kayit}:refs/heads/main" 2>&1 | ForEach-Object { "$_" } | Out-Host
if ($LASTEXITCODE -ne 0) { Write-Host "Gonderilemedi. Yukaridaki yaziyi gelistiriciye gonder." -ForegroundColor Red; exit 1 }

# Haftanin etiketi: son paketin hafta numarasi ("dal-proje-v82.3" -> "v82"); o hafta yeniden yayinlanirsa tasinir.
$hafta = [regex]::Match($sonPaket, 'dal-proje-v(\d+)').Groups[1].Value
$etiket = "v" + $hafta
$paketler = $sonPaket -replace '^dal-proje-', ''
git tag -f -a $etiket $kayit -m "Haftalik surum $etiket ($paketler)" | Out-Null
git push -f origin "refs/tags/$etiket" 2>&1 | ForEach-Object { "$_" } | Out-Host
if ($LASTEXITCODE -ne 0) { Write-Host "Surum gitti ama etiket gonderilemedi; hazir paketler olusmaz. Yukaridaki yaziyi gelistiriciye gonder." -ForegroundColor Red; exit 1 }
Write-Host "Etiket: $etiket ($paketler)"
Write-Host "     Hazir paketler GitHub Actions'ta derleniyor (10-15 dk): depo sayfasinda Actions sekmesi."
Write-Host ""; Write-Host "Tamam: bu haftanin surumu GitHub'da." -ForegroundColor Green
