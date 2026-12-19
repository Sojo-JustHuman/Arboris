# Masaustune Arboris kisayollari ekler.
$kisayollar = $PSScriptRoot
$masaustu = [Environment]::GetFolderPath("Desktop")
$ws = New-Object -ComObject WScript.Shell
$liste = @{
  "Arboris" = "1-Arboris-Ac.cmd";
  "Arboris Dongusu Baslat" = "2-Dongu-Baslat.cmd";
  "Arboris Dongu Durumu" = "3-Dongu-Durum.cmd";
  "Arboris Guncelle" = "6-Guncelle.cmd"
}
foreach ($ad in $liste.Keys) {
  $k = $ws.CreateShortcut((Join-Path $masaustu "$ad.lnk"))
  $k.TargetPath = Join-Path $kisayollar $liste[$ad]
  $k.WorkingDirectory = $kisayollar
  if ($ad -eq "Arboris") { $k.IconLocation = (Join-Path $kisayollar "arboris.ico") }
  $k.Save()
  Write-Host "Eklendi: $ad"
}
