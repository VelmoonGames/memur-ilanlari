# Saatlik "Memur Ilan Paneli" görevini kurar (yeniden çalıştırmak güvenlidir: günceller).
$ErrorActionPreference = 'Stop'
$kok = Split-Path -Parent $PSScriptRoot
# Kısayol (WindowsApps) yerine kütüphanelerin kurulu olduğu asıl python dosyası.
$py = (& python.exe -c "import sys; print(sys.executable)").Trim()
$pyw = Join-Path (Split-Path $py) 'pythonw.exe'
if (-not (Test-Path $pyw)) { $pyw = $py }

$eylem = New-ScheduledTaskAction -Execute $pyw -Argument '-m toplayici.calistir' -WorkingDirectory $kok
$saatlik = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(2) -RepetitionInterval (New-TimeSpan -Hours 1)
$giriste = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$ayar = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 20)
$kim = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Limited

Register-ScheduledTask -TaskName 'Memur Ilan Paneli' -Action $eylem -Trigger @($saatlik, $giriste) `
    -Settings $ayar -Principal $kim -Description 'Kamu ilanlarini toplar ve GitHub sayfasini gunceller.' -Force | Out-Null
Write-Output "Kuruldu: 'Memur Ilan Paneli' saatte bir ve oturum acilinca calisacak ($pyw)."
