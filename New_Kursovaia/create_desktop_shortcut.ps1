$ErrorActionPreference = "Stop"
$ProjectRoot = $PSScriptRoot
$ShortcutName = "New_Kursovaia.lnk"
$Desktop = [Environment]::GetFolderPath("Desktop")
$ShortcutPath = Join-Path $Desktop $ShortcutName

$Pythonw = Join-Path $ProjectRoot ".venv\Scripts\pythonw.exe"
if (-not (Test-Path $Pythonw)) {
    $cmd = Get-Command pythonw -ErrorAction SilentlyContinue
    if (-not $cmd) {
        Write-Host "Не найден pythonw. Сначала установите зависимости:" -ForegroundColor Yellow
        Write-Host "  python -m venv .venv"
        Write-Host "  .\.venv\Scripts\pip install -r requirements.txt"
        exit 1
    }
    $Pythonw = $cmd.Source
}

$Wsh = New-Object -ComObject WScript.Shell
$Sc = $Wsh.CreateShortcut($ShortcutPath)
$Sc.TargetPath = $Pythonw
$Sc.Arguments = "`"$ProjectRoot\main.py`""
$Sc.WorkingDirectory = $ProjectRoot
$Sc.Description = "Заполнение шаблонов договоров"
$Sc.IconLocation = "$Pythonw,0"
$Sc.Save()

Write-Host "Ярлык создан: $ShortcutPath" -ForegroundColor Green
