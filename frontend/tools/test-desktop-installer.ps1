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
function Find-Widget([string]$kind, [string]$pattern) {
  $type = [Windows.Automation.ControlType]::$kind
  $condition = [Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::ControlTypeProperty, $type)
  for ($i=0; $i -lt 24; $i++) {
    $controls = $window.FindAll($scope, $condition)
    foreach ($control in $controls) {
      if ($control.Current.IsEnabled -and ([string]$control.Current.Name).Trim() -match $pattern) { return $control }
    }
    Start-Sleep -Milliseconds 400
  }
  $controls | Select-Object -First 12 | ForEach-Object { Write-Host "$kind $($_.Current.Name)" }
  throw "Missing $kind $pattern"
}
function Use-Widget([string]$kind, [string]$pattern) {
  $control = Find-Widget $kind $pattern
  Write-Host "Invoking $kind $($control.Current.Name)"
  $action = $null
  if ($control.TryGetCurrentPattern([Windows.Automation.InvokePattern]::Pattern, [ref]$action)) {
    $action.Invoke()
  } elseif ($control.TryGetCurrentPattern([Windows.Automation.TogglePattern]::Pattern, [ref]$action)) {
    $action.Toggle()
  } elseif ($control.TryGetCurrentPattern([Windows.Automation.ExpandCollapsePattern]::Pattern, [ref]$action)) {
    $action.Expand()
  } else {
    $control.GetSupportedPatterns() | ForEach-Object { Write-Host $_.ProgrammaticName }
    throw "No action available on $kind $pattern"
  }
  Start-Sleep -Milliseconds 1000
}
function Set-Field([string]$pattern, [string]$value) {
  $control = Find-Widget Edit $pattern
  $control.GetCurrentPattern([Windows.Automation.ValuePattern]::Pattern).SetValue($value)
  Start-Sleep -Milliseconds 600
}
function Choose-Standard {
  $box = Find-Widget ComboBox 'Execution'
  $expand = $box.GetCurrentPattern([Windows.Automation.ExpandCollapsePattern]::Pattern)
  $expand.Expand()
  Start-Sleep -Milliseconds 600
  $option = Find-Widget ListItem '^(Civilian|Standard)$'
  $select = $null
  if ($option.TryGetCurrentPattern([Windows.Automation.SelectionItemPattern]::Pattern, [ref]$select)) {
    $select.Select()
  } else {
    $option.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
  }
  Start-Sleep 1
  if ($expand.Current.ExpandCollapseState -eq 'Expanded') { $expand.Collapse() }
}
function Add-TestPhotos {
  $fixtures = Join-Path $env:RUNNER_TEMP 'Гараж 1975'
  New-Item -ItemType Directory -Path $fixtures | Out-Null
  $images = 'collection', 'duplicates', 'favourites', 'catalogue', 'archive'
  $paths = for ($index=0; $index -lt $images.Count; $index++) {
    $target = Join-Path $fixtures "car-$($index+1).webp"
    Copy-Item "public/images/mila-$($images[$index])-hero.webp" $target
    '"' + $target + '"'
  }
  Use-Widget Button '^Manage photos$'
  Use-Widget Button '^Add a photo$'
  # Limit the native file chooser interaction to our own application window.
  $picker = Find-Widget Window '^Open$'
  $controls = $picker.FindAll($scope, [Windows.Automation.Condition]::TrueCondition)
  $field = $controls | Where-Object {
    $_.Current.AutomationId -eq '1148' -and $_.Current.ClassName -eq 'Edit'
  } | Select-Object -First 1
  $open = $controls | Where-Object {
    $_.Current.AutomationId -eq '1' -and $_.Current.Name -eq 'Open'
  } | Select-Object -First 1
  if (!$field.Current.NativeWindowHandle -or !$open.Current.NativeWindowHandle) {
    $controls | Where-Object { $_.Current.AutomationId -eq '1148' } | ForEach-Object {
      Write-Host "$($_.Current.ClassName) $($_.Current.AutomationId) $($_.Current.NativeWindowHandle)"
    }
    throw 'Missing filename field or Open button'
  }
  # On Server the common dialog exposes these HWNDs as generic panes, without Value/Invoke.
  Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class GalleryPicker {
  [DllImport("user32.dll", CharSet = CharSet.Unicode)]
  private static extern IntPtr SendMessage(IntPtr control, uint message, IntPtr param, string text);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)]
  private static extern bool PostMessage(IntPtr control, uint message, IntPtr param, IntPtr data);
  public static void Choose(IntPtr field, IntPtr open, string files) {
    const uint WM_SETTEXT = 0x000C, BM_CLICK = 0x00F5;
    if (SendMessage(field, WM_SETTEXT, IntPtr.Zero, files) == IntPtr.Zero ||
        !PostMessage(open, BM_CLICK, IntPtr.Zero, IntPtr.Zero))
      throw new InvalidOperationException("The file chooser rejected the test selection.");
  }
}
'@
  [GalleryPicker]::Choose($field.Current.NativeWindowHandle, $open.Current.NativeWindowHandle, ($paths -join ' '))
  Start-Sleep 2
}
function Test-Photos {
  foreach ($index in 1..5) {
    $null = Find-Widget Button "^car-$index\.webp"
  }
  $null = Find-Widget Image '^car-4[.]webp$'
  Write-Output 'Verified five photos and cover number four.'
}

function Test-Controls([string]$mode) {
  $name = 'Гараж 1975'
  if ($mode -eq 'create') {
    Use-Widget Hyperlink '^Add your own$'
    Set-Field '^Model name' $name
    Use-Widget Button '^Save model$'
    $null = Find-Widget Button 'Move to trash'
    Write-Output 'Manual model saved.'
    Use-Widget Hyperlink '^Collection$'
    Use-Widget Hyperlink '^Find in catalogue$'
    Set-Field 'Search' 'Saratov GAZ-24 Volga'
    Use-Widget Button '^Search$'
    Use-Widget Hyperlink 'GAZ-24 Volga'
    Choose-Standard
    Use-Widget Button '^White$'
    $null = Find-Widget Image 'GAZ-24 Volga.*Civilian.*White'
    Use-Widget Button '^Add to Favourites$'
    Use-Widget Button '^Add to my collection$'
    Use-Widget Button '^Add to my collection$'
    $null = Find-Widget Hyperlink '^View my model$'
    Write-Output 'Catalogue model saved.'
  } elseif ($mode -eq 'verify') {
    $null = Find-Widget Hyperlink $name
    Write-Output 'Manual model present after reopening the app.'
    Use-Widget Hyperlink 'GAZ-24 Volga'
    $null = Find-Widget Text '^White$'
    Use-Widget Hyperlink '^Favourites$'
    $null = Find-Widget Hyperlink 'GAZ-24 Volga'
    Write-Output 'Verified manual model, white Volga and favourites after restart.'
    Use-Widget Hyperlink '^Collection$'
    Use-Widget Hyperlink $name
    Add-TestPhotos
    Use-Widget Button '^car-4[.]webp'
    Use-Widget Button '^Set as cover$'
    Use-Widget Button '^Save photos$'
    $null = Find-Widget Button 'Move to trash'
    Write-Output 'Saved five photos in the native gallery.'
  } else {
    Use-Widget Hyperlink $name
    Test-Photos
  }
}

function Test-Library([string]$mode) {
  $app = Start-Process -FilePath $binary -PassThru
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
    $checked = $false
    try {
      Test-Controls $mode
      $checked = $true
    } catch {
      Write-Host "Failed interaction: $($_.Exception.Message)"
      $window.FindAll($scope, [Windows.Automation.Condition]::TrueCondition) |
        Where-Object { $_.Current.Name } | Select-Object -First 42 |
        ForEach-Object { Write-Host "$($_.Current.ControlType.ProgrammaticName) $($_.Current.Name)" }
      throw
    }
  } finally {
    if (!$app.HasExited) {
      $app.CloseMainWindow() | Out-Null
      if (!$app.WaitForExit(15000) -and $checked) { throw 'Application did not close normally' }
    }
  }
}
Test-Library 'create'
Start-Sleep 3
Test-Library 'verify'
Start-Sleep 3
Test-Library 'gallery'
