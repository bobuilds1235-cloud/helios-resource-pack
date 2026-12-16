<#
.SYNOPSIS
Publishes the Helios resource pack and points the Minecraft server at it.

.DESCRIPTION
  publish.ps1                    Sync this folder's sources to GitHub (no git
                                 needed), wait for the CI build to release the
                                 pack, then update the server's release file.
  publish.ps1 -Rollback pack-7   Point the server at an older release. Nothing
                                 is ever deleted, so every release stays
                                 available for rollback.
  publish.ps1 -List              List the releases.

The server is updated by writing helios_pack_release.sk (release tag, URL,
SHA-1) into the Skript scripts folder, which the owner's file sync uploads.
Then run /sk reload helios_pack_release in game: online players get the new
pack at once, everyone else on join.

Settings live in tools/publish.local.json, which is git-ignored and never
uploaded:
  { "repo": "<owner>/helios-resource-pack", "scriptsDir": "<synced scripts folder>" }
#>
param([string]$Rollback, [switch]$List, [int]$TimeoutSec = 600)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$cfg = Get-Content (Join-Path $PSScriptRoot 'publish.local.json') -Raw | ConvertFrom-Json
$repo = $cfg.repo
$gh = (Get-Command gh -ErrorAction SilentlyContinue).Source
if (-not $gh) { $gh = 'C:\Program Files\GitHub CLI\gh.exe' }
$tmp = Join-Path ([IO.Path]::GetTempPath()) ('helios-pack-' + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory $tmp | Out-Null

function Invoke-Api([string]$Method, [string]$Path, $Body) {
    $a = @('api', '-X', $Method, $Path)
    if ($null -ne $Body) {
        $f = Join-Path $tmp 'body.json'
        [IO.File]::WriteAllText($f, ($Body | ConvertTo-Json -Depth 10 -Compress), (New-Object Text.UTF8Encoding($false)))
        $a += @('--input', $f)
    }
    $out = & $gh @a
    if ($LASTEXITCODE -ne 0) { throw "gh api $Method $Path failed" }
    if ($out) { return ($out -join "`n") | ConvertFrom-Json }
}

function Get-BlobSha([byte[]]$Bytes) {
    $head = [Text.Encoding]::ASCII.GetBytes("blob $($Bytes.Length)`0")
    $sha = [Security.Cryptography.SHA1]::Create()
    return -join ($sha.ComputeHash([byte[]]($head + $Bytes)) | ForEach-Object { $_.ToString('x2') })
}

# Only these kinds of files are ever published; anything that looks like a
# secret aborts the publish.
function Get-SourceFiles {
    $keep = '\.(py|md|yml|yaml|ps1|txt)$|^\.gitignore$|^LICENSE$'
    Get-ChildItem $root -Recurse -File -Force | Where-Object {
        $rel = $_.FullName.Substring($root.Length + 1).Replace('\', '/')
        $rel -notmatch '^(dist|\.git)/|__pycache__|publish\.local\.json$' -and ($_.Name -match $keep -or
            # vendored pack assets (models and textures a module copies in as-is)
            $rel -match '^helios_models/[^/]+_assets/.+\.(json|png)$')
    } | ForEach-Object {
        $rel = $_.FullName.Substring($root.Length + 1).Replace('\', '/')
        $bytes = [IO.File]::ReadAllBytes($_.FullName)
        $text = [Text.Encoding]::UTF8.GetString($bytes)
        $secret = '(gh[opsu]_[A-Za-z0-9]{20,}|github' + '_pat_[A-Za-z0-9_]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY|rcon\.password|password\s*[:=]\s*\S{4,})'
        if ($text -match $secret) {
            throw "refusing to publish ${rel}: it looks like it contains a secret"
        }
        [pscustomobject]@{ Path = $rel; Bytes = $bytes; Sha = (Get-BlobSha $bytes) }
    }
}

function Sync-Sources {
    $ref = Invoke-Api GET "repos/$repo/git/ref/heads/main"
    $head = $ref.object.sha
    $commit = Invoke-Api GET "repos/$repo/git/commits/$head"
    $remote = @{}
    (Invoke-Api GET "repos/$repo/git/trees/$($commit.tree.sha)?recursive=1").tree |
        Where-Object { $_.type -eq 'blob' } | ForEach-Object { $remote[$_.path] = $_.sha }
    $files = @(Get-SourceFiles)
    $changed = @($files | Where-Object { $remote[$_.Path] -ne $_.Sha })
    $removed = @($remote.Keys | Where-Object { $p = $_; -not ($files | Where-Object { $_.Path -eq $p }) })
    if ($changed.Count -eq 0 -and $removed.Count -eq 0) {
        Write-Host 'GitHub already has these sources.'
        return @{ Commit = $head; PackChanged = $false }
    }
    $tree = @()
    foreach ($f in $files) {
        if ($remote[$f.Path] -ne $f.Sha) {
            $b = Invoke-Api POST "repos/$repo/git/blobs" @{ content = [Convert]::ToBase64String($f.Bytes); encoding = 'base64' }
            if ($b.sha -ne $f.Sha) { throw "blob hash mismatch for $($f.Path)" }
            Write-Host "  upload $($f.Path)"
        }
        $tree += @{ path = $f.Path; mode = '100644'; type = 'blob'; sha = $f.Sha }
    }
    foreach ($r in $removed) { Write-Host "  delete $r" }
    $t = Invoke-Api POST "repos/$repo/git/trees" @{ tree = $tree }
    $names = (@($changed | ForEach-Object { $_.Path }) + $removed) -join ', '
    $c = Invoke-Api POST "repos/$repo/git/commits" @{ message = "Update $names"; tree = $t.sha; parents = @($head) }
    Invoke-Api PATCH "repos/$repo/git/refs/heads/main" @{ sha = $c.sha } | Out-Null
    $packPaths = '^(build\.py|helios_models/|\.github/workflows/)'
    $packChanged = [bool](@($changed | Where-Object { $_.Path -match $packPaths }).Count + @($removed | Where-Object { $_ -match $packPaths }).Count)
    Write-Host "Pushed commit $($c.sha.Substring(0, 7))"
    return @{ Commit = $c.sha; PackChanged = $packChanged }
}

function Wait-Build([string]$Commit) {
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    Write-Host 'Waiting for the GitHub Actions build...'
    while ((Get-Date) -lt $deadline) {
        $runs = (& $gh run list -R $repo --commit $Commit --json status,conclusion,databaseId) | ConvertFrom-Json
        $run = @($runs)[0]
        if ($run -and $run.status -eq 'completed') {
            if ($run.conclusion -ne 'success') { throw "build failed: gh run view $($run.databaseId) -R $repo --log" }
            return
        }
        Start-Sleep -Seconds 10
    }
    throw 'timed out waiting for the build'
}

function Set-ServerRelease([string]$Tag) {
    $rel = (& $gh release view $Tag -R $repo --json tagName,body,assets) | ConvertFrom-Json
    if (-not $rel) { throw "no release $Tag" }
    & $gh release download $Rel.tagName -R $repo -p 'helios_pack.zip' -D $tmp --clobber
    if ($LASTEXITCODE -ne 0) { throw 'download failed' }
    $sha1 = (Get-FileHash (Join-Path $tmp 'helios_pack.zip') -Algorithm SHA1).Hash.ToLower()
    if ($rel.body -notmatch "sha1: $sha1") { throw "release $Tag notes do not match its zip (sha1 $sha1)" }
    $url = "https://github.com/$repo/releases/download/$($rel.tagName)/helios_pack.zip"
    $stamp = (Get-Date).ToString('yyyy-MM-dd HH:mm')
    $sk = @"
# GENERATED by helios-resource-pack tools/publish.ps1 ($stamp). Do not edit.
# Roll back with: tools/publish.ps1 -Rollback <older tag>   (see -List)

function heliosPackRelease() :: texts:
    return "$($rel.tagName)", "$url" and "$sha1"

on load:
    heliosPackApply()
"@
    $dest = Join-Path $cfg.scriptsDir 'helios_pack_release.sk'
    [IO.File]::WriteAllText($dest, ($sk -replace "`r`n", "`n") + "`n", (New-Object Text.UTF8Encoding($false)))
    Write-Host "Server now points at $($rel.tagName)"
    Write-Host "  $url"
    Write-Host "  sha1 $sha1"
    Write-Host 'In game: /sk reload helios_pack_release'
}

try {
    if ($List) {
        & $gh release list -R $repo --limit 100
    } elseif ($Rollback) {
        Set-ServerRelease $Rollback
    } else {
        Push-Location $root
        try { py -3 build.py; if ($LASTEXITCODE -ne 0) { throw 'local build failed' } } finally { Pop-Location }
        $s = Sync-Sources
        if ($s.PackChanged) { Wait-Build $s.Commit }
        $latest = (& $gh release view -R $repo --json tagName | ConvertFrom-Json).tagName
        Set-ServerRelease $latest
    }
} finally {
    Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
}
