# Puts an AARAV icon on the Desktop. Run once. To undo, delete the icon.
$root = Split-Path $PSScriptRoot -Parent
$app = Join-Path $root ".venv\Scripts\aarav-app.exe"
if (-not (Test-Path $app)) { throw "First run: uv sync (in $root)" }
$link = Join-Path ([Environment]::GetFolderPath("Desktop")) "AARAV.lnk"
$shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($link)
$shortcut.TargetPath = $app
$shortcut.WorkingDirectory = $root
$shortcut.IconLocation = Join-Path $root "assets\aarav.ico"
$shortcut.Description = "AARAV - personal AI companion"
$shortcut.Save()
Write-Output "Created: $link"
