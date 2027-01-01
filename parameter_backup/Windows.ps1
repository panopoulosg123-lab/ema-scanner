$ErrorActionPreference = 'Stop'
$root = Join-Path $env:USERPROFILE 'EMA-Backups'
try {
    [IO.Directory]::CreateDirectory($root) | Out-Null
    $log = Join-Path $root 'sync.log'
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $web = New-Object Net.WebClient
    $base = 'https://raw.githubusercontent.com/panopoulosg123-lab/ema-scanner/parameter-archives/'
    $rows = $web.DownloadString($base+'versions.json') | ConvertFrom-Json
    if (!$rows) { throw 'Empty archive list' }
    foreach ($row in $rows) {
        $rev = $row.commit
        if ($rev -cnotmatch '^[0-9a-f]{40}$') { throw 'Invalid revision' }
        $dest = Join-Path $root $rev
        $fresh = !(Test-Path -LiteralPath $dest)
        $dir = $dest
        if ($fresh) {
            $dir = Join-Path $root ([guid]::NewGuid().ToString())
            [IO.Directory]::CreateDirectory($dir) | Out-Null
        }
        $file = Join-Path $dir 'EMA-Parameters.zip'
        if ($fresh) { $web.DownloadFile($base+'versions/'+$rev+'.zip',$file) }
        if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $row.sha256) { throw "ZIP mismatch $rev" }
        $zip = [IO.Compression.ZipFile]::OpenRead($file)
        try {
            $reader = [IO.StreamReader]::new($zip.GetEntry('manifest.json').Open())
            $manifest = $reader.ReadToEnd() | ConvertFrom-Json
            $reader.Dispose()
            if ($manifest.commit -ne $rev) { throw 'Wrong manifest' }
            foreach ($name in 'Parameters.pdf','Parameters.md') {
                $path = Join-Path $dir $name
                if ($fresh) { [IO.Compression.ZipFileExtensions]::ExtractToFile($zip.GetEntry($name),$path) }
                if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $manifest.files.$name) { throw "Document mismatch $rev" }
            }
        } finally { $zip.Dispose() }
        if ($fresh) {
            $row | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $dir 'index.json') -Encoding ASCII
            [IO.Directory]::Move($dir,$dest)
        }
    }
    $rev,$row.date | Set-Content -LiteralPath (Join-Path $root 'LATEST.txt') -Encoding ASCII
    if ($env:EMA_MODE -ne 'sync') {
        $bin = Join-Path $root 'tools'
        [IO.Directory]::CreateDirectory($bin) | Out-Null
        foreach ($script in 'Windows.ps1','Install-Windows.cmd') {
            $src = Join-Path $env:EMA_SOURCE $script
            if ($src -ne (Join-Path $bin $script)) { Copy-Item -LiteralPath $src -Destination $bin -Force }
        }
        $user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
        $action = New-ScheduledTaskAction -Execute $env:ComSpec -WorkingDirectory $bin -Argument '/d /c Install-Windows.cmd sync'
        $daily = New-ScheduledTaskTrigger -Daily -At '19:00'
        $login = New-ScheduledTaskTrigger -AtLogOn -User $user
        $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
        $principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
        Register-ScheduledTask -TaskName EMA-Parameters -Principal $principal -Action $action -Trigger @($daily,$login) -Settings $settings -Force | Out-Null
        if ((Get-ScheduledTask -TaskName EMA-Parameters).Triggers.Count -ne 2) { throw 'Schedule not verified' }
        Write-Host "Installed EMA-Parameters in $root"
    }
    Add-Content -LiteralPath $log -Value "$(Get-Date -Format s) OK $rev"
    exit 0
} catch {
    Write-Host $_
    if ($log) { Add-Content -LiteralPath $log -Value "$(Get-Date -Format s) ERROR $_" }
    exit 1
}

# End of input
