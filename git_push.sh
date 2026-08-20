#!/usr/bin/env bash
# ============================================================
# 一键推送到 GitHub（供 Windows Git Bash / macOS / Linux 使用）
# 用法：
#   1) 先在 GitHub 网页新建仓库（如 dream-ai-os-submit，公开/私有均可，不要勾选初始化 README）
#   2) 在本目录运行：  bash git_push.sh
#   3) 粘贴仓库地址（如 https://github.com/你的用户名/dream-ai-os-submit.git），回车
#   4) 首次推送会弹出 GitHub 登录窗口，登录一次即可记住
# ============================================================
set -e
cd "$(dirname "$0")"

echo ""
echo "========================================"
echo " Dream AI OS - 推送到 GitHub"
echo "========================================"
echo "请输入 GitHub 仓库地址（示例："
echo "  https://github.com/你的用户名/dream-ai-os-submit.git"
echo "）："
read -r REPO

if [ -z "$REPO" ]; then
  echo "❌ 仓库地址不能为空"
  exit 1
fi

git remote remove origin 2>/dev/null || true
git remote add origin "$REPO"
git branch -M main
git push -u origin main

echo ""
echo "✅ 推送完成！"
echo "下一步：登录 https://render.com → New → Blueprint → 选择该仓库 → Apply"
