# Start JupyterLab for a study session, from the blog repo root.
#   .\tools\nbllm\start-jupyter.ps1                                  # opens the file browser
#   .\tools\nbllm\start-jupyter.ps1 posts\_study-2026-12-07.ipynb    # opens a notebook
# A terminal opened before you ran `setx ANTHROPIC_API_KEY ...` doesn't see the key yet,
# so this copies your saved (user-level) key into this session first. It never prints it.
param([string]$Notebook = "")

if (-not $env:ANTHROPIC_API_KEY) {
    $saved = [Environment]::GetEnvironmentVariable('ANTHROPIC_API_KEY', 'User')
    if ($saved) { $env:ANTHROPIC_API_KEY = $saved }
    else { Write-Warning "ANTHROPIC_API_KEY isn't set: ask() won't work. See tools\nbllm\README.md." }
}

Set-Location (Resolve-Path "$PSScriptRoot\..\..")
if ($Notebook) { jupyter lab $Notebook } else { jupyter lab }
