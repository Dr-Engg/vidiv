# vidiv installer (Windows / PowerShell)
# Usage: .\install.ps1            interactive
#        .\install.ps1 -DryRun    list what would happen, no copying, no prompts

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

function Copy-Tree($Src, $Dest, $Label) {
    if (-not (Test-Path $Src)) { return }
    if ($DryRun) {
        $count = (Get-ChildItem -Recurse -File $Src | Measure-Object).Count
        Write-Host "[dry-run] would install $Label ($count files) -> $Dest"
        return
    }
    New-Item -ItemType Directory -Force -Path $Dest | Out-Null
    Copy-Item -Path "$Src\*" -Destination $Dest -Recurse -Force
    Write-Host "Installed $Label -> $Dest"
}

Write-Host ""
Write-Host "========================================"
Write-Host "  vidiv Installer"
Write-Host "========================================"
Write-Host ""

if ($DryRun) {
    $ClaudeDir = Join-Path $HOME ".claude"
    Write-Host "[dry-run] target would default to: $ClaudeDir"
} else {
    Write-Host "1) Global  (`$HOME\.claude)"
    Write-Host "2) Project (.\.claude)"
    $targetChoice = Read-Host "Install target [1/2]"
    if ($targetChoice -eq "2") {
        $ClaudeDir = Join-Path (Get-Location) ".claude"
    } else {
        $ClaudeDir = Join-Path $HOME ".claude"
    }
}
Write-Host "Target: $ClaudeDir"
if (-not $DryRun) { New-Item -ItemType Directory -Force -Path $ClaudeDir | Out-Null }
Write-Host ""

function Count-Files($Path) {
    # counts *.md files directly under each immediate subdir of $Path, skipping README.md
    if (-not (Test-Path $Path)) { return 0 }
    (Get-ChildItem -Path $Path -Directory | Get-ChildItem -Filter "*.md" -File | Where-Object { $_.Name -ne "README.md" } | Measure-Object).Count
}

function Count-Dirs($Path) {
    if (-not (Test-Path $Path)) { return 0 }
    (Get-ChildItem -Path $Path -Directory | Where-Object { $_.Name -notlike ".*" } | Measure-Object).Count
}

$AgentCount = Count-Files "$RepoDir\agents"
$AgentCats = Count-Dirs "$RepoDir\agents"
$CommandCount = Count-Files "$RepoDir\commands"
$CatalogCount = (Get-ChildItem -Path "$RepoDir\tools\catalog" -Filter "*.md" -File -ErrorAction SilentlyContinue | Where-Object { $_.Name -ne "README.md" } | Measure-Object).Count
$SkillsCount = Count-Dirs "$RepoDir\skills"

if (Confirm-Action "Install agents ($AgentCount files, $AgentCats categories)?" $true) {
    Copy-Tree "$RepoDir\agents" "$ClaudeDir\agents" "agents"
}

if (Confirm-Action "Install slash commands ($CommandCount files)?" $true) {
    Copy-Tree "$RepoDir\commands" "$ClaudeDir\commands" "commands"
}

if (Confirm-Action "Install catalog search commands (/catalog:*, $CatalogCount files)?" $true) {
    Copy-Tree "$RepoDir\tools\catalog" "$ClaudeDir\commands\catalog" "catalog commands"
}

if (Confirm-Action "Install skills ($SkillsCount folders)?" $true) {
    Copy-Tree "$RepoDir\skills" "$ClaudeDir\skills" "skills"
}

if (Confirm-Action "Install hooks?" $true) {
    $hooksJson = "$RepoDir\hooks\hooks.json"
    if (Test-Path $hooksJson) {
        if ($DryRun) {
            Write-Host "[dry-run] would install hooks -> $ClaudeDir\hooks\scripts\ and merge into $ClaudeDir\settings.json"
        } else {
            New-Item -ItemType Directory -Force -Path "$ClaudeDir\hooks\scripts" | Out-Null
            Copy-Item -Path "$RepoDir\hooks\scripts\*" -Destination "$ClaudeDir\hooks\scripts" -Recurse -Force

            # Claude Code doesn't read a standalone hooks.json for non-plugin
            # installs -- hooks must live under the "hooks" key in
            # settings.json. ${CLAUDE_PLUGIN_ROOT} (used in the source
            # hooks.json) only resolves inside an installed plugin, so
            # substitute the real scripts path for this install mode.
            if ($targetChoice -eq "2") {
                $scriptsDirValue = "`${CLAUDE_PROJECT_DIR}/.claude/hooks/scripts"
            } else {
                $scriptsDirValue = "$ClaudeDir\hooks\scripts".Replace("\", "/")
            }
            python "$RepoDir\scripts\install_hooks.py" $hooksJson $scriptsDirValue "$ClaudeDir\settings.json"
        }
    }
}

if (Confirm-Action "Install rules?" $true) {
    Copy-Tree "$RepoDir\rules" "$ClaudeDir\rules" "rules"
}

if (Confirm-Action "Install CLAUDE.md templates?" $true) {
    Copy-Tree "$RepoDir\templates" "$ClaudeDir\templates" "templates"
}

if (Confirm-Action "Install context/mode files?" $false) {
    Copy-Tree "$RepoDir\contexts" "$ClaudeDir\contexts" "contexts"
}

if (Confirm-Action "Copy MCP config reference (recommended.json)?" $false) {
    $mcpSrc = "$RepoDir\mcp-configs\recommended.json"
    if ($DryRun) {
        Write-Host "[dry-run] would copy recommended.json -> $ClaudeDir\mcp-configs\"
    } else {
        New-Item -ItemType Directory -Force -Path "$ClaudeDir\mcp-configs" | Out-Null
        Copy-Item $mcpSrc "$ClaudeDir\mcp-configs\recommended.json" -Force
        Write-Host "Copied recommended.json -> $ClaudeDir\mcp-configs\"
        Write-Host "Fill in credentials and merge the servers you need into your .mcp.json."
    }
}

Write-Host ""
Write-Host "========================================"
if ($DryRun) {
    Write-Host "  Dry run complete. Nothing was copied."
} else {
    Write-Host "  Done. Installed to: $ClaudeDir"
}
Write-Host "========================================"
