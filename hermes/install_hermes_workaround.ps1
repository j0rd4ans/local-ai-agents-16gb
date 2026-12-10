# Workaround for the Hermes Agent installer on Windows (tested with Hermes Agent v1.0.0).
#
# The problem: in our Windows 11 VM, the official installer
#   irm https://hermes-agent.nousresearch.com/install.ps1 | iex
# failed twice, right after downloading Hermes, with "Cannot remove item ...\.git" (access denied)
# when it moves the downloaded program into place.
#
# The workaround: download Hermes straight into its final folder, using the git that the installer
# already put on the PC, then run the official installer again: it keeps this copy and finishes.
#
# Before running this script: run the official installer once (even if it fails), so that its git exists.
# Run with:  powershell -ExecutionPolicy Bypass -File .\install_hermes_workaround.ps1
# Read it first: it deletes and re-creates the folder %LOCALAPPDATA%\hermes\hermes-agent.

$ErrorActionPreference = "Stop"
$version = "v1.0.0"                                   # the version used in the video; change it for a newer one
$root = "$env:LOCALAPPDATA\hermes"
$dest = "$root\hermes-agent"

# 1. Find the git installed by the official installer
$git = (Get-ChildItem "$root\tools" -Recurse -Filter git.exe -ErrorAction SilentlyContinue |
        Where-Object { $_.FullName -like '*\cmd\git.exe' } | Select-Object -First 1).FullName
if (-not $git) { throw "Installer's git not found: run the official installer once first." }

# 2. Remove what the failed attempt left behind
if (Test-Path $dest) { cmd /c "attrib -r -h -s `"$dest\*.*`" /s /d >NUL 2>&1 & rmdir /s /q `"$dest`"" }
Get-ChildItem $root -Force -Filter ".hermes-clone-*" | ForEach-Object { cmd /c "rmdir /s /q `"$($_.FullName)`"" }

# 3. Download Hermes directly into its final folder, at the chosen version
$ErrorActionPreference = "Continue"
& $git clone --quiet --config core.longpaths=true --filter=blob:none --no-checkout --branch main https://github.com/NousResearch/hermes-agent.git $dest
& $git -C $dest fetch --quiet origin tag $version
& $git -C $dest checkout --quiet --force --detach $version
if ($LASTEXITCODE) { throw "git checkout failed" }

# 4. Run the official installer again (no background service, no browser, no desktop control)
$installer = "$env:TEMP\hermes_install.ps1"
Invoke-WebRequest https://hermes-agent.nousresearch.com/install.ps1 -OutFile $installer
& powershell -NoProfile -ExecutionPolicy Bypass -File $installer -NonInteractive -NoGatewayService -SkipBrowser -SkipComputerUse
