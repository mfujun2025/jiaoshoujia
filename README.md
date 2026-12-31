# 脚手架.cn

盘扣式脚手架销售与施工方案资讯站。纯静态站点，Python 构建，GitHub Pages 托管。

线上地址：<https://xn--kpuo4jd6z.cn/>

> **2026-12 更新**：站点按 `https://www.jslqpk.com/`（江苏联强钢构）完成整站复刻，
> **原站线上内容已整体搬入**：栏目结构、导航树、产品线、工程案例、8 篇资讯文章与全部配图，
> 原站文章沿用原地址（`/news/dynamics/66.html`、`/news/industry/10.html`、`/case/60.html`）。
> 同时把本仓库原有 76 篇脚手架施工方案文章**统一收在新闻中心 → 行业新闻**，
> 旧地址 `/news/<slug>/` 保留重定向存根，外链不断。详见 `复刻说明.md`。
>
> **文章不做分类**：全站只有新闻中心一处成池（80 篇），只按发布时间倒序排列；
> 定位靠标题 / 摘要 / 关键词 / 正文全文检索，以及「全部文章一览」的按月归档索引。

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
│   ├── product.html    产品页（原站产品线：图集 + 清单）
│   ├── about.html      通用图文页
│   ├── standards.html  规范资料库
│   ├── search.html     站内搜索
│   └── sitemap.html    HTML 版站点地图
├── static/
│   ├── skin/css/main.css  复刻版主样式（重写自原站设计语言，不含原站代码）
│   ├── skin/js/clone.js   原生 JS：轮播 / 跑马灯 / 抽屉导航 / 搜索 / 目录
│   ├── skin/images/       站标、轮播图、内页横幅、场景卡、图标
│   ├── images/            文章配图（封面 + 缩略图）
│   ├── original/          原站抓取的主视觉、轮播标题图、4 张内页横幅与栏目配图（18 张）
│   └── standards/         规范标准资料库的可下载文件（PDF / XLSX）
├── original_data/      原站抓取结果（pages.json / news.json / images/）
├── public/             构建产物，直接部署这一层
├── site.json           站点级配置（站名、描述、导航树、页脚菜单）
├── categories.json     五个技术专题的定义
├── standards.json      规范标准资料库的数据（分组、文号、来源、格式说明）
├── build.py            构建脚本：content/ + *.json + original_data/ → public/
├── check.py            产物自检：内链、占位符、路由、索引一致性、原站内容归位
├── deploy.py           发布脚本：走 GitHub REST API 增量推送（本地算 blob SHA 比对，只传变更文件）
├── shot-online.mjs     线上批量截图 + 控制台错误统计（node shot-online.mjs <基址> <输出目录>）
├── fetch_original.py   抓取原站线上内容（列表 / 详情 / 图集 / 配图，带缓存）
├── process_original.py 原站内容后处理（图片本地化、外链站内化、结构化字段）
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
python check.py     # 自检（内链 / 占位符 / 路由 / 索引 / 资料库 / 原站内容归位）
python -m http.server 8792 --directory public   # 本地预览
```

> 本地预览固定用 **8792** 端口。8791 上可能有其他遗留服务进程会把请求接走，导致目录式 URL 全部 404。

素材缺失或需要重做时：

```bash
python gen_assets.py && python gen_icons.py && python gen_extra_assets.py
```

### 重新抓取原站内容

原站内容已固化在 `original_data/`，一般不需要重抓。需要更新时：

```bash
python fetch_original.py     # 抓列表 / 详情 / 图集 / 配图（带本地缓存，失败自动重试）
python process_original.py   # 图片本地化、外链站内化、结构化字段
python build.py && python check.py
```

抓取脚本对代理 502 做了退避重试，`original_data/_cache/` 保留原始 HTML 缓存，重跑不会重复下载。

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

站点结构对齐原站 www.jslqpk.com 的信息架构，内容为「原站整体搬入 + 本站 76 篇技术文章」。

| 路径 | 内容 |
|---|---|
| `/` | 首页：轮播（原站主视觉）、产品跑马灯（原站 5 个产品）、新闻中心（原站资讯）、产品使用领域、企业介绍 |
| `/about/` | 关于我们汇总页 |
| `/about/profile/` | **原站企业简介原文**（含正文配图）+ 本站定位说明 |
| `/about/honor/` `/about/vod/` `/about/factory/` | 原站对应栏目（原站为「暂无新增信息」）+ 本站收录说明 / 更新记录 / 站点全景 |
| `/products/` | 产品展示：原站 4 条产品线 + 本站 5 个技术专题入口 |
| `/products/pankou/` | **原站盘扣48系列**（产品实拍图） |
| `/products/pankou60/` | **原站盘扣60系列**（产品实拍图） |
| `/products/peitao/` | **原站配套产品**（产品实拍图） |
| `/products/peijian/` | **原站盘扣附件**（13 项配件实拍图） |
| `/case/` | 工程案例：原站 3 个案例 + 本站事故复盘收录标准 |
| `/case/58.html` `59.html` `60.html` | **原站案例详情页**（沿用原站地址） |
| `/news/` | **新闻中心**：全站唯一文章库，含 80 篇按月一览 |
| `/news/dynamics/` | 公司动态：原站 4 篇公司动态 + 本站更新动作 |
| `/news/industry/` | **行业新闻**：本站 76 篇 + 原站 4 篇，按发布时间倒序，共 7 页 |
| `/news/industry/<slug>/` | 本站文章详情页（76 篇） |
| `/news/industry/{10,11,12,62}.html` | **原站行业新闻详情页**（沿用原站地址） |
| `/news/dynamics/{63,64,65,66}.html` | **原站公司动态详情页**（沿用原站地址） |
| `/topics/` | 技术专题：五个主题说明页（不挂文章列表） |
| `/topics/{rule,scheme,type,safe,case}/` | 规范与政策 / 专项方案 / 架体类型 / 安全与验收 / 事故案例 |
| `/feedback/` | 客户反馈：原站表单字段 + 本站提交入口 |
| `/contact/` | 联系我们：孟先生 / 17652523536 / 548827878@qq.com / 脚手架.cn + 微信二维码 |
| `/standards/` | 规范标准资料库（可下载原文） |
| `/search/` | 站内搜索 |
| `/sitemap/` | HTML 版站点地图 |
| `/original/` | 原站抓取的 69 张图片（正文配图、产品图、案例图、主视觉，全部本地化，无外站热链） |

### 不做分类

全站 80 篇文章只在新闻中心成池，**不按内容分类**：

- 技术专题页是**阅读地图**（讲清该主题回答什么问题、依据哪些文件），不放文章列表；
- 产品展示下的 4 条产品线是原站的**产品线**（不是文章分类），只放产品图与说明；
- 文章排序只按发布时间，列表页顶部的筛选条是**按月归档**（时间维度），不是内容分类；
- 需要定位具体内容时用站内搜索，检索范围是标题、摘要、关键词与正文全文；
- 「新闻中心 → 全部文章一览」按月折叠列出全部 80 篇的标题与日期，一页看全。

## 新增一篇文章

1. 在 `content/` 下新建 `<slug>.md`
2. 按下面的 front matter 格式填写头部
3. 运行 `python build.py`

```markdown
---
title: 文章标题
slug: english-slug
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

文章**不需要写分类**：全站只有新闻中心一处成池，新文章自动进入 `/news/industry/`（含分页）、
`/news/` 的按月一览、`/sitemap.xml`、站内搜索索引与 HTML 站点地图，不需要改动任何模板。
front matter 里原有的 `category` 字段会被忽略（保留只为兼容旧文件）。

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
