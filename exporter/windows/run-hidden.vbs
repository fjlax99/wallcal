' Starts the work feed export without flashing a PowerShell window every 15 minutes.
' Used by the "WallCal work feed" scheduled task: wscript.exe run-hidden.vbs <script.ps1>
Set sh = CreateObject("WScript.Shell")
cmd = "powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File """ & WScript.Arguments(0) & """"
sh.Run cmd, 0, True
