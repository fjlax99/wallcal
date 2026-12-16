<#
.SYNOPSIS
  Builds work-feed.json for the WallCal wall board and pushes it to your private feed repo.

.DESCRIPTION
  Runs on your WORK computer (Windows + classic Outlook), normally every 15 minutes from the
  "WallCal work feed" scheduled task that Setup-WorkFeed.ps1 creates. It reads, locally:
    - your bid spreadsheet (.xlsx/.xlsm/.xls via Excel, or .csv)      -> bids
    - Outlook calendar, today                                          -> meetings
    - Outlook Tasks / Microsoft To Do lists                            -> tasks
    - flagged emails in the Inbox                                      -> tasks ("Flagged email")
    - Inbox, last few days                                             -> replies needed, addenda, quotes
  It uses the Outlook and Excel already on this computer. It does not use Microsoft Graph or
  Azure and stores no Microsoft password. Format of the output: docs/work-feed.md.

.PARAMETER ConfigPath
  Settings file. Default: %LOCALAPPDATA%\WallCalFeed\feed-config.json

.PARAMETER NoPush
  Write work-feed.json and show a summary, but don't commit or push. For testing.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File Export-WorkFeed.ps1 -NoPush
#>
[CmdletBinding()]
param(
    [string]$ConfigPath = (Join-Path $env:LOCALAPPDATA 'WallCalFeed\feed-config.json'),
    [switch]$NoPush
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2
# Windows PowerShell 5.1 otherwise writes some lists as {"value": [...], "Count": n} in JSON.
Remove-TypeData -TypeName System.Array -ErrorAction SilentlyContinue

$AppDir  = Join-Path $env:LOCALAPPDATA 'WallCalFeed'
$LogFile = Join-Path $AppDir 'export.log'

# ----------------------------------------------------------------------------- helpers

function Write-Log([string]$msg) {
    $line = "{0}  {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $msg
    Write-Host $line
    try {
        if (-not (Test-Path $AppDir)) { New-Item -ItemType Directory -Path $AppDir -Force | Out-Null }
        Add-Content -Path $LogFile -Value $line -Encoding UTF8
        $lines = Get-Content -Path $LogFile -Encoding UTF8
        if ($lines.Count -gt 1000) { $lines | Select-Object -Last 500 | Set-Content -Path $LogFile -Encoding UTF8 }
    } catch { }
}

function Expand-Path([string]$p) {
    if (-not $p) { return '' }
    return [Environment]::ExpandEnvironmentVariables($p.Trim().Trim('"'))
}

function Get-Setting($cfg, [string]$name, $default) {
    $prop = $cfg.PSObject.Properties[$name]
    if ($null -eq $prop -or $null -eq $prop.Value) { return $default }
    return $prop.Value
}

# ISO-8601 with this computer's UTC offset, e.g. 2026-12-09T14:00:00-05:00
function To-Iso([datetime]$dt) {
    $dto = New-Object DateTimeOffset ([datetime]::SpecifyKind($dt, [DateTimeKind]::Local))
    return $dto.ToString("yyyy-MM-dd'T'HH:mm:sszzz", [Globalization.CultureInfo]::InvariantCulture)
}
function To-IsoDate([datetime]$dt) {
    return $dt.ToString('yyyy-MM-dd', [Globalization.CultureInfo]::InvariantCulture)
}

# Outlook's Restrict() wants dates in the computer's own short date/time format.
function To-OutlookDate([datetime]$dt) { return $dt.ToString('g') }

# Outlook uses 1 Jan 4501 for "no date".
function Is-NoDate($d) { return ($null -eq $d) -or ($d -isnot [datetime]) -or ($d.Year -ge 4500) }

function Get-Com($obj, [string]$name) {
    try { return $obj.$name } catch { return $null }
}

# Like Get-Com, for a property that is a collection (Attachments, ...). A function's output is
# unrolled, so Get-Com would hand back the items (or nothing) instead of the collection itself.
function Get-ComCollection($obj, [string]$name) {
    try { return ,($obj.$name) } catch { return $null }
}

function Clean-Subject([string]$s) {
    if (-not $s) { return '' }
    $s = $s -replace '^\s*((re|fw|fwd|aw|wg)\s*:\s*)+', ''
    $s = $s -replace '^\s*\[external\]\s*', ''
    return $s.Trim()
}

function Normalize-Header([string]$h) {
    if ($null -eq $h) { return '' }
    return (($h -replace '[^A-Za-z0-9#]', '').ToLowerInvariant())
}

function Release-Com($o) {
    if ($null -ne $o) { try { [void][Runtime.InteropServices.Marshal]::ReleaseComObject($o) } catch { } }
}

# ----------------------------------------------------------------------------- bids (spreadsheet)

function Read-SheetRows([string]$path, [string]$sheetName) {
    $ext = [IO.Path]::GetExtension($path).ToLowerInvariant()
    $rows = New-Object System.Collections.ArrayList
    if ($ext -eq '.csv') {
        foreach ($r in (Import-Csv -Path $path)) {
            $h = @{}
            foreach ($p in $r.PSObject.Properties) { $h[$p.Name] = $p.Value }
            [void]$rows.Add($h)
        }
        return ,$rows
    }
    # .xlsx / .xlsm / .xls: read with Excel, read-only, in a hidden separate instance
    # (works even if you have the file open).
    $xl = $null; $wb = $null; $ws = $null; $range = $null
    try {
        $xl = New-Object -ComObject Excel.Application
        $xl.Visible = $false
        $xl.DisplayAlerts = $false
        $wb = $xl.Workbooks.Open($path, 0, $true)          # UpdateLinks=0, ReadOnly=true
        if ($sheetName) { $ws = $wb.Worksheets.Item($sheetName) } else { $ws = $wb.Worksheets.Item(1) }
        $range = $ws.UsedRange
        $vals = $range.Value2
        if ($null -eq $vals -or $vals -isnot [Array]) { return ,$rows }
        $nRows = $vals.GetUpperBound(0); $nCols = $vals.GetUpperBound(1)
        # header = first row that has at least two filled cells
        $hdrRow = 1
        for ($r = 1; $r -le [Math]::Min($nRows, 10); $r++) {
            $filled = 0
            for ($c = 1; $c -le $nCols; $c++) { if ($null -ne $vals[$r, $c] -and "$($vals[$r, $c])".Trim()) { $filled++ } }
            if ($filled -ge 2) { $hdrRow = $r; break }
        }
        $headers = @{}
        for ($c = 1; $c -le $nCols; $c++) {
            $name = "$($vals[$hdrRow, $c])".Trim()
            if ($name) { $headers[$c] = $name }
        }
        for ($r = $hdrRow + 1; $r -le $nRows; $r++) {
            $h = @{}; $any = $false
            foreach ($c in $headers.Keys) {
                $v = $vals[$r, $c]
                $h[$headers[$c]] = $v
                if ($null -ne $v -and "$v".Trim()) { $any = $true }
            }
            if ($any) { [void]$rows.Add($h) }
        }
        return ,$rows
    } finally {
        if ($wb) { try { $wb.Close($false) } catch { } }
        if ($xl) { try { $xl.Quit() } catch { } }
        Release-Com $range; Release-Com $ws; Release-Com $wb; Release-Com $xl
        [GC]::Collect(); [GC]::WaitForPendingFinalizers()
    }
}

function Find-Column($row, $aliases) {
    if ($null -eq $row) { return $null }
    $wanted = @($aliases | ForEach-Object { Normalize-Header $_ })
    foreach ($k in $row.Keys) { if ($wanted -contains (Normalize-Header $k)) { return $k } }
    return $null
}

function Parse-TimeOfDay($v) {
    if ($null -eq $v -or "$v".Trim() -eq '') { return $null }
    if ($v -is [double]) { return [datetime]::FromOADate($v - [Math]::Floor($v)).TimeOfDay }
    $t = [datetime]::MinValue
    if ([datetime]::TryParse("$v", [ref]$t)) { return $t.TimeOfDay }
    return $null
}

function Parse-Due($v, $timeV, [TimeSpan]$defaultTime) {
    if ($null -eq $v -or "$v".Trim() -eq '') { return $null }
    $dt = $null; $hasTime = $false
    if ($v -is [double]) {
        $dt = [datetime]::FromOADate($v)
        $hasTime = ($v - [Math]::Floor($v)) -gt 0.0000001
    } elseif ($v -is [datetime]) {
        $dt = $v; $hasTime = $v.TimeOfDay.TotalSeconds -gt 0
    } else {
        $t = [datetime]::MinValue
        if (-not [datetime]::TryParse("$v", [ref]$t)) { return $null }
        $dt = $t; $hasTime = ("$v" -match '\d:\d\d') -or ("$v" -match '\b\d{1,2}\s*(am|pm)\b')
    }
    if (-not $hasTime) {
        $tod = Parse-TimeOfDay $timeV
        if ($null -eq $tod) { $tod = $defaultTime }
        $dt = $dt.Date.Add($tod)
    }
    return $dt
}

function Read-Bids($cfg) {
    $path = Expand-Path (Get-Setting $cfg 'bids_file' '')
    $out = New-Object System.Collections.ArrayList
    if (-not $path) {
        # No spreadsheet chosen: use bids.csv kept in the feed repo (e.g. maintained from tagged emails).
        $repoDir = Expand-Path (Get-Setting $cfg 'repo_dir' '')
        if ($repoDir) { $path = Join-Path $repoDir 'bids.csv' }
    }
    if (-not $path) { Write-Log 'Bids: no bids_file set in the settings, skipping bids.'; return ,$out }
    if (-not (Test-Path -LiteralPath $path)) { Write-Log "Bids: can't find $path"; return ,$out }

    $rows = Read-SheetRows $path (Get-Setting $cfg 'bids_sheet' '')
    if ($rows.Count -eq 0) { Write-Log 'Bids: the spreadsheet has no rows.'; return ,$out }

    $cols = Get-Setting $cfg 'bids_columns' $null
    $first = $rows[0]
    $map = @{}
    foreach ($field in 'project', 'gc', 'due', 'due_time', 'location', 'addenda', 'status', 'notes', 'rfi_due', 'match') {
        $aliases = @($field)
        if ($field -eq 'due_time') { $aliases = @('due_time', 'Time', 'Due Time', 'Bid Time') }
        if ($field -eq 'rfi_due') { $aliases = @('RFI Due', 'RFIs Due', 'RFI Deadline') }
        if ($field -eq 'match') { $aliases = @('Match', 'Keywords', 'Match Words') }
        if ($cols -and $cols.PSObject.Properties[$field]) { $aliases = @($cols.$field) }
        $map[$field] = Find-Column $first $aliases
    }
    if (-not $map['project'] -or -not $map['due']) {
        Write-Log ("Bids: need a Project and a Due column. Found columns: " + (($first.Keys | Sort-Object) -join ', '))
        return ,$out
    }

    $defTime = [TimeSpan]::Parse((Get-Setting $cfg 'default_due_time' '14:00'))
    $skip = @((Get-Setting $cfg 'skip_statuses' @()) | ForEach-Object { "$_".Trim().ToLowerInvariant() })
    $bad = 0
    foreach ($r in $rows) {
        $project = "$($r[$map['project']])".Trim()
        if (-not $project) { continue }
        $status = ''
        if ($map['status']) { $status = "$($r[$map['status']])".Trim() }
        if ($status -and ($skip -contains $status.ToLowerInvariant())) { continue }
        $timeV = $null
        if ($map['due_time']) { $timeV = $r[$map['due_time']] }
        $due = Parse-Due $r[$map['due']] $timeV $defTime
        if ($null -eq $due) { $bad++; continue }
        $bid = [ordered]@{ project = $project; due = (To-Iso $due) }
        if ($map['gc'])       { $bid.gc = "$($r[$map['gc']])".Trim() }
        if ($map['location']) { $bid.location = "$($r[$map['location']])".Trim() }
        if ($map['addenda']) {
            $n = 0
            if ([int]::TryParse(("$($r[$map['addenda']])" -replace '\.0+$', ''), [ref]$n)) { $bid.addenda_count = $n }
        }
        if ($status) { $bid.status = $status }
        if ($map['notes']) { $notes = "$($r[$map['notes']])".Trim(); if ($notes) { $bid.notes = $notes } }
        if ($map['rfi_due']) {
            $rfi = Parse-Due $r[$map['rfi_due']] $null ([TimeSpan]::Parse('12:00'))
            if ($null -ne $rfi) { $bid.rfi_due = To-Iso $rfi }
        }
        # Extra phrases that identify this bid in email (";"-separated). Used for matching only,
        # removed before the feed is written.
        $keys = @($project)
        if ($map['match']) {
            $keys += @("$($r[$map['match']])" -split ';' | ForEach-Object { $_.Trim() } | Where-Object { $_.Length -ge 4 })
        }
        $bid._keys = $keys
        [void]$out.Add($bid)
    }
    if ($bad) { Write-Log "Bids: skipped $bad row(s) with no readable due date." }
    return ,$out
}

# ----------------------------------------------------------------------------- Outlook

function Get-Meetings($ns, $cfg) {
    $out = New-Object System.Collections.ArrayList
    $hidePrivate = [bool](Get-Setting $cfg 'hide_private_meetings' $true)
    $cal = $ns.GetDefaultFolder(9)                       # olFolderCalendar
    $items = $cal.Items
    $items.IncludeRecurrences = $true
    $items.Sort('[Start]')
    $start = (Get-Date).Date; $end = $start.AddDays(1)
    $filter = "[Start] < '" + (To-OutlookDate $end) + "' AND [End] > '" + (To-OutlookDate $start) + "'"
    $n = 0
    foreach ($a in $items.Restrict($filter)) {
        if (++$n -gt 200) { break }
        $subject = "$(Get-Com $a 'Subject')"
        $status = Get-Com $a 'MeetingStatus'
        if ($status -eq 5 -or $status -eq 7 -or $subject -match '^\s*(canceled|cancelled)\s*:') { continue }
        if ($hidePrivate -and (Get-Com $a 'Sensitivity') -eq 2) { $subject = 'Private appointment' }
        if (-not $subject.Trim()) { $subject = '(No title)' }
        $m = [ordered]@{ title = $subject.Trim() }
        if (Get-Com $a 'AllDayEvent') {
            $m.start = To-IsoDate $a.Start
            $m.end = To-IsoDate $a.End
            $m.all_day = $true
        } else {
            $m.start = To-Iso $a.Start
            $m.end = To-Iso $a.End
        }
        $loc = "$(Get-Com $a 'Location')".Trim()
        if ($loc) { $m.location = $loc }
        [void]$out.Add($m)
        Release-Com $a
    }
    return ,$out
}

function Add-TasksFromFolder($folder, $out, [int]$depth) {
    $items = $folder.Items.Restrict('[Complete] = False')
    foreach ($t in $items) {
        if ((Get-Com $t 'Class') -ne 48) { Release-Com $t; continue }   # olTask only
        $title = "$(Get-Com $t 'Subject')".Trim()
        if (-not $title) { Release-Com $t; continue }
        $task = [ordered]@{ title = $title; list = $folder.Name; source = 'todo' }
        $due = Get-Com $t 'DueDate'
        if (-not (Is-NoDate $due)) { $task.due = To-IsoDate $due }
        $imp = Get-Com $t 'Importance'
        if ($imp -eq 0) { $task.importance = 'low' } elseif ($imp -eq 2) { $task.importance = 'high' } else { $task.importance = 'normal' }
        [void]$out.Add($task)
        Release-Com $t
    }
    if ($depth -lt 2) { foreach ($sub in $folder.Folders) { Add-TasksFromFolder $sub $out ($depth + 1) } }
}

function Get-Tasks($ns) {
    $out = New-Object System.Collections.ArrayList
    # Microsoft To Do lists show up in classic Outlook as the Tasks folder and its subfolders.
    Add-TasksFromFolder ($ns.GetDefaultFolder(13)) $out 0          # olFolderTasks
    return ,$out
}

function Add-FlaggedFromFolder($folder, $out, [int]$depth, [int]$max) {
    foreach ($m in $folder.Items.Restrict('[FlagStatus] = 2')) {        # olFlagMarked
        if ($out.Count -ge $max) { break }
        if ((Get-Com $m 'Class') -ne 43) { Release-Com $m; continue }  # olMail only
        $title = Clean-Subject "$(Get-Com $m 'Subject')"
        if (-not $title) { $title = '(No subject)' }
        $task = [ordered]@{ title = $title; list = 'Flagged email'; source = 'flagged_email' }
        $due = Get-Com $m 'TaskDueDate'
        if (-not (Is-NoDate $due)) { $task.due = To-IsoDate $due }
        if ([int](Get-Com $m 'Importance') -eq 2) { $task.importance = 'high' }
        [void]$out.Add($task)
        Release-Com $m
    }
    if ($depth -lt 3) { foreach ($sub in $folder.Folders) { Add-FlaggedFromFolder $sub $out ($depth + 1) $max } }
}

function Get-Flagged($ns, $cfg) {
    $out = New-Object System.Collections.ArrayList
    Add-FlaggedFromFolder ($ns.GetDefaultFolder(6)) $out 0 ([int](Get-Setting $cfg 'max_items' 25) * 2)   # olFolderInbox
    return ,$out
}

function New-Matchers($bids) {
    # (phrase, project) pairs, longest phrase first so the most specific one wins
    $list = New-Object System.Collections.ArrayList
    foreach ($b in $bids) { foreach ($k in @($b._keys)) { if ($k) { [void]$list.Add(@{ key = "$k"; project = $b.project }) } } }
    return @($list | Sort-Object { $_.key.Length } -Descending)
}

function Match-Project([string]$text, $matchers) {
    if (-not $text) { return '' }
    foreach ($m in $matchers) { if ($text.IndexOf($m.key, [StringComparison]::OrdinalIgnoreCase) -ge 0) { return $m.project } }
    return ''
}

function Get-LastVerb($mail) {
    # 102 = replied, 103 = replied all, 104 = forwarded
    try { return [int]$mail.PropertyAccessor.GetProperty('http://schemas.microsoft.com/mapi/proptag/0x10810003') } catch { return 0 }
}

function Scan-Inbox($ns, $cfg, $projects) {
    $replies = New-Object System.Collections.ArrayList
    $addenda = New-Object System.Collections.ArrayList
    $quotes  = New-Object System.Collections.ArrayList
    $days = [int](Get-Setting $cfg 'days_back' 7)
    $maxScan = [int](Get-Setting $cfg 'max_emails_scanned' 400)
    $maxItems = [int](Get-Setting $cfg 'max_items' 25)
    $addPat = Get-Setting $cfg 'addenda_pattern' '\baddend(um|a)\b'
    $quotePat = Get-Setting $cfg 'quote_pattern' '\b(quote|quotation|proposal)\b'
    $ignorePat = Get-Setting $cfg 'ignore_senders_pattern' 'no-?reply|notification'
    $replyCat = "$(Get-Setting $cfg 'reply_category' 'Reply')".Trim()
    $replyAuto = [bool](Get-Setting $cfg 'include_replies' $true) -and [bool](Get-Setting $cfg 'reply_auto' $true)
    $includeReplies = [bool](Get-Setting $cfg 'include_replies' $true)

    $me = "$(Get-Com $ns.CurrentUser 'Name')".Trim()
    $inbox = $ns.GetDefaultFolder(6)
    $since = (Get-Date).Date.AddDays(-$days)
    $items = $inbox.Items.Restrict("[ReceivedTime] >= '" + (To-OutlookDate $since) + "'")
    $items.Sort('[ReceivedTime]', $true)
    $seenAdd = @{}; $n = 0
    foreach ($m in $items) {
        if (++$n -gt $maxScan) { break }
        if ((Get-Com $m 'Class') -ne 43) { Release-Com $m; continue }
        $subjectRaw = "$(Get-Com $m 'Subject')"
        $subject = Clean-Subject $subjectRaw
        $sender = "$(Get-Com $m 'SenderName')".Trim()
        $senderAddr = "$(Get-Com $m 'SenderEmailAddress')"
        $received = Get-Com $m 'ReceivedTime'
        if (($sender + ' ' + $senderAddr) -match $ignorePat) { Release-Com $m; continue }
        $project = Match-Project ($subject) $projects

        if ($includeReplies -and $replies.Count -lt $maxItems -and $sender -and $sender -ne $me) {
            $cats = "$(Get-Com $m 'Categories')"
            $wanted = $false
            if ($replyCat -and (($cats -split '[,;]') | ForEach-Object { $_.Trim() }) -contains $replyCat) { $wanted = $true }
            elseif ($replyAuto) {
                $to = "$(Get-Com $m 'To')"
                $direct = (-not $me) -or ($to.IndexOf($me, [StringComparison]::OrdinalIgnoreCase) -ge 0)
                $notAnswered = @(102, 103, 104) -notcontains (Get-LastVerb $m)
                if ($direct -and $notAnswered -and "$(Get-Com $m 'MessageClass')" -eq 'IPM.Note') {
                    $body = "$(Get-Com $m 'Body')"
                    if ($body.Length -gt 1500) { $body = $body.Substring(0, 1500) }
                    # Only the new part of the message, not the quoted thread below it
                    $body = ($body -split '(?m)^\s*(From:|-----Original Message-----|On .+ wrote:)')[0]
                    if ($subjectRaw.Contains('?') -or $body.Contains('?')) { $wanted = $true }
                }
            }
            if ($wanted) {
                $rep = [ordered]@{ from = $sender; subject = $subject; received = (To-Iso $received) }
                if ($project) { $rep.project = $project }
                [void]$replies.Add($rep)
            }
        }
        Release-Com $m
    }
    return @{ replies = $replies; addenda = $addenda; quotes = $quotes }
}

function Test-DocAttachment($mail) {
    # True if the email carries a real document (PDF, Excel, Word), not just a signature logo.
    $atts = Get-ComCollection $mail 'Attachments'
    if ($null -eq $atts) { return $false }
    $found = $false
    try {
        for ($i = 1; $i -le $atts.Count -and -not $found; $i++) {
            $a = $atts.Item($i)
            try { if ("$(Get-Com $a 'FileName')" -match '\.(pdf|xlsx?|xlsm|docx?)$') { $found = $true } }
            finally { Release-Com $a }
        }
    } finally { Release-Com $atts }
    return $found
}

function Get-ForwardedSender([string]$body) {
    # Name on the first "From:" line of a forwarded email, e.g. "From: Richard Braendle <rb@x.com>".
    if (-not $body) { return '' }
    if ($body -match '(?m)^\s*From:\s*"?([^"<\[\r\n]+?)"?\s*(<|\[|\r|\n|$)') {
        $name = $Matches[1].Trim()
        if ($name) { return $name }
    }
    return ''
}

function Scan-BidMail($ns, $cfg, $matchers) {
    # Quotes and addenda for bids on the board, over the last few weeks of the Inbox.
    # An email counts only if it names one of the bids (project name or a Match phrase).
    $quotes  = New-Object System.Collections.ArrayList
    $addenda = New-Object System.Collections.ArrayList
    if (@($matchers).Count -eq 0) { return @{ quotes = $quotes; addenda = $addenda } }
    $days = [int](Get-Setting $cfg 'bid_mail_days_back' 45)
    $maxScan = [int](Get-Setting $cfg 'bid_mail_max_scanned' 1500)
    $addPat = Get-Setting $cfg 'addenda_pattern' '\baddend(um|a)\b'
    $quotePat = Get-Setting $cfg 'quote_pattern' '\b(quote|quotation|proposal|pricing)\b|quote\s*#'
    $notQuotePat = Get-Setting $cfg 'not_quote_pattern' 'invitation|\binvite|bid notice|\bITB\b|reminder|left to submit|status update|\bRFIs?\b|addend'
    $ignorePat = Get-Setting $cfg 'ignore_senders_pattern' 'no-?reply|notification'
    # Subject of the invitations to bid that you send out (replies to these are quotes).
    $ownInvitePat = "$(Get-Setting $cfg 'own_invite_pattern' '^invitation to bid from\b')"
    $me = "$(Get-Com $ns.CurrentUser 'Name')".Trim()

    $inbox = $ns.GetDefaultFolder(6)
    $since = (Get-Date).Date.AddDays(-$days)
    $items = $inbox.Items.Restrict("[ReceivedTime] >= '" + (To-OutlookDate $since) + "'")
    $items.Sort('[ReceivedTime]', $true)
    $seenQ = @{}; $seenA = @{}; $n = 0; $skipped = 0; $lastError = ''
    foreach ($m in $items) {
        if (++$n -gt $maxScan) { break }
        # One unreadable email (encrypted, blocked, still downloading) must not stop the whole scan.
        try {
            if ((Get-Com $m 'Class') -ne 43) { continue }
            $subjectRaw = "$(Get-Com $m 'Subject')"
            $subject = Clean-Subject $subjectRaw
            $sender = "$(Get-Com $m 'SenderName')".Trim()
            $senderAddr = "$(Get-Com $m 'SenderEmailAddress')"
            if (-not $sender -or ($me -and $sender -eq $me)) { continue }
            $received = Get-Com $m 'ReceivedTime'

            if ($subject -match $addPat) {
                $project = Match-Project $subject $matchers
                if ($project) {
                    $num = ''
                    if ($subject -match 'addend(?:um|a)\s*(?:no\.?|number|#)?\s*(\d+)') { $num = $Matches[1] }
                    $key = ($project + '|' + $num).ToLowerInvariant()
                    if (-not $seenA.ContainsKey($key)) {
                        $seenA[$key] = $true
                        $a = [ordered]@{ project = $project; received = (To-Iso $received); summary = $subject }
                        if ($num) { $a.number = $num }
                        [void]$addenda.Add($a)
                    }
                }
                continue
            }

            # Quotes: from a person (not a bidding portal), not an invite/reminder, naming a bid.
            if (($sender + ' ' + $senderAddr) -match $ignorePat) { continue }
            # A supplier answering our own invitation to bid ("RE: Invitation to Bid from <your company> ...")
            # with a document attached is a quote, even though the subject says "invitation".
            $replyToOurs = $ownInvitePat -and ($subjectRaw -match '^\s*(re|aw)\s*:') -and ($subject -match $ownInvitePat)
            if ($replyToOurs) {
                if (-not (Test-DocAttachment $m)) { continue }
            } elseif ($subject -match $notQuotePat) { continue }
            $project = Match-Project $subject $matchers
            $isQuote = $replyToOurs -or ($subject -match $quotePat)
            $body = $null
            if (-not ($project -and $isQuote)) {
                # Only open the body when it could be a quote: an attachment or a quote word in the subject.
                $atts = Get-ComCollection $m 'Attachments'
                $attCount = 0
                if ($null -ne $atts) { $attCount = [int](Get-Com $atts 'Count'); Release-Com $atts }
                if (-not ($isQuote -or $attCount -gt 0)) { continue }
                $body = "$(Get-Com $m 'Body')"
                if ($body.Length -gt 1500) { $body = $body.Substring(0, 1500) }
                if (-not $project) { $project = Match-Project $body $matchers }
                if (-not $isQuote) { $isQuote = $body -match $quotePat }
            }
            if (-not ($project -and $isQuote)) { continue }
            # A quote a coworker forwarded: credit the supplier named in the forwarded header.
            $from = $sender
            if ($subjectRaw -match '^\s*(fw|fwd|wg)\s*:' -and "$(Get-Com $m 'SenderEmailType')" -eq 'EX') {
                if ($null -eq $body) {
                    $body = "$(Get-Com $m 'Body')"
                    if ($body.Length -gt 1500) { $body = $body.Substring(0, 1500) }
                }
                $orig = Get-ForwardedSender $body
                if ($orig) { $from = $orig }
            }
            $key = ($project + '|' + $from).ToLowerInvariant()
            if ($seenQ.ContainsKey($key) -or $quotes.Count -ge 300) { continue }
            $seenQ[$key] = $true
            [void]$quotes.Add([ordered]@{ project = $project; from = $from; received = (To-Iso $received) })
        } catch {
            $skipped++; $lastError = $_.Exception.Message
        } finally { Release-Com $m }
    }
    return @{ quotes = $quotes; addenda = $addenda; skipped = $skipped; last_error = $lastError }
}

# ----------------------------------------------------------------------------- git

function Invoke-Git([string]$repo, [string[]]$gitArgs) {
    $old = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    try { $out = & git -C $repo @gitArgs 2>&1 | Out-String } finally { $ErrorActionPreference = $old }
    if ($LASTEXITCODE -ne 0) { throw ("git " + ($gitArgs -join ' ') + " failed: " + $out.Trim()) }
    return $out.Trim()
}

# ----------------------------------------------------------------------------- main

try {
    if (-not (Test-Path -LiteralPath $ConfigPath)) { throw "Settings file not found: $ConfigPath. Run Setup-WorkFeed.ps1 first." }
    $cfg = Get-Content -LiteralPath $ConfigPath -Raw -Encoding UTF8 | ConvertFrom-Json
    $repo = Expand-Path (Get-Setting $cfg 'repo_dir' '')
    $feedFile = "$(Get-Setting $cfg 'feed_file' 'work-feed.json')".Trim()
    $key = Expand-Path (Get-Setting $cfg 'ssh_key' '')
    if (-not $repo -or -not (Test-Path -LiteralPath (Join-Path $repo '.git'))) { throw "Feed repo folder not found: $repo. Run Setup-WorkFeed.ps1 first." }
    if ($key) {
        $env:GIT_SSH_COMMAND = 'ssh -i "' + $key.Replace('\', '/') + '" -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=accept-new'
    }

    if (-not $NoPush) {
        # Pick up anything changed on GitHub (e.g. a README edit) so the push isn't rejected.
        try { Invoke-Git $repo @('pull', '--rebase', '--quiet') | Out-Null } catch { Write-Log "Warning: $($_.Exception.Message)" }
    }

    $warnings = New-Object System.Collections.ArrayList
    $bids = New-Object System.Collections.ArrayList
    try { $bids = Read-Bids $cfg } catch { [void]$warnings.Add("bids: $($_.Exception.Message)") }
    $matchers = New-Matchers $bids

    $ol = New-Object -ComObject Outlook.Application
    $ns = $ol.GetNamespace('MAPI')

    $meetings = New-Object System.Collections.ArrayList
    $tasks = New-Object System.Collections.ArrayList
    $inbox = @{ replies = @(); addenda = @(); quotes = @() }
    if (Get-Setting $cfg 'include_meetings' $true) {
        try { $meetings = Get-Meetings $ns $cfg } catch { [void]$warnings.Add("meetings: $($_.Exception.Message)") }
    }
    if (Get-Setting $cfg 'include_tasks' $true) {
        try { foreach ($t in (Get-Tasks $ns)) { [void]$tasks.Add($t) } } catch { [void]$warnings.Add("tasks: $($_.Exception.Message)") }
    }
    if (Get-Setting $cfg 'include_flagged' $true) {
        try { foreach ($t in (Get-Flagged $ns $cfg)) { [void]$tasks.Add($t) } } catch { [void]$warnings.Add("flagged: $($_.Exception.Message)") }
    }
    try { $inbox = Scan-Inbox $ns $cfg $matchers } catch { [void]$warnings.Add("inbox: $($_.Exception.Message)") }
    try {
        $bidMail = Scan-BidMail $ns $cfg $matchers
        $inbox.quotes = $bidMail.quotes
        $inbox.addenda = $bidMail.addenda
        if ($bidMail.skipped -gt 0) {
            [void]$warnings.Add("bid mail: skipped $($bidMail.skipped) email(s) Outlook couldn't read ($($bidMail.last_error))")
        }
    } catch { [void]$warnings.Add("bid mail: $($_.Exception.Message)") }
    foreach ($b in $bids) { if ($b.Contains('_keys')) { $b.Remove('_keys') } }

    # Bids without an Addenda column: count addenda emails that name the project.
    foreach ($b in $bids) {
        if (-not $b.Contains('addenda_count')) {
            $c = @($inbox.addenda | Where-Object { $_.project -eq $b.project }).Count
            if ($c -gt 0) { $b.addenda_count = $c }
        }
    }

    $feed = [ordered]@{
        generated_at   = To-Iso (Get-Date)
        bids           = @($bids)
        tasks          = @($tasks)
        meetings       = @($meetings)
        replies_needed = @($inbox.replies)
        addenda        = @($inbox.addenda)
        quotes         = @($inbox.quotes)
        # Problems from this run, so they can be seen without opening the log on this computer.
        warnings       = @($warnings | ForEach-Object { "$_" })
    }
    $json = ConvertTo-Json -InputObject $feed -Depth 6
    $target = Join-Path $repo $feedFile
    $dir = Split-Path -Parent $target
    if (-not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
    [IO.File]::WriteAllText($target, $json, (New-Object Text.UTF8Encoding $false))

    $summary = "bids {0}, tasks {1}, meetings {2}, replies {3}, addenda {4}, quotes {5}" -f `
        $bids.Count, $tasks.Count, $meetings.Count, @($inbox.replies).Count, @($inbox.addenda).Count, @($inbox.quotes).Count
    foreach ($w in $warnings) { Write-Log "Warning: $w" }

    if ($NoPush) {
        Write-Log "Wrote $target ($summary). Not pushed (-NoPush)."
        exit 0
    }
    Invoke-Git $repo @('add', '--', $feedFile) | Out-Null
    Invoke-Git $repo @('commit', '--quiet', '-m', 'Update work feed') | Out-Null
    Invoke-Git $repo @('push', '--quiet', 'origin', 'HEAD') | Out-Null
    Write-Log "Pushed ($summary)."
    exit 0
} catch {
    Write-Log "FAILED: $($_.Exception.Message)"
    exit 1
}
