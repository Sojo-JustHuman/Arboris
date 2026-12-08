# Rust hizlandiricilarini kurar: once GitHub yayin sayfasindaki hazir tekerlekler (Rust gerekmez),
# yoksa bilgisayarda Rust (cargo) varsa yerelde derler. Ikisi de olmazsa ne gerektigini soyler.
$ErrorActionPreference = "Stop"
$proje = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $proje
$etiket = python -c "import sys; print(f'cp{sys.version_info[0]}{sys.version_info[1]}')"
$kurulan = 0
try {
    $yayin = Invoke-RestMethod "https://api.github.com/repos/Sojo-JustHuman/Arboris/releases/latest" -Headers @{ "User-Agent" = "Arboris" }
    $tekerlekler = $yayin.assets | Where-Object { $_.name -like "dal_*_rs-*-$etiket-*win_amd64.whl" }
    foreach ($t in $tekerlekler) {
        $yol = Join-Path $env:TEMP $t.name
        Write-Host "Indiriliyor: $($t.name)"
        Invoke-WebRequest $t.browser_download_url -OutFile $yol
        python -m pip install --force-reinstall -q $yol
        $kurulan++
    }
} catch {
    Write-Host "Yayin sayfasina ulasilamadi: $($_.Exception.Message)"
}
if ($kurulan -eq 0) {
    if (Get-Command cargo -ErrorAction SilentlyContinue) {
        Write-Host "Hazir tekerlek bulunamadi; Rust kurulu, yerelde derleniyor (birkac dakika surebilir)..."
        python -m pip install -q "maturin>=1.5,<2"
        Set-Location (Join-Path $proje "rust")
        python -m maturin build --release -m dal-kod-py/Cargo.toml -o ..\wheels
        python -m maturin build --release -m dal-invent-py/Cargo.toml -o ..\wheels
        Set-Location $proje
        Get-ChildItem wheels -Filter "dal_*_rs-*$etiket*.whl" | ForEach-Object { python -m pip install --force-reinstall -q $_.FullName; $kurulan++ }
    } else {
        Write-Host "Hazir tekerlek yok (haftalik yayinla gelir: 10-Haftalik-Yayin.cmd) ve bu bilgisayarda Rust kurulu degil."
        Write-Host "Arboris Python ile calismaya devam eder. Yayindan sonra bu kisayolu yeniden calistir."
        exit 0
    }
}
python -c "from dal.kod.cozucu import rust_var; from dal.invent.search import rust_available as r2; print('Kod cozucu Rust:', 'kurulu' if rust_var() else 'YOK'); print('Aritmetik icadi Rust:', 'kurulu' if r2() else 'YOK')"
