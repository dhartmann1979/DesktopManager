# Installiert das fertige Setup, startet die App mit nachgebauten Geräten und macht Bilder nach bilder\
param([string]$Setup)
$ErrorActionPreference = 'Stop'
New-Item -ItemType Directory -Force bilder | Out-Null
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
# -Wait von Start-Process wartet auch auf die App, die das Setup startet, also ewig
function Run($file, $options) {
    $process = Start-Process $file $options -PassThru
    if (!$process.WaitForExit(120000)) { throw "$file wird nicht fertig" }
}
function Shot($name) {
    $area = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
    $image = New-Object System.Drawing.Bitmap $area.Width, $area.Height
    [System.Drawing.Graphics]::FromImage($image).CopyFromScreen($area.Location, [System.Drawing.Point]::Empty, $area.Size)
    $image.Save("$pwd\bilder\$name.png")
    $image.Dispose()
    if ($env:BILDER_IM_PROTOKOLL) { Tell $name }
}
# Kommt an die Bilder nur über das Protokoll heran, wer die Ablage von GitHub nicht erreicht
function Tell($name) {
    $image = [System.Drawing.Image]::FromFile("$pwd\bilder\$name.png")
    $codec = [System.Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() | Where-Object MimeType -eq 'image/jpeg'
    $quality = New-Object System.Drawing.Imaging.EncoderParameters 1
    $quality.Param[0] = New-Object System.Drawing.Imaging.EncoderParameter ([System.Drawing.Imaging.Encoder]::Quality, [long]85)
    $memory = New-Object System.IO.MemoryStream
    $image.Save($memory, $codec, $quality)
    $image.Dispose()
    $text = [Convert]::ToBase64String($memory.ToArray())
    for ($i = 0; $i -lt $text.Length; $i += 4000) { "BILD $name " + $text.Substring($i, [Math]::Min(4000, $text.Length - $i)) }
}
try { Set-DisplayResolution -Width 1920 -Height 1080 -Force } catch { "Auflösung bleibt: $_" }
$app = "$env:LOCALAPPDATA\Programs\DesktopManager"
Run $Setup '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /TASKS=autostart /LOG=bilder\setup.log'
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
if ($theme -notlike '*Tafkardarso.theme') { throw 'Windows hat das Design nicht übernommen' }
(New-Object -ComObject Shell.Application).MinimizeAll()
$run = Start-Process "$app\DesktopManager.exe" '--demo' -PassThru
Start-Sleep 12
Shot 'windows'
Stop-Process $run
# Aktualisieren über sich selbst startet die App wieder
Run $Setup '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /UPDATE=1 /TRAY=1'
Start-Sleep 6
if (!(Get-Process DesktopManager -ErrorAction SilentlyContinue)) { throw 'Nach dem Update läuft die App nicht wieder' }
Run "$app\unins000.exe" '/VERYSILENT /SUPPRESSMSGBOXES'
Start-Sleep 4
if (Test-Path "$app\DesktopManager.exe") { throw 'Deinstallieren lässt die App liegen' }
if ((Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run').DesktopManager) { throw 'Autostart bleibt übrig' }
Write-Output 'Alles bestanden'
