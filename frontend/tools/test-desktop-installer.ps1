# Run on a disposable Windows VM with a clean user profile.
param([Parameter(Mandatory)][string]$Setup)
$ErrorActionPreference = 'Stop'
$root = Join-Path $env:RUNNER_TEMP 'oma-nsis-payload'
$Setup = (Resolve-Path -LiteralPath $Setup).Path
& 7z x -y "-o$root" $Setup | Select-Object -Last 8
if ($LASTEXITCODE) { throw 'Could not verify the installer payload' }
$executables = @(Get-ChildItem -LiteralPath $root -File -Recurse -Filter '*.exe')
$executables | Select-Object Name, Length | Format-Table
$payload = @($executables | Where-Object { $_.Name -eq 'oma-verstas.exe' -and $_.Length -gt 300MB })
if ($payload.Count -ne 1) { throw 'Expected a single application with an embedded catalogue' }
$expected = (Get-FileHash -LiteralPath $payload[0].FullName).Hash
Write-Output "Application in installer: $expected"
$built = 'src-tauri/target/x86_64-pc-windows-msvc/release/oma-verstas.exe'
if (Test-Path $built) {
  Write-Output "Application in build directory: $((Get-FileHash $built).Hash)"
}

function Install-Candidate {
  $install = Start-Process -FilePath $Setup -ArgumentList '/S' -PassThru
  if (!$install.WaitForExit(240000)) { throw 'Timed out waiting for the installer' }
  Write-Host "Installer exit code: $($install.ExitCode)"
  if ($install.ExitCode -ne 0) { throw 'Silent installation failed' }
  $keys = @(
    'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*'
    'HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*'
    'HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*'
  )
  $entries = @(Get-ItemProperty -Path $keys -ErrorAction SilentlyContinue |
    Where-Object { $_.DisplayName -like '*OMA VERSTAS*' })
  $entries | Select-Object DisplayName, DisplayVersion, MainBinaryName, InstallLocation | Format-List | Out-Host
  $targets = @("$env:LOCALAPPDATA\OMA VERSTAS", "$env:ProgramFiles\OMA VERSTAS")
  foreach ($entry in $entries) {
    if ($entry.InstallLocation) { $targets += $entry.InstallLocation.Trim('"') }
  }
  foreach ($dir in ($targets | Sort-Object -Unique)) {
    if (!(Test-Path -LiteralPath $dir)) { continue }
    $files = Get-ChildItem -LiteralPath $dir -File -Filter '*.exe'
    $files | Select-Object FullName, Length | Format-Table | Out-Host
    foreach ($file in $files) {
      if ($file.Name -eq 'oma-verstas.exe' -and (Get-FileHash -LiteralPath $file.FullName).Hash -eq $expected) {
        return $file.FullName
      }
    }
  }
}

$binary = Install-Candidate
if (!$binary) {
  # Diagnose a missing prerequisite separately. Never silently pass a failed first install.
  $runtime = @($executables | Where-Object { $_.Name -match 'WebView2.*(Setup|Installer)' })
  if ($runtime.Count -eq 1) {
    $signature = Get-AuthenticodeSignature -FilePath $runtime[0].FullName
    if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation,') {
      throw 'Expected the signed Microsoft WebView2 runtime'
    }
    $r = Start-Process -FilePath $runtime[0].FullName -ArgumentList '/silent /install' -PassThru
    if (!$r.WaitForExit(180000)) { throw 'WebView2 installer timed out' }
    Write-Output "WebView2 installer exit code: $($r.ExitCode)"
    $binary = Install-Candidate
  }
  $firstInstallFailed = $true
}
if (!$binary) {
  Write-Warning 'No verified installation found. Testing the extracted executable for diagnostics only.'
  $binary = $payload[0].FullName
}
Write-Output "Launching verified binary: $binary"
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted') {
  throw 'Only run the interactive library test in an isolated hosted VM'
}
# Use a loopback-only Playwright connection for this test process and its WebView.
$listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, 0)
$listener.Start()
$env:OMA_TEST_PORT = $listener.LocalEndpoint.Port
$listener.Stop()
$testEnv = @{
  WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS = "--remote-debugging-port=$($env:OMA_TEST_PORT) --force-renderer-accessibility"
  WEBVIEW2_USER_DATA_FOLDER = (Join-Path $env:RUNNER_TEMP 'oma-test-webview')
}
function Test-Library([string]$mode) {
  $app = Start-Process -FilePath $binary -PassThru -Environment $testEnv
  try {
    for ($i=0; $i -lt 60; $i++) {
      Start-Sleep 1
      $app.Refresh()
      if ($app.HasExited) { throw "Early exit: $($app.ExitCode)" }
      if ($app.MainWindowHandle -ne 0 -and $app.Responding) {
        $webview = Get-CimInstance Win32_Process -Filter "Name='msedgewebview2.exe' AND ParentProcessId=$($app.Id)"
        if ($webview) { break }
      }
    }
    if (!$webview) { throw 'Window or WebView2 unavailable' }
    Start-Sleep 5
    $app.Refresh()
    if ($app.HasExited -or !$app.Responding) { throw 'Application stopped responding' }
    Write-Output "Window and WebView2 running: $($app.MainWindowTitle)"
    Add-Type -AssemblyName UIAutomationClient
    $window = [Windows.Automation.AutomationElement]::FromHandle($app.MainWindowHandle)
    $scope = [Windows.Automation.TreeScope]::Descendants
    for ($i=0; $i -lt 12; $i++) {
      $elements = $window.FindAll($scope, [Windows.Automation.Condition]::TrueCondition)
      $labels = @($elements | ForEach-Object { $_.Current.Name } | Where-Object { $_ })
      if ($labels -match 'Catalogue|Каталог') { break }
      Start-Sleep 1
    }
    $labels | Select-Object -First 12
    if (!($labels -match 'Catalogue|Каталог') -or !($labels -match 'Collection|Коллекци')) {
      throw 'The catalogue and collection controls were not rendered'
    }
    if ($firstInstallFailed) { throw 'Application launches, but the initial silent installation failed' }
    Write-Output 'Verified per-user installation, executable hash, application window, WebView2 and desktop navigation.'
    $session = Get-NetTCPConnection -LocalPort $env:OMA_TEST_PORT -State Listen -ErrorAction SilentlyContinue
    if (!$session) {
      Write-Output "WebView test flag present: $($webview.CommandLine.Contains('--remote-debugging-port='))"
      throw 'The test WebView did not expose a loopback connection for Playwright'
    }
    if ($session.LocalAddress -contains '127.0.0.1') { $env:OMA_TEST_ADDRESS = '127.0.0.1' }
    elseif ($session.LocalAddress -contains '::1') { $env:OMA_TEST_ADDRESS = '[::1]' }
    else { throw 'Expected a loopback-only browser connection' }
    node ./tools/test-desktop-library.mjs $mode
    if ($LASTEXITCODE) { throw "Library check failed: $mode" }
  } finally {
    if (!$app.HasExited) {
      $app.CloseMainWindow() | Out-Null
      if (!$app.WaitForExit(15000)) { throw 'Application did not close normally' }
    }
  }
}
Test-Library 'create'
Start-Sleep 3
Test-Library 'verify'
