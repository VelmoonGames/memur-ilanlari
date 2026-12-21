@echo off
rem Telefonuna bildirim gidecek bir kisi ekler.
chcp 65001 >nul
cd /d "%~dp0.."
python -m toplayici.bildirim ekle
pause
