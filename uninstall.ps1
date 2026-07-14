# vidiv uninstaller (Windows / PowerShell) -- reverses what install.ps1 copied.
# Usage: .\uninstall.ps1            interactive
#        .\uninstall.ps1 -DryRun    list what would happen, no removal, no prompts
#
# Only removes files that are identical to this repo's copies, so anything
# you've locally modified is kept (and reported). settings.json is edited
# only to remove the hook entries the installer merged in -- every other
# key is left untouched.

param(
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$RepoDir = $PSScriptRoot

function Confirm-Action($Prompt, $DefaultYes = $true) {
    if ($DryRun) { return $true }
    $suffix = if ($DefaultYes) { "[Y/n]" } else { "[y/N]" }
    $reply = Read-Host "$Prompt $suffix"
    if ([string]::IsNullOrWhiteSpace($reply)) { return $DefaultYes }
    return $reply -match '^[Yy]'
}

function Remove-Tree($Src, $Dest, $Label) {
    if (-not (Test-Path $Src) -or -not (Test-Path $Dest)) { return }
    if ($DryRun) {
        Write-Host "[dry-run] would remove $Label from $Dest (unmodified files only)"
        return
    }
    $removed = 0
    $kept = 0
    foreach ($f in Get-ChildItem -Recurse -File $Src) {
        $rel = $f.FullName.Substring($Src.Length).TrimStart('\', '/')
        $target = Join-Path $Dest $rel
        if (Test-Path $target) {
            $srcHash = (Get-FileHash $f.FullName -Algorithm SHA256).Hash
            $dstHash = (Get-FileHash $target -Algorithm SHA256).Hash
            if ($srcHash -eq $dstHash) {
                Remove-Item $target -Force
                $removed++
            } else {
                $kept++
            }
        }
    }
    # prune now-empty directories, deepest first
    foreach ($d in Get-ChildItem -Recurse -Directory $Dest -ErrorAction SilentlyContinue | Sort-Object { $_.FullName.Length } -Descending) {
        if (-not (Get-ChildItem $d.FullName -Force -ErrorAction SilentlyContinue)) {
            Remove-Item $d.FullName -Force
        }
    }
    if ((Test-Path $Dest) -and -not (Get-ChildItem $Dest -Force -ErrorAction SilentlyContinue)) {
        Remove-Item $Dest -Force
    }
    if ($kept -gt 0) {
        Write-Host "Removed $Label ($removed files; kept $kept locally-modified) from $Dest"
    } else {
        Write-Host "Removed $Label ($removed files) from $Dest"
    }
}

Write-Host ""
Write-Host "========================================"
Write-Host "  vidiv Uninstaller"
Write-Host "========================================"
Write-Host ""

if ($DryRun) {
    $ClaudeDir = Join-Path $HOME ".claude"
    Write-Host "[dry-run] target would default to: $ClaudeDir"
} else {
    Write-Host "1) Global  (`$HOME\.claude)"
    Write-Host "2) Project (.\.claude)"
    $targetChoice = Read-Host "Uninstall from [1/2]"
    if ($targetChoice -eq "2") {
        $ClaudeDir = Join-Path (Get-Location) ".claude"
    } else {
        $ClaudeDir = Join-Path $HOME ".claude"
    }
}
Write-Host "Target: $ClaudeDir"
Write-Host ""

if (Confirm-Action "Remove agents?" $true) {
    Remove-Tree "$RepoDir\agents" "$ClaudeDir\agents" "agents"
}

if (Confirm-Action "Remove slash commands?" $true) {
    Remove-Tree "$RepoDir\commands" "$ClaudeDir\commands" "commands"
}

if (Confirm-Action "Remove catalog search commands (/catalog:*)?" $true) {
    Remove-Tree "$RepoDir\tools\catalog" "$ClaudeDir\commands\catalog" "catalog commands"
    if ((Test-Path "$ClaudeDir\commands") -and -not (Get-ChildItem "$ClaudeDir\commands" -Force -ErrorAction SilentlyContinue)) {
        Remove-Item "$ClaudeDir\commands" -Force
    }
}

if (Confirm-Action "Remove skills?" $true) {
    Remove-Tree "$RepoDir\skills" "$ClaudeDir\skills" "skills"
}

if (Confirm-Action "Remove hooks?" $true) {
    if ($DryRun) {
        Write-Host "[dry-run] would remove vidiv hook entries from $ClaudeDir\settings.json and unmodified scripts from $ClaudeDir\hooks\scripts\"
    } else {
        # Must match the value install.ps1 used, so the merged
        # matcher-groups can be reconstructed exactly for removal.
        if ($targetChoice -eq "2") {
            $scriptsDirValue = "`${CLAUDE_PROJECT_DIR}/.claude/hooks/scripts"
        } else {
            $scriptsDirValue = "$ClaudeDir\hooks\scripts".Replace("\", "/")
        }
        if (Test-Path "$ClaudeDir\settings.json") {
            python "$RepoDir\scripts\uninstall_hooks.py" "$RepoDir\hooks\hooks.json" $scriptsDirValue "$ClaudeDir\settings.json"
        }
        Remove-Tree "$RepoDir\hooks\scripts" "$ClaudeDir\hooks\scripts" "hook scripts"
        if ((Test-Path "$ClaudeDir\hooks") -and -not (Get-ChildItem "$ClaudeDir\hooks" -Force -ErrorAction SilentlyContinue)) {
            Remove-Item "$ClaudeDir\hooks" -Force
        }
    }
}

if (Confirm-Action "Remove rules?" $true) {
    Remove-Tree "$RepoDir\rules" "$ClaudeDir\rules" "rules"
}

if (Confirm-Action "Remove CLAUDE.md templates?" $true) {
    Remove-Tree "$RepoDir\templates" "$ClaudeDir\templates" "templates"
}

if (Confirm-Action "Remove context/mode files?" $true) {
    Remove-Tree "$RepoDir\contexts" "$ClaudeDir\contexts" "contexts"
}

if (Confirm-Action "Remove MCP config reference (recommended.json)?" $true) {
    $mcpTarget = "$ClaudeDir\mcp-configs\recommended.json"
    if ($DryRun) {
        Write-Host "[dry-run] would remove $mcpTarget (if unmodified)"
    } elseif (Test-Path $mcpTarget) {
        $srcHash = (Get-FileHash "$RepoDir\mcp-configs\recommended.json" -Algorithm SHA256).Hash
        $dstHash = (Get-FileHash $mcpTarget -Algorithm SHA256).Hash
        if ($srcHash -eq $dstHash) {
            Remove-Item $mcpTarget -Force
            if ((Test-Path "$ClaudeDir\mcp-configs") -and -not (Get-ChildItem "$ClaudeDir\mcp-configs" -Force -ErrorAction SilentlyContinue)) {
                Remove-Item "$ClaudeDir\mcp-configs" -Force
            }
            Write-Host "Removed recommended.json from $ClaudeDir\mcp-configs\"
        } else {
            Write-Host "Kept $mcpTarget (locally modified)"
        }
    }
}

Write-Host ""
Write-Host "========================================"
if ($DryRun) {
    Write-Host "  Dry run complete. Nothing was removed."
} else {
    Write-Host "  Done. Uninstalled from: $ClaudeDir"
    Write-Host "  (Locally-modified files and your other"
    Write-Host "   settings.json keys were left in place.)"
}
Write-Host "========================================"
