# 脚手架.cn

脚手架施工方案资讯站。纯静态站点，Python 构建，GitHub Pages 托管。

线上地址：<https://xn--kpuo4jd6z.cn/>

> **2026-12 更新**：站点按 `https://www.jslqpk.com/`（江苏联强钢构）的版式与信息架构完成了一轮整站复刻。
> 原有 72 篇脚手架施工方案文章整体迁入「**新闻中心 → 行业新闻**」，规范地址由 `/news/<slug>/`
> 改为 `/news/industry/<slug>/`；旧地址保留重定向存根，外链不断。详见 `复刻说明.md`。

## 目录结构

```
jiaoshoujia/
├── content/            文章源文件（Markdown + front matter）
│   └── pages/          静态页面正文（关于 / 联系 / 反馈 / 栏目引言），不进入资讯流
├── templates/          HTML 模板
│   ├── layout.html     外壳：浮层导航 + 内容槽 + 深色多栏页脚
│   ├── home.html       首页：轮播 / 跑马灯 / 新闻面板 / 内容板块 / 关于
│   ├── inner.html      内页外壳：横幅 + 面包屑 + 左栏目 + 右正文
│   ├── list.html       资讯列表（原站 NewsList 结构）
│   ├── detail.html     文章详情（原站 Titleinfo + SinglePage 结构）
│   ├── about.html      通用图文页
│   ├── standards.html  规范资料库
│   ├── search.html     站内搜索
│   └── sitemap.html    HTML 版站点地图
├── static/
│   ├── skin/css/main.css  复刻版主样式（重写自原站设计语言，不含原站代码）
│   ├── skin/js/clone.js   原生 JS：轮播 / 跑马灯 / 抽屉导航 / 搜索 / 目录
│   ├── skin/images/       站标、轮播图、内页横幅、场景卡、图标
│   ├── images/            文章配图（封面 + 缩略图）
│   └── standards/         规范标准资料库的可下载文件（PDF / XLSX）
├── public/             构建产物，直接部署这一层
├── site.json           站点级配置（站名、描述、导航树、页脚菜单）
├── categories.json     五个内容板块的定义
├── standards.json      规范标准资料库的数据（分组、文号、来源、格式说明）
├── build.py            构建脚本：content/ + *.json → public/
├── check.py            产物自检：内链、占位符、路由、索引一致性、资料库完整性
├── deploy.py           发布脚本：走 GitHub REST API 推送
├── gen_assets.py       生成站标、轮播图、底图、内页横幅
├── gen_icons.py        生成 UI 图标与业务场景卡
├── gen_extra_assets.py 补齐业务卡与关于区配图
├── README.md           本文件
├── 复刻说明.md          复刻范围、差异取舍与验收记录
└── 部署说明.md          完整维护手册
```

## 本地构建

依赖 Python 3，需要 `markdown` 包与 Pillow（仅生成素材时需要）。

```bash
python build.py     # 生成 public/
python check.py     # 自检（内链 / 占位符 / 路由 / 索引 / 资料库）
python -m http.server 8792 --directory public   # 本地预览
```

> 本地预览固定用 **8792** 端口。8791 上可能有其他遗留服务进程会把请求接走，导致目录式 URL 全部 404。

素材缺失或需要重做时：

```bash
python gen_assets.py && python gen_icons.py && python gen_extra_assets.py
```

## 发布上线

```bash
python build.py
python check.py
python deploy.py --source
```

- 站点产物（`public/`）→ `gh-pages` 分支
- 源码（`content/` `templates/` `static/` 及构建脚本）→ `main` 分支

发布脚本走 GitHub Git Data API，不用 `git push`。本机装了网络加速工具（Watt Toolkit），`git push` 的网络子进程会被 SIGTERM 中断，直传 API 效果等同且不依赖本地 git 状态。

凭据从 `~/.git-credentials` 读取，不写死在脚本里。

## 站点结构

| 路径 | 内容 |
|---|---|
| `/` | 首页：轮播、规范与方案跑马灯、新闻中心、内容板块、关于 |
| `/about/` | 关于我们（本站简介 / 收录与荣誉 / 更新记录 / 站点全景） |
| `/products/` | 产品展示：五个内容板块入口 |
| `/products/{rule,scheme,type,safe,case}/` | 规范与政策 / 专项方案 / 架体类型 / 安全与验收 / 事故案例 |
| `/case/` | 工程案例：事故与处置案例的卡片网格 |
| `/news/` | 新闻中心 |
| `/news/dynamics/` | 公司动态：站点自身的更新动作 |
| `/news/industry/` | **行业新闻：全部 72 篇脚手架施工方案专题文章** |
| `/news/industry/<slug>/` | 文章详情页 |
| `/feedback/` | 客户反馈（读者反馈处理路径） |
| `/contact/` | 联系我们 |
| `/standards/` | 规范标准资料库（可下载原文） |
| `/search/` | 站内搜索 |
| `/sitemap/` | HTML 版站点地图 |

## 新增一篇文章

1. 在 `content/` 下新建 `<slug>.md`
2. 按下面的 front matter 格式填写头部
3. 运行 `python build.py`

```markdown
---
title: 文章标题
slug: english-slug
category: rule
date: 2026-09-15
desc: 一句话摘要，用于列表卡片与搜索结果
keywords: 关键词一, 关键词二, 关键词三
author: 脚手架.cn 编辑部
cover: xxx-cover.jpg        # 可选，文章页封面图；不写则文章页不显示封面
thumb: xxx-thumb.jpg        # 可选，卡片缩略图；不写则回退用 cover
cover_alt: 图片内容的文字描述（无障碍与 SEO 用）
cover_caption: 图注（可选）
featured: false             # 可选
---

正文……
```

`category` 取值见 `categories.json`：`rule`（规范与政策）、`scheme`（专项方案）、`type`（架体类型）、`safe`（安全与验收）、`case`（事故案例）。

新文章会自动进入 `/news/industry/`（含分页）、`/sitemap.xml`、站内搜索索引与 HTML 站点地图，不需要改动任何模板。

**配图**：图片放 `static/images/`，构建时随 `static/` 平铺复制到 `public/images/`，文件名一律用 ASCII。
建议一张文章配两个尺寸——封面 1536×864（16:9，文章页用）和缩略图 480×270（卡片用，省带宽）。
**没有 `cover` 字段的文章，文章页和卡片都维持无图版式**，不会破版，所以配图是可选增强、不是必填。

## 内容红线

站内涉及规范编号与数值的内容，发布前必须核实：

1. 规范编号与版本号必须准确，注明现行版本与实施日期
2. 关键数值（搭设高度、分项系数、构造尺寸）必须有明确出处
3. 不编造案例，不虚构统计数据

站内目前多处引用 **GB 55023-2022《施工脚手架通用规范》**（2022-10-01 起全文强制）。该规范已废止 GB 51210、JGJ 130 等一批老规范的强制性条文，引用老规范时必须说明其现行效力。

## 部署状态

- 仓库：`mfujun2025/jiaoshoujia`（public）
- 托管分支：`gh-pages`（源码在 `main`）
- 自定义域名：`xn--kpuo4jd6z.cn`（punycode 形式）
- 链路：访客 → Cloudflare → GitHub Pages
- 站点地图：`/sitemap/`（HTML 版）、`/sitemap.xml`（搜索引擎版）

> `CNAME` 与 `.nojekyll` 由 `build.py` 生成。`deploy.py` 推送 `gh-pages` 是覆盖式的，会清掉分支上 GitHub 自动写入的 `CNAME`，所以这两个文件必须随构建产出，不能依赖后台生成。
