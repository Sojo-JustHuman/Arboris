# Haftalik yayin: Arboris'i GitHub'a gonderir. Once gecmisi ve gizli bilgileri denetler, sorar, sonra gonderir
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

# Haftanin etiketi en son kurulan paketten gelir ("dal-proje-v82.35" -> "v82"). Once hesaplanir: temiz baslangic
# ya da "Yayin oncesi kayit" son kaydin adini degistirse de etiket kaybolmaz.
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

Write-Host "2/4  Gecmis denetleniyor (yayinlanacak her dosya)..."
$bilinen = '^(src|tests|docs|bench|rust|tools|kisayollar|paket|veri/degerlendirme|\.github)/|^experiments/(a2_|a3_|sonuclar_)|' +
           '^(README\.md|README\.en\.md|[A-Z_0-9]+\.md|pyproject\.toml|\.gitignore|LICENSE)$'
$anahtar = "hf_[A-Za-z0-9]{30,}|ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9]{30,}|BEGIN (RSA|OPENSSH|EC) PRIVATE KEY"

function Denetle {
    # Yalnizca gonderilecek dalin (HEAD) gecmisi taranir; "eski-gecmis" gibi yerel dallar GitHub'a gitmez.
    $tum = git log HEAD --name-only --format="" | Where-Object { $_ } | Sort-Object -Unique
    $yabanci = @($tum | Where-Object { $_ -notmatch $bilinen })
    $gizli = @()
    foreach ($c in (git rev-list HEAD)) {
        $g = git grep -I -l -E $anahtar $c 2>$null
        # Bilinen sahte: kod derlemi suzgecinin testi; icinde gercek anahtar yok, yalnizca bir baslik satiri ("abc")
        $g = $g | Where-Object { -not ($_ -match ':tests/test_kodderlem\.py$' -and
            -not (git grep -I -l -E "hf_[A-Za-z0-9]{30,}|ghp_[A-Za-z0-9]{30,}|github_pat_|sk-[A-Za-z0-9]{30,}" $c -- tests/test_kodderlem.py)) }
        if ($g) { $gizli += $g }
    }
    return @{ tum = @($tum); yabanci = $yabanci; gizli = @($gizli | Sort-Object -Unique) }
}

function TemizBaslangic {
    # Su anki dosyalarla yeni, gecmissiz bir "main" dali; eski gecmis bu bilgisayarda "eski-gecmis" dalinda kalir.
    $eski = "eski-gecmis"
    if (git branch --list $eski) { $eski = "eski-gecmis-" + (Get-Date -Format "yyyyMMddHHmmss") }
    git branch -m $eski
    git checkout -q --orphan main
    git rm -r -q --cached . 2>$null | Out-Null
    git add -A
    $mesaj = if ($sonPaket) { $sonPaket } else { "Arboris: ilk yayin" }
    git commit -q -m $mesaj
    Write-Host "     Temiz baslangic yapildi. Eski gecmis bu bilgisayarda '$eski' dalinda duruyor; GitHub'a gitmez."
}

$d = Denetle
Write-Host ("     Gecmiste toplam {0} dosya var." -f $d.tum.Count)
if ($d.gizli.Count -gt 0 -or $d.yabanci.Count -gt 0) {
    if ($d.gizli.Count -gt 0) {
        Write-Host ""; Write-Host "!! Gecmiste gizli anahtar gibi gorunen icerik var:" -ForegroundColor Red
        $d.gizli | ForEach-Object { Write-Host "     $_" }
    }
    if ($d.yabanci.Count -gt 0) {
        Write-Host ""; Write-Host ("Gecmiste projenin bilinen klasorlerinin disinda {0} dosya var (ilk 30'u):" -f $d.yabanci.Count) -ForegroundColor Yellow
        $d.yabanci | Select-Object -First 30 | ForEach-Object { Write-Host "     $_" }
    }
    Write-Host ""
    Write-Host "T = temiz baslangic (ONERILEN): yalnizca projenin simdiki dosyalari gonderilir, eski gecmis gonderilmez."
    Write-Host "H = dur, hicbir sey gonderme."
    if ($d.gizli.Count -eq 0) { Write-Host "E = gecmisle birlikte oldugu gibi gonder." }
    $c = Read-Host "Secimin (T/H$(if ($d.gizli.Count -eq 0) { '/E' }))"
    if ($c -match '^[tT]') {
        TemizBaslangic
        $d = Denetle
        if ($d.gizli.Count -gt 0 -or $d.yabanci.Count -gt 0) {
            Write-Host "Temiz baslangictan sonra da bilinmeyen dosya kaldi; gonderilmedi. Su listeyi gelistiriciye gonder:" -ForegroundColor Red
            ($d.gizli + $d.yabanci) | ForEach-Object { Write-Host "     $_" }
            exit 1
        }
    } elseif ($c -match '^[eE]' -and $d.gizli.Count -eq 0) {
        Write-Host "     Gecmisle birlikte gonderilecek."
    } else {
        Write-Host "Durduruldu; hicbir sey gonderilmedi."; exit 1
    }
} else {
    Write-Host "     Temiz: yalnizca projenin kendi dosyalari var."
}

Write-Host "3/4  GitHub deposu..."
$uzak = git remote
if ($uzak -notcontains "origin") {
    $adres = Read-Host "GitHub deposunun adresi (ornek: https://github.com/kullaniciadi/arboris)"
    $adres = $adres.Trim().TrimEnd('/')
    if ($adres -notmatch '^https://github\.com/[^/]+/[^/]+$') { Write-Host "Adres https://github.com/ad/depo bicimiyle olmali."; exit 1 }
    if ($adres -notmatch '\.git$') { $adres += ".git" }
    git remote add origin $adres
}
git branch -M main

Write-Host "4/4  Gonderiliyor (ilk seferde tarayicida GitHub girisi istenebilir)..."
git push -u origin main 2>&1 | ForEach-Object { "$_" } | Out-Host
if ($LASTEXITCODE -ne 0) {
    Write-Host ""
    Write-Host "GitHub reddetti. En sik nedeni: depoyu acarken GitHub'da README ya da LICENSE olusturulmus olmasi;"
    Write-Host "o zaman GitHub'daki gecmis bizimkiyle uyusmaz."
    $c = Read-Host "GitHub'daki dosyalarin yerine bu bilgisayardaki proje gecsin mi? (E/H)"
    if ($c -match '^[eEyY]') {
        git push -u origin main --force 2>&1 | ForEach-Object { "$_" } | Out-Host
    }
}
if ($LASTEXITCODE -eq 0) {
    # Haftanin etiketi: son paketin hafta numarasi ("dal-proje-v82.3" -> "v82"); o hafta yeniden yayinlanirsa tasinir.
    $son = if ($sonPaket) { $sonPaket } else { SonPaket }
    $h = [regex]::Match("$son", 'dal-proje-v(\d+)')
    if ($h.Success) {
        $etiket = "v" + $h.Groups[1].Value
        $paketler = (git log --format=%s | Select-String -Pattern ("^dal-proje-v" + $h.Groups[1].Value + "(\.\d+)?$") |
                     ForEach-Object { $_.Line -replace '^dal-proje-', '' }) -join ", "
        if (-not $paketler) { $paketler = $son -replace '^dal-proje-', '' }
        git tag -f -a $etiket -m "Haftalik surum $etiket ($paketler)" | Out-Null
        git push -f origin $etiket 2>&1 | ForEach-Object { "$_" } | Out-Host
        Write-Host "Etiket: $etiket ($paketler)"
        Write-Host "     Hazir paketler GitHub Actions'ta derleniyor (10-15 dk): depo sayfasinda Actions sekmesi."
    } else {
        Write-Host ""
        Write-Host "!! Haftanin etiketi olusturulamadi: gecmiste 'dal-proje-vNN' kaydi yok." -ForegroundColor Red
        Write-Host "   Etiket olmadan surum sayfasi ve hazir paketler olusmaz. Once 6-Guncelle ile bir paket kur."
    }
    Write-Host ""; Write-Host "Tamam: bu haftanin surumu GitHub'da." -ForegroundColor Green
} else {
    Write-Host "Gonderilemedi. Yukaridaki yaziyi gelistiriciye gonder."
}
