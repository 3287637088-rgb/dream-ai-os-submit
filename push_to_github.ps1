# ============================================================
# Dream AI OS - push to GitHub (run in YOUR desktop PowerShell)
# 在你的桌面 PowerShell 中运行本脚本，会弹出 GitHub 登录窗口，
# 登录一次即可完成推送。不要在这个 WorkBuddy 会话里运行。
# ============================================================
$ErrorActionPreference = "Stop"

Set-Location "C:\Users\Administrator\WorkBuddy\2026-08-19-00-39-50\dream-ai-os"

Write-Host "==> 配置远程仓库..." -ForegroundColor Cyan
git remote remove origin 2>$null
git remote add origin https://github.com/3287637088-rgb/dream-ai-os-submit.git

Write-Host "==> 确保分支名为 main ..." -ForegroundColor Cyan
git branch -M main

Write-Host "==> 推送中（若弹出 GitHub 登录窗口请登录）..." -ForegroundColor Cyan
git push -u origin main

if ($LASTEXITCODE -eq 0) {
    Write-Host ""
    Write-Host "[OK] 推送完成！" -ForegroundColor Green
    Write-Host "下一步：打开 https://render.com -> New -> Blueprint -> 选择 dream-ai-os-submit 仓库 -> Apply"
} else {
    Write-Host ""
    Write-Host "[FAIL] 推送失败，请查看上方错误信息。" -ForegroundColor Red
}
