param(
    [Parameter(Mandatory = $true)]
    [string]$LinksFile,

    [Parameter(Mandatory = $true)]
    [int[]]$Indices,

    [string]$DownloadsDir = "$env:USERPROFILE\Downloads",

    [int]$TimeoutSeconds = 60,

    [int]$InterItemDelaySeconds = 8,

    [int]$AddressBarAttempts = 4
)

$ErrorActionPreference = 'Stop'

if (-not ('SageChromeWindow' -as [type])) {
    Add-Type @'
using System;
using System.Text;
using System.Runtime.InteropServices;

public class SageChromeWindow {
    public delegate bool EnumWindowsProc(IntPtr hWnd, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumWindowsProc callback, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hWnd);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetWindowText(IntPtr hWnd, StringBuilder text, int maxCount);
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint processId);
    [DllImport("user32.dll")] public static extern bool AttachThreadInput(uint source, uint target, bool attach);
    [DllImport("user32.dll")] public static extern bool ShowWindowAsync(IntPtr hWnd, int command);
    [DllImport("user32.dll")] public static extern bool BringWindowToTop(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
}
'@
}

function Get-WindowTitle([IntPtr]$Handle) {
    $builder = New-Object Text.StringBuilder 1024
    [void][SageChromeWindow]::GetWindowText($Handle, $builder, $builder.Capacity)
    $builder.ToString()
}

function Get-ChromeWindow {
    $script:chromeWindows = @()
    [SageChromeWindow]::EnumWindows({
        param($handle, $unused)
        if ([SageChromeWindow]::IsWindowVisible($handle) -and (Get-WindowTitle $handle) -like '* - Google Chrome') {
            $script:chromeWindows += $handle
        }
        return $true
    }, [IntPtr]::Zero) | Out-Null
    if ($script:chromeWindows.Count -ne 1) {
        throw "Expected exactly one Google Chrome window; found $($script:chromeWindows.Count)."
    }
    $script:chromeWindows[0]
}

function Set-ChromeForeground([IntPtr]$ChromeWindow) {
    for ($attempt = 1; $attempt -le 3; $attempt++) {
        $foreground = [SageChromeWindow]::GetForegroundWindow()
        [uint32]$foregroundPid = 0
        [uint32]$chromePid = 0
        $foregroundThread = [SageChromeWindow]::GetWindowThreadProcessId($foreground, [ref]$foregroundPid)
        $chromeThread = [SageChromeWindow]::GetWindowThreadProcessId($ChromeWindow, [ref]$chromePid)
        [void][SageChromeWindow]::AttachThreadInput($foregroundThread, $chromeThread, $true)
        try {
            [void][SageChromeWindow]::ShowWindowAsync($ChromeWindow, 9)
            [void][SageChromeWindow]::BringWindowToTop($ChromeWindow)
            [void][SageChromeWindow]::SetForegroundWindow($ChromeWindow)
        }
        finally {
            [void][SageChromeWindow]::AttachThreadInput($foregroundThread, $chromeThread, $false)
        }
        Start-Sleep -Milliseconds 500
        if ([SageChromeWindow]::GetForegroundWindow() -eq $ChromeWindow) { return }
        $activationShell = New-Object -ComObject WScript.Shell
        [void]$activationShell.AppActivate('Google Chrome')
        Start-Sleep -Milliseconds 600
        if ([SageChromeWindow]::GetForegroundWindow() -eq $ChromeWindow) { return }
    }
    throw 'Google Chrome did not become the foreground window.'
}

function Test-Pdf([string]$Path) {
    $stream = [IO.File]::OpenRead($Path)
    try {
        $buffer = New-Object byte[] 5
        if ($stream.Read($buffer, 0, 5) -ne 5) { return $false }
        [Text.Encoding]::ASCII.GetString($buffer) -eq '%PDF-'
    }
    finally { $stream.Dispose() }
}

$links = @(Get-Content -LiteralPath $LinksFile | Where-Object { $_.Trim() })
$chromeWindow = Get-ChromeWindow
$shell = New-Object -ComObject WScript.Shell
$oldClipboard = Get-Clipboard -Raw
$results = @()

try {
    foreach ($index in $Indices) {
        if ($index -lt 0 -or $index -ge $links.Count) {
            throw "Link index $index is outside 0..$($links.Count - 1)."
        }

        $url = $links[$index].Trim()
        $verified = $false
        for ($focusAttempt = 1; $focusAttempt -le $AddressBarAttempts -and -not $verified; $focusAttempt++) {
            Set-ChromeForeground $chromeWindow
            Set-Clipboard -Value $url
            Start-Sleep -Milliseconds 250
            $shell.SendKeys('^l')
            Start-Sleep -Milliseconds 250
            $shell.SendKeys('^v')
            Start-Sleep -Milliseconds 300
            $shell.SendKeys('^a')
            $shell.SendKeys('^c')
            Start-Sleep -Milliseconds 250
            $typed = (Get-Clipboard -Raw).Trim()
            if ($typed -eq $url) {
                $verified = $true
            }
            else {
                $shell.SendKeys('{ESC}')
                Start-Sleep -Seconds 4
            }
        }
        if (-not $verified) {
            throw "Address bar mismatch at index $index after $AddressBarAttempts attempts."
        }

        $baseline = @{}
        Get-ChildItem -LiteralPath $DownloadsDir -File -Filter '*.pdf' | ForEach-Object {
            $baseline[$_.FullName] = "$($_.Length):$($_.LastWriteTimeUtc.Ticks)"
        }

        $started = Get-Date
        $shell.SendKeys('{ENTER}')
        $downloaded = $null
        $lastPath = ''
        $lastLength = -1
        $deadline = $started.AddSeconds($TimeoutSeconds)
        while ((Get-Date) -lt $deadline) {
            Start-Sleep -Milliseconds 500
            $candidate = Get-ChildItem -LiteralPath $DownloadsDir -File -Filter '*.pdf' |
                Where-Object {
                    -not $baseline.ContainsKey($_.FullName) -or
                    $baseline[$_.FullName] -ne "$($_.Length):$($_.LastWriteTimeUtc.Ticks)"
                } |
                Sort-Object LastWriteTime -Descending |
                Select-Object -First 1
            if ($candidate) {
                if ($lastPath -eq $candidate.FullName -and $lastLength -eq $candidate.Length -and (Test-Pdf $candidate.FullName)) {
                    $downloaded = $candidate
                    break
                }
                $lastPath = $candidate.FullName
                $lastLength = $candidate.Length
            }
        }

        $results += [pscustomobject]@{
            Index = $index
            Downloaded = [bool]$downloaded
            File = if ($downloaded) { $downloaded.Name } else { '' }
            Url = $url
        }

        if ($InterItemDelaySeconds -gt 0) {
            Start-Sleep -Seconds $InterItemDelaySeconds
        }
    }
}
finally {
    Set-Clipboard -Value $oldClipboard
}

$results
