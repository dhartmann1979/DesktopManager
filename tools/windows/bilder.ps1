# Installiert das fertige Setup, startet die App mit nachgebauten Geräten und macht Bilder nach bilder\
param([string]$Setup)
$ErrorActionPreference = 'Stop'
New-Item -ItemType Directory -Force bilder | Out-Null
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
function Shot($name) {
    $area = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
    $image = New-Object System.Drawing.Bitmap $area.Width, $area.Height
    [System.Drawing.Graphics]::FromImage($image).CopyFromScreen($area.Location, [System.Drawing.Point]::Empty, $area.Size)
    $image.Save("$pwd\bilder\$name.png")
}
$app = "$env:LOCALAPPDATA\Programs\DesktopManager"
Start-Process $Setup '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /TASKS=autostart /LOG=bilder\setup.log' -Wait
if (!(Test-Path "$app\DesktopManager.exe")) { throw 'Setup hat nichts installiert' }
(Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run').DesktopManager
& "$app\desktopmanager-konsole.exe" --version
& "$app\desktopmanager-konsole.exe" status --demo
if ($LASTEXITCODE) { throw 'status --demo scheitert' }
$run = Start-Process "$app\desktopmanager-konsole.exe" '--demo --verbose' -PassThru -RedirectStandardError bilder\demo.log -RedirectStandardOutput bilder\demo.txt
Start-Sleep 15
Shot 'app'
if ($run.HasExited) { Get-Content bilder\demo.log; throw 'Die App ist abgestürzt' }
Stop-Process $run
# mit den echten Geräten des Rechners, so wie bei der Anmeldung
$run = Start-Process "$app\DesktopManager.exe" '--tray' -PassThru
Start-Sleep 12
if ($run.HasExited) { throw 'Die App bleibt im Tray nicht am Laufen' }
Shot 'tray'
Stop-Process $run
& "$app\desktopmanager-konsole.exe" einbauen
Start-Sleep 15
Shot 'design'
$theme = (Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Themes').CurrentTheme
Write-Output "Gewähltes Design: $theme"
# Aktualisieren über sich selbst startet die App wieder
Start-Process $Setup '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /UPDATE=1 /TRAY=1' -Wait
Start-Sleep 6
if (!(Get-Process DesktopManager -ErrorAction SilentlyContinue)) { throw 'Nach dem Update läuft die App nicht wieder' }
Start-Process "$app\unins000.exe" '/VERYSILENT /SUPPRESSMSGBOXES' -Wait
Start-Sleep 4
if (Test-Path "$app\DesktopManager.exe") { throw 'Deinstallieren lässt die App liegen' }
if ((Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run').DesktopManager) { throw 'Autostart bleibt übrig' }
Write-Output 'Alles bestanden'
