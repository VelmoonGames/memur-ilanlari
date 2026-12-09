# Saatlik görevi kaldırır. Sayfa yayında kalır ama artık güncellenmez.
Unregister-ScheduledTask -TaskName 'Memur Ilan Paneli' -Confirm:$false
Write-Output "Gorev kaldirildi."
