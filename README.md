# CB Radar · 可转债每日自动投研情报站

一套支持 **0 成本 GitHub 云端自动托管**（不用开电脑、不用买云服务器、手机随时访问）以及 **Docker 云服务器自建** 的双模式可转债每日情报系统。

---

## 核心功能（5 大投研模块 + 多渠道推送）

1. **个人关注池监控**：支持 `B≤` / `B<`、`q<0%` / `q<X%`、日涨跌幅及定性观察条件；云端版直接编辑根目录 [watchlist.md](watchlist.md)（手机 GitHub App / 网页即可修改，提交后自动更新网站）。
2. **每日 A 股热点分析 & 自动匹配可转债**：抓取当日 A 股领涨概念板块，精准匹配成分股对应的存续可转债，按波段弹性适配度排序。
3. **全市场温度 & 分层选券**：按集思录口径计算市场温度、折价（`q<0%`）数量与债券市值换手率；分列「波段弹性进攻池」（剔除银行债与临期债）、「强债底防守池」、「折价榜」、「活跃双低榜」与全市场即时筛选。
4. **强赎与下修条款预警 & 日历**：重点标出「杀溢价风险」与「转股抛压（剩余规模/流通市值）」，区分下修阶段与不下修承诺期，并将最后交易日/转股日/到期日作日历备忘。
5. **正股大涨（>5%）异动归因**：韭研公社当日异动解析优先 → 东财正式公告 → 当日热点联动 → 待核实，均附真实原文链接。
6. **每日自动推送**：每个交易日 15:20 自动推送日报到个人微信（PushPlus / Server酱）、飞书、企业微信、钉钉或邮件。

---

## 方式一：0 成本云端定时版上线步骤（推荐，无需云服务器）

> 全程约 5 分钟，完成后手机和电脑随时打开网址就能看，每个交易日 15:20 自动更新并推送。

### 第 1 步：把项目上传到 GitHub

1. 登录 [GitHub](https://github.com) 新建一个仓库（例如命名为 `cb-radar`）：
   - **选 Public（公开仓库）**：可直接免费开启 **GitHub Pages**（注意：你的集思录 Cookie 和推送密钥都存在 GitHub Secrets 里，**完全保密不会公开**）。
   - **选 Private（私有仓库，连个人关注池也完全保密）**：免费用 **Cloudflare Pages** 绑定该私有仓库托管网页（见第 4 步）。
2. 在本机 Mac 终端执行以下命令推送代码（将 `<你的GitHub用户名>` 替换成你的实际用户名）：

```bash
cd /Users/abner/.gemini/antigravity/scratch/cb-radar
git init -b main
git add .
git commit -m "init: CB Radar 可转债每日投研站"
git remote add origin https://github.com/<你的GitHub用户名>/cb-radar.git
git push -u origin main
```

### 第 2 步：导入你的个人关注池

把你本地 `可转债个人关注规则.md` 里的有效表格直接粘贴替换到仓库的 `watchlist.md` 中并保存提交。以后在手机上用 GitHub 网页/App 随时修改这个文件，提交后约 1 分钟网站会自动同步。

### 第 3 步：配置密钥（Cookie 与微信/飞书推送，可选但推荐）

进入 GitHub 仓库 → **Settings → Secrets and variables → Actions → New repository secret**，按需添加：

| Secret 名称 | 说明 |
|---|---|
| `JISILU_COOKIE` | 集思录 Cookie（推荐，获取全市场完整强赎/下修/纯债价值；不填自动以东财补齐） |
| `NOTIFY_PUSHPLUS_TOKEN` | PushPlus Token（[pushplus.plus](https://www.pushplus.plus) 获取，免费推送到个人微信） |
| `NOTIFY_SERVERCHAN_KEY` | Server酱 SendKey（[sct.ftqq.com](https://sct.ftqq.com) 获取，推送到个人微信） |
| `NOTIFY_FEISHU_WEBHOOK` | 飞书机器人 Webhook |
| `NOTIFY_WECOM_WEBHOOK` | 企业微信机器人 Webhook |
| `NOTIFY_DINGTALK_WEBHOOK` | 钉钉机器人 Webhook |
| `NOTIFY_SMTP_HOST` / `PORT` / `USER` / `PASS` / `TO` | SMTP 邮件推送（可选） |

### 第 4 步：开启免费网站托管并首次运行

- **如果是公开仓库（用 GitHub Pages，最简单）**：
  1. 进入仓库 **Settings → Pages**，将 **Build and deployment → Source** 改为 **`GitHub Actions`**。
  2. 进入仓库 **Actions** → 点左侧 **「每日可转债采集与自动发布」** → 点击右侧 **`Run workflow`** 立即运行一次。
  3. 等约 1~2 分钟跑完后，直接访问：`https://<你的GitHub用户名>.github.io/cb-radar/`（手机也可添加到主屏幕像 App 一样打开！）。

- **如果是私有仓库（用 Cloudflare Pages，完全保密 + 国内访问更快）**：
  1. 登录 [Cloudflare Dashboard](https://dash.cloudflare.com) → **Workers & Pages → Create → Pages → Connect to Git**，选择你的私有仓库 `cb-radar`。
  2. 构建配置填写：
     - **Root directory**: `frontend`
     - **Build command**: `npm run build`
     - **Build output directory**: `dist`
     - **Environment variables**：添加 `VITE_STATIC_MODE` = `true`，`VITE_REPO_URL` = `https://github.com/<你的GitHub用户名>/cb-radar`
  3. 之后每次 GitHub Actions 15:20 自动把最新快照提交回仓库时，Cloudflare Pages 会自动秒级重新部署并更新网站！

---

## 方式二：自有云服务器 Docker 一键部署（动态完整版）

如果将来你买了云服务器（或想在本机 Docker 运行），直接执行：

```bash
cd cb-radar
cp .env.example .env
docker compose up -d --build
```

访问 `http://<服务器IP>:8088`，可在网页内直接增删关注池并即时保存至 SQLite。
