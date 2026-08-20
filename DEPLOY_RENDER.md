# 部署到 Render（公网长期访问）

本站点已改造为 **Render 就绪**：端口从环境变量 `PORT` 读取，数据库路径可用 `DREAM_DB_PATH` 指向持久盘。Render 是支持 Python + SQLite 的 PaaS，免费档即可拿到固定公网地址。

> 为什么不用 CloudStudio 一键部署？CloudStudio 部署只支持「纯前端静态站点」，不支持后端 API / 数据库 / 运行时依赖；本站是 Python 后端，不在其支持范围。

---

## 一、前置准备（你来做）

1. 注册 [GitHub](https://github.com) 账号（代码要放到 Git 仓库，Render 从仓库拉取）。
2. 注册 [Render](https://render.com) 账号，并用同一 GitHub 授权登录。
3. 把 `dream-ai-os/` 目录推送到一个 GitHub 仓库（公开或私有均可）。
   - 本机已为该目录初始化好可提交的代码；在你本机执行：
     ```bash
     cd dream-ai-os
     git init            # 若尚未初始化
     git add .
     git commit -m "dream-ai-os submission site"
     # 然后在 GitHub 网页新建一个仓库（如 dream-ai-os-submit），拿到地址后：
     git remote add origin https://github.com/<你的用户名>/dream-ai-os-submit.git
     git branch -M main
     git push -u origin main
     ```

## 二、在 Render 上一键部署

**方式 A：Blueprint（推荐，最省事）**
1. Render 控制台 → **New → Blueprint**。
2. 连接你的 GitHub，选中 `dream-ai-os-submit` 仓库。
3. Render 自动读取仓库里的 `render.yaml`，显示 `dream-ai-os-submit` 这个 Web Service。
4. 点 **Apply**，等构建完成（约 1–2 分钟）。
5. 完成后 Render 分配一个 `https://dream-ai-os-submit.onrender.com` 的公网地址。

**方式 B：手动建 Web Service**
1. Render 控制台 → **New → Web Service** → 连接仓库。
2. 配置：
   - Runtime: `Python 3`
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `python submission_site.py`
   - Plan: `Free`
3. 高级设置里把 **Health Check Path** 设为 `/api/list`。
4. 创建，等待部署。

## 三、访问与验证

- 投稿首页：`https://<你的域名>.onrender.com/`
- 投稿看板：`https://<你的域名>.onrender.com/admin`
- 别人现在就能从这个公网地址投稿，数据进 `dream_os.db`，看板每 8 秒自动刷新。

## 四、SQLite 持久化（重要）

Render 免费档的磁盘是 **临时（ephemeral）** 的：每次部署或休眠唤醒后，写在容器内的 `dream_os.db` 会**重置丢失**。两种解法：

**方案 1（推荐，付费但便宜）：挂载 Render Disk**
1. 在 Render 服务页 → **Disks** → 新建一个 Disk（如 1 GB，约 $0.15/月），挂载到 `/data`。
2. 在环境变量里加：`DREAM_DB_PATH = /data/dream_os.db`（代码已支持）。
3. 重新部署。此后投稿持久保存在磁盘，重启不丢。

**方案 2（演示用，接受丢数据）：什么都不做**
- 仅用于临时演示；正式收稿前建议上方案 1，或改用 Postgres（见下）。

**方案 3（长期最稳）：改用 Postgres**
- Render 提供免费 Postgres 实例；需把 `db/init_db.py` 与 `submission_site.py` 的 `sqlite3` 换成 `psycopg2` + SQLAlchemy，工作量中等。需要我改造可再说。

## 五、自定义域名（可选）

Render 免费档支持绑定自己的域名（需你购买域名并在 DNS 加 CNAME 到 Render 提供的值）。在服务页 **Settings → Custom Domains** 配置，Render 自动签发免费 HTTPS 证书。

## 六、停止 / 下线

Render 控制台服务页 → **Delete** 即停止并释放（数据若没挂 Disk 会一并消失）。免费档长期无流量会休眠，不产生费用，但首次唤醒有延迟。
