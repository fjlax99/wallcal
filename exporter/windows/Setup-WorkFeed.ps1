<#
.SYNOPSIS
  One-time setup of the WallCal work feed on your WORK computer (Windows + classic Outlook).

.DESCRIPTION
  1. Checks Git for Windows is installed.
  2. Makes a key that can push to your private feed repo only, and shows you how to add it
     to GitHub (Deploy keys, WITH write access, on the feed repo only).
  3. Downloads the feed repo to %LOCALAPPDATA%\WallCalFeed\repo.
  4. Asks where your bid spreadsheet is and saves the settings.
  5. Does a test run, then pushes the first work-feed.json.
  6. Creates the "WallCal work feed" scheduled task: every 15 minutes while you're signed in.

  Run it again any time to change the spreadsheet or repo. Nothing here signs in to Microsoft.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\Setup-WorkFeed.ps1
#>
[CmdletBinding()]
param(
    [string]$RepoUrl = '',
    [string]$BidsFile = ''
)

$ErrorActionPreference = 'Stop'
Remove-TypeData -TypeName System.Array -ErrorAction SilentlyContinue   # clean JSON lists on PowerShell 5.1
$RawBase  = 'https://raw.githubusercontent.com/fjlax99/wallcal/main/exporter/windows'
$AppDir   = Join-Path $env:LOCALAPPDATA 'WallCalFeed'
$RepoDir  = Join-Path $AppDir 'repo'
$Config   = Join-Path $AppDir 'feed-config.json'
$KeyFile  = Join-Path $env:USERPROFILE '.ssh\wallcal_feed_write'
$TaskName = 'WallCal work feed'

function Say([string]$text, [string]$color = 'White') { Write-Host $text -ForegroundColor $color }
function Step([string]$text) { Write-Host ''; Write-Host "== $text" -ForegroundColor Cyan }
function Fail([string]$text) { Write-Host ''; Write-Host $text -ForegroundColor Red; Read-Host 'Press Enter to close'; exit 1 }

function Run-Git([string[]]$gitArgs) {
    $old = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    try { $out = & git @gitArgs 2>&1 | Out-String } finally { $ErrorActionPreference = $old }
    return @{ ok = ($LASTEXITCODE -eq 0); out = $out.Trim() }
}

Say 'WallCal work feed setup' 'Green'
Say 'This sets up the job that sends your bids, tasks, meetings and email highlights to the wall board.'

# ----------------------------------------------------------------------------- 1. tools
Step '1. Checking Git and Outlook'
if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Fail ("Git isn't installed. Install 'Git for Windows' from https://git-scm.com/download/win " +
          "(the default options are fine), then close this window and run setup again.")
}
Say ('  Git: ' + ((& git --version) -join ''))
try {
    $ol = New-Object -ComObject Outlook.Application
    Say ('  Outlook: found (version ' + $ol.Version + ')')
} catch {
    Fail ("Couldn't open classic Outlook from a script: $($_.Exception.Message)`n" +
          "This needs classic Outlook for Windows (not 'New Outlook'). If Outlook is running as administrator, " +
          "close it and start it normally.")
}

# ----------------------------------------------------------------------------- 2. files
Step '2. Copying the job files'
New-Item -ItemType Directory -Path $AppDir -Force | Out-Null
foreach ($f in 'Export-WorkFeed.ps1', 'run-hidden.vbs', 'feed-config.example.json') {
    $local = $null
    if ($PSScriptRoot) { $local = Join-Path $PSScriptRoot $f }
    if ($local -and (Test-Path -LiteralPath $local)) {
        Copy-Item -LiteralPath $local -Destination (Join-Path $AppDir $f) -Force
    } else {
        Invoke-WebRequest -UseBasicParsing -Uri "$RawBase/$f" -OutFile (Join-Path $AppDir $f)
    }
    Unblock-File -Path (Join-Path $AppDir $f) -ErrorAction SilentlyContinue
    Say "  $f"
}

# ----------------------------------------------------------------------------- 3. key
Step '3. Key for pushing to your feed repo'
New-Item -ItemType Directory -Path (Split-Path $KeyFile) -Force | Out-Null
if (-not (Test-Path -LiteralPath $KeyFile)) {
    $keygen = 'ssh-keygen'
    $gitKeygen = Join-Path (Split-Path (Split-Path (Get-Command git).Source)) 'usr\bin\ssh-keygen.exe'
    if (Test-Path -LiteralPath $gitKeygen) { $keygen = $gitKeygen }
    # Start-Process passes -N "" through as an empty passphrase on every PowerShell version.
    $p = Start-Process -FilePath $keygen -NoNewWindow -Wait -PassThru `
        -ArgumentList ('-q -t ed25519 -N "" -C wallcal-feed-write -f "' + $KeyFile + '"')
    if ($p.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $KeyFile)) { Fail 'ssh-keygen failed to make the key.' }
    Say '  Made a new key.'
} else {
    Say '  Using the key made earlier.'
}
$pub = (Get-Content -LiteralPath "$KeyFile.pub" -Raw).Trim()
try { Set-Clipboard -Value $pub; $copied = $true } catch { $copied = $false }
Say ''
Say '  The key (one line):' 'Yellow'
Say "  $pub" 'Yellow'
Say ''
if ($copied) { Say '  It is already copied to your clipboard.' 'Green' }
Say '  On github.com, open your PRIVATE feed repo (for example wallcal-feed), then:'
Say '    Settings > Deploy keys > Add deploy key'
Say '    Title: Work computer (push)'
Say '    Key:   paste the line above'
Say '    TICK "Allow write access" (this computer needs to push; the Pi''s key stays read-only)'
Say '    Add key'
Say '  Only add it to the feed repo, never to the public wallcal repo.' 'Yellow'
Read-Host '  Press Enter once the key is added'

# ----------------------------------------------------------------------------- 4. repo
Step '4. Downloading the feed repo'
$env:GIT_SSH_COMMAND = 'ssh -i "' + $KeyFile.Replace('\', '/') + '" -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new'
$existingUrl = ''
if (Test-Path -LiteralPath (Join-Path $RepoDir '.git')) {
    $existingUrl = (Run-Git @('-C', $RepoDir, 'remote', 'get-url', 'origin')).out
}
while (-not $RepoUrl) {
    $hint = ''
    if ($existingUrl) { $hint = " [Enter = $existingUrl]" }
    $RepoUrl = (Read-Host "  Feed repo SSH address, like git@github.com:YOURNAME/wallcal-feed.git$hint").Trim()
    if (-not $RepoUrl -and $existingUrl) { $RepoUrl = $existingUrl }
    if ($RepoUrl -and $RepoUrl -notmatch '^(git@github\.com:|ssh://git@github\.com/)[\w.-]+/[\w.-]+?(\.git)?$') {
        Say '  That should look like git@github.com:YOURNAME/wallcal-feed.git (green Code button > SSH tab).' 'Red'
        $RepoUrl = ''
    }
}
if ($RepoUrl -match '/wallcal(\.git)?$') {
    Fail 'That is the public wallcal app repo. Use your PRIVATE feed repo instead (for example wallcal-feed).'
}
if ($existingUrl -and $existingUrl -ne $RepoUrl) {
    Say '  Repo address changed; downloading again.'
    Remove-Item -LiteralPath $RepoDir -Recurse -Force
}
if (-not (Test-Path -LiteralPath (Join-Path $RepoDir '.git'))) {
    $r = Run-Git @('clone', $RepoUrl, $RepoDir)
    if (-not $r.ok) {
        Fail ("Couldn't download the feed repo:`n" + $r.out + "`n`nCheck the address, and that the key above is under that repo's " +
              "Settings > Deploy keys with write access.")
    }
}
$sshCmd = 'ssh -i "' + $KeyFile.Replace('\', '/') + '" -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=accept-new'
Run-Git @('-C', $RepoDir, 'config', 'core.sshCommand', $sshCmd) | Out-Null
Run-Git @('-C', $RepoDir, 'config', 'user.name', 'WallCal feed') | Out-Null
Run-Git @('-C', $RepoDir, 'config', 'user.email', 'wallcal-feed@users.noreply.github.com') | Out-Null
if (-not (Run-Git @('-C', $RepoDir, 'rev-parse', '--verify', 'HEAD')).ok) {
    Run-Git @('-C', $RepoDir, 'checkout', '-q', '-b', 'main') | Out-Null       # brand-new empty repo
}
$probe = Run-Git @('-C', $RepoDir, 'push', '--dry-run', 'origin', 'HEAD')
if (-not $probe.ok -and $probe.out -match 'denied|not allowed|403|read only|read-only') {
    Fail ("GitHub won't let this key push:`n" + $probe.out + "`n`nEdit the deploy key on the feed repo and tick 'Allow write access'.")
}
Say "  Feed repo: $RepoDir"

# ----------------------------------------------------------------------------- 5. settings
Step '5. Your bid spreadsheet'
if (Test-Path -LiteralPath $Config) {
    $cfg = Get-Content -LiteralPath $Config -Raw -Encoding UTF8 | ConvertFrom-Json
} else {
    $cfg = Get-Content -LiteralPath (Join-Path $AppDir 'feed-config.example.json') -Raw -Encoding UTF8 | ConvertFrom-Json
}
$current = "$($cfg.bids_file)"
$repoCsv = Join-Path $RepoDir 'bids.csv'
if (-not $BidsFile) {
    $hint = ' [Enter = use bids.csv in the feed repo]'
    if ($current) { $hint = " [Enter = $current, or type REPO for bids.csv in the feed repo]" }
    Say '  Tip: in File Explorer, Shift + right-click the file > "Copy as path", then paste here.'
    Say '  Or leave it blank to use bids.csv kept in the feed repo (it is pulled before every export).'
    while ($true) {
        $BidsFile = (Read-Host "  Full path of the bid list (.xlsx or .csv)$hint").Trim().Trim('"')
        if (-not $BidsFile) { $BidsFile = $current }
        if ($BidsFile -eq 'REPO') { $BidsFile = '' }
        if (-not $BidsFile) { break }
        if (Test-Path -LiteralPath ([Environment]::ExpandEnvironmentVariables($BidsFile))) { break }
        Say "  Can't find $BidsFile" 'Red'
    }
}
if (-not $BidsFile) {
    if (Test-Path -LiteralPath $repoCsv) { Say "  Using the feed repo's bids.csv: $repoCsv" }
    else { Say "  Using the feed repo's bids.csv (not there yet; bids will be empty until it is added)." 'Yellow' }
}
$cfg.bids_file = $BidsFile
($cfg | ConvertTo-Json -Depth 6) | Set-Content -LiteralPath $Config -Encoding UTF8
Say "  Settings saved: $Config"
Say '  The spreadsheet needs a header row with at least Project and Due (or Bid Date) columns.'
Say '  GC, Location, Addenda, Status and Notes are used when present. Other column names can be added in the settings file.'

# ----------------------------------------------------------------------------- 6. test run + push
Step '6. Test run (nothing is sent yet)'
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $AppDir 'Export-WorkFeed.ps1') -NoPush
if ($LASTEXITCODE -ne 0) { Fail "The test run failed. The message above says why; the log is $AppDir\export.log" }
Say ''
Say "  Look over what will be sent: $RepoDir\$($cfg.feed_file)"
$go = Read-Host '  Send it to the feed repo now? [Y/n]'
if ($go -match '^(n|no)$') { Say 'Stopped before sending. Run setup again when ready.' 'Yellow'; exit 0 }
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $AppDir 'Export-WorkFeed.ps1')
if ($LASTEXITCODE -ne 0) { Fail "Pushing failed. The message above says why; the log is $AppDir\export.log" }

# ----------------------------------------------------------------------------- 7. schedule
Step '7. Running it every 15 minutes'
$action = New-ScheduledTaskAction -Execute 'wscript.exe' `
    -Argument ('"' + (Join-Path $AppDir 'run-hidden.vbs') + '" "' + (Join-Path $AppDir 'Export-WorkFeed.ps1') + '"')
$every = New-TimeSpan -Minutes 15
$t1 = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval $every -RepetitionDuration (New-TimeSpan -Days 3650)
$t2 = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
$t2.Repetition = $t1.Repetition
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 10) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
try {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
    try {
        Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger @($t1, $t2) -Settings $settings `
            -Description 'Sends work-feed.json to the WallCal wall board every 15 minutes.' | Out-Null
    } catch {
        # Some company PCs don't allow a sign-in trigger without admin rights; the repeating one is enough.
        Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $t1 -Settings $settings `
            -Description 'Sends work-feed.json to the WallCal wall board every 15 minutes.' | Out-Null
    }
} catch {
    Fail ("Couldn't create the scheduled task: $($_.Exception.Message)`nYour company may block this; " +
          "ask IT, or run Export-WorkFeed.ps1 by hand.")
}
Say "  Scheduled task '$TaskName' created (runs while you're signed in)."

Say ''
Say 'All set.' 'Green'
Say '  - The board picks up the file within 5 minutes.'
Say "  - Log: $AppDir\export.log"
Say "  - Settings: $Config (run setup again to change the spreadsheet)"
Say "  - To stop: Unregister-ScheduledTask -TaskName '$TaskName'"
Read-Host 'Press Enter to close'
