$ErrorActionPreference = "Stop"
$OldRepo = "D:\Research\CAPQ-Pareto-V10-TDSC"
$FiRepo  = "D:\Research\CAPQ-Pareto-FutureInternet"
$VfiDir  = Join-Path $FiRepo "09_submission_bundle_future_internet\vfi_reviewer_audit"

$OldBefore = if (Test-Path "$OldRepo\.git") { (git -C $OldRepo status --porcelain | Out-String) } else { "" }

Write-Host "=== [1/3] RUNNING PHASE A (RAW CSV FORENSIC & REANALYSIS) ===" -ForegroundColor Cyan
python (Join-Path $VfiDir "vfi_phase_a_reanalysis.py")

Write-Host "=== [2/3] RUNNING PHASE B (PATCH TEX, COMPILE PDF, RENDER 300DPI, OVERWRITE OVERLEAF ZIP) ===" -ForegroundColor Cyan
python (Join-Path $VfiDir "vfi_phase_b_patch_build_zip.py")

Write-Host "=== [3/3] DIRECT GITHUB REPLACE ON future-internet BRANCH (NO BACKUPS) ===" -ForegroundColor Cyan
Set-Location $FiRepo
$ExFile = Join-Path $FiRepo ".git\info\exclude"
$ExRule = "09_submission_bundle_future_internet/**/png_*300dpi/"
if ((Test-Path $ExFile) -and -not (Select-String -Path $ExFile -Pattern "png_\*300dpi" -Quiet)) {
    Add-Content -Path $ExFile -Value $ExRule
}

git checkout future-internet
git add -A
git status --short
$hasStaged = (git diff --cached --name-only | Out-String).Trim()
if ($hasStaged) {
    git commit -m "CAPQ-Pareto-FutureInternet-v1: V-FI reviewer audit fixes & direct tex replace"
}
git tag -f CAPQ-Pareto-FutureInternet-v1
git push -u origin future-internet
git push -f origin CAPQ-Pareto-FutureInternet-v1

$OldAfter = if (Test-Path "$OldRepo\.git") { (git -C $OldRepo status --porcelain | Out-String) } else { "" }
if ($OldBefore -ne $OldAfter) { throw "Violation: $OldRepo was modified!" }
Write-Host "[ALL COMPLETE] V10-TDSC Zero-Touch 100% | Overleaf ZIP Overwritten | GitHub Replaced!" -ForegroundColor Green
