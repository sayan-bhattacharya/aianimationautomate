param(
    [Parameter(Mandatory=$true)][string]$SshTarget,
    [Parameter(Mandatory=$true)][string]$Commit,
    [string]$Destination = 'E:\betweenthenotes\She\she_full_song_master_4k_polished.mp4'
)

$ErrorActionPreference = 'Stop'
$remote = "/teamspace/studios/this_studio/SHE_Film_4K_OpenCV/$Commit/she_full_song_master_4k.mp4"
$destDir = Split-Path -Parent $Destination
New-Item -ItemType Directory -Force -Path $destDir | Out-Null
scp "${SshTarget}:$remote" $Destination
if (-not (Test-Path -LiteralPath $Destination)) { throw "Download did not produce $Destination" }
Write-Host "Downloaded polished SHE master to $Destination"
