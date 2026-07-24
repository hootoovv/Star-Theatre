# 星空剧场 Star Theatre

<p align="center">
  <strong>影视资源聚合发现平台</strong><br>
  浏览、搜索、筛选电影、电视剧、综艺、动漫、短剧，一站式获取在线播放、BT下载、网盘资源
</p>

---

## 项目简介

星空剧场（Star Theatre）是一个全栈影视资源聚合平台，包含数据采集、后端服务、前端展示三个核心模块。项目从影视资源站点采集数据，存储到 SQLite 数据库，通过 Go REST API 提供服务，最终以 Vue.js 单页应用呈现给用户。

### 核心特性

- **多频道浏览** — 电影、电视剧、综艺、动漫、短剧五大频道独立展示
- **高级筛选** — 按类型、年份、地区、语言多维度筛选，支持频道专属分类
- **排序功能** — 支持按时间（最新）或评分（豆瓣最高）排序
- **关键词搜索** — 实时搜索影视剧标题
- **详情页** — 展示完整的元数据信息，包括导演、编剧、演员、别名等
- **四源评分** — 豆瓣、IMDB、MyAnimeList、烂番茄四大评分体系
- **资源链接** — BT 磁力下载（按分辨率分类）、在线播放（按平台分类）、网盘资源（按平台分类），均精确到集数级别
- **一键复制** — 磁力链接和网盘链接支持一键复制到剪贴板
- **深色/浅色主题** — 自动检测系统偏好，手动切换，持久化存储
- **响应式设计** — 8→4→3→2 列网格自适应，移动端友好
- **星空动画** — 首页纯 CSS 星空闪烁动效横幅
- **单二进制部署** — 前端嵌入 Go 二进制，一个文件即可运行

---

## 技术栈

| 层级 | 技术 |
|------|------|
| 数据采集 | Python 3、requests、BeautifulSoup4、lxml、SQLite3 |
| 后端服务 | Go 1.22、Gin（HTTP 框架）、GORM（ORM）、glebarez/sqlite（纯 Go SQLite）、gopkg.in/yaml.v3 |
| 前端应用 | Vue 3.5（Composition API + `<script setup>`）、TypeScript 6、Vite 8、Vue Router 4、Pinia 3、Element Plus 2.13、Axios |
| 数据库 | SQLite（WAL 模式） |
| 部署方式 | Go 单二进制 + 嵌入式 Vue.js 静态资源 |

---

## 项目结构

```
startheatre-v1/
├── qwmp4_scraper.py          # Python 数据采集器（5 阶段流水线）
├── clean_movie_episode_status.py  # 电影频道 episode_status 误报清洗工具（独立运维脚本）
├── server/                   # Go 后端服务
│   ├── main.go               # 入口：加载配置、初始化数据库、嵌入前端、启动服务
│   ├── config.yaml           # 服务配置文件
│   ├── config/
│   │   └── config.go         # 配置加载逻辑（服务器/数据库/封面路径）
│   ├── models/
│   │   └── models.go         # GORM 数据模型（20 张表，高度规范化）
│   ├── handlers/
│   │   └── drama.go          # API 处理器（列表/详情/首页）
│   ├── router/
│   │   └── router.go         # 路由注册 + SPA 回退
│   ├── Makefile              # 构建流程（复制前端产物 → 嵌入 → 编译）
│   ├── go.mod / go.sum       # Go 依赖管理
│   └── .gitignore
└── web/                      # Vue.js 前端应用
    ├── index.html            # SPA 入口
    ├── package.json          # 前端依赖（Vue 3.5、Element Plus 2.13 等）
    ├── vite.config.ts        # Vite 配置 + API 代理
    ├── tsconfig*.json        # TypeScript 配置
    └── src/
        ├── main.ts           # 应用启动（Pinia + Router + Element Plus）
        ├── App.vue           # 根组件（Header + RouterView + Footer）
        ├── api/
        │   └── index.ts      # Axios API 客户端 + TypeScript 类型定义
        ├── router/
        │   └── index.ts      # 路由配置（首页/频道/详情 3 条路由）
        ├── stores/
        │   └── theme.ts      # 主题状态管理（深色/浅色切换）
        ├── styles/
        │   └── variables.css  # CSS 自定义属性（完整深浅色主题系统）
        ├── components/
        │   ├── AppHeader.vue  # 顶部导航栏 + 搜索 + 主题切换
        │   ├── AppFooter.vue  # 底部免责声明
        │   └── DramaCard.vue  # 影视卡片组件（封面/评分/元信息）
        └── views/
            ├── Home.vue       # 首页（星空横幅 + 5 频道推荐区）
            ├── Channel.vue    # 频道页（筛选 + 网格 + 分页）
            └── Detail.vue     # 详情页（元数据 + BT/在线/网盘资源）
```

---

## 数据模型

项目采用高度规范化的关系型数据库设计，共 20 张表：

| 类别 | 表名 | 说明 |
|------|------|------|
| 核心表 | `dramas` | 影视主表，包含 22 个字段（标题、年份、集数、评分、刷新时间等） |
| 查找表 | `directors`、`screenwriters`、`actors`、`genres`、`regions`、`languages`、`aliases` | 导演/编剧/演员/类型/地区/语言/别名 |
| 资源表 | `online_urls`、`magnet_urls`、`cloud_drives` | 在线播放/磁力链接/网盘资源 |
| 关联表 | `drama_*`（10 张） | 多对多关系映射 |

每个资源表均包含集数索引字段，支持精确到集级别的资源索引。

---

## API 接口

### 获取影视列表

```
GET /api/dramas
```

| 参数 | 类型 | 说明 |
|------|------|------|
| `channel` | string | 频道类型：电影/电视剧/综艺/动漫/短剧 |
| `genre` | string | 类型筛选 |
| `year` | int | 年份筛选 |
| `region` | string | 地区筛选 |
| `language` | string | 语言筛选 |
| `sort` | string | 排序方式：time（时间）/ rating（评分） |
| `keyword` | string | 关键词搜索 |
| `page` | int | 页码 |
| `page_size` | int | 每页数量（默认 32，最大 100） |

**响应示例：**

```json
{
  "total": 1500,
  "page": 1,
  "page_size": 32,
  "items": [
    {
      "id": 1,
      "channel_type": "电影",
      "title": "示例电影",
      "year": 2024,
      "episode_count": 0,
      "episode_status": "",
      "cover_url": "/images/电影/xxx.jpg",
      "douban_score": 8.5,
      "genres": ["剧情", "科幻"],
      "region": "中国大陆",
      "release_date": "2024-01-01"
    }
  ]
}
```

### 获取影视详情

```
GET /api/dramas/:id
```

返回完整的元数据和所有关联数据，包括导演、编剧、演员、四源评分、在线播放链接、磁力下载链接、网盘资源等。

### 获取首页数据

```
GET /api/home
```

返回 5 个频道各 16 条最新影视数据，用于首页展示。

---

## 数据采集器

`qwmp4_scraper.py` 是一个生产级的数据采集器，采用 5 阶段流水线架构，全面支持增量爬取、增量下载、未完结剧目刷新和增量更新。

### 5 阶段流水线

| 阶段 | 功能 | 增量策略 |
|------|------|----------|
| Phase 1 | 增量收集卡片链接 | 始终从第1页开始爬取，对照 `cards.json` 判断新增卡片，连续3页无新增则提前结束 |
| Phase 1.5 | 未完结剧目刷新 | 识别"近期可能更新"的未完结剧（`update_time` 在窗口内），归档旧 HTML 后重新下载 |
| Phase 2 | 增量下载内容 | 仅下载缺失的详情页 HTML 和封面图片（含 Phase 1.5 归档后腾出的位置），8 线程并发 |
| Phase 3 | 增量解析提取 | 解析新增 HTML 及 Phase 1.5 标记的刷新候选，4 线程并发提取结构化数据 |
| Phase 4 | 增量写入数据库 | 新增剧目插入，已有剧目更新元数据；刷新候选以"全替换"模式重建资源链接，批量提交（200 条/事务） |

### 增量爬取机制

采集器采用智能增量策略，适合定期运行：

1. **增量爬取（Phase 1）**：每次运行都从第1页开始遍历频道页面，将页面上的卡片与 `cards.json` 中的已有卡片对比。如果某页的全部卡片均已存在，计入连续重复计数；连续 3 页全部已存在时，提前结束该频道爬取。这样既能发现新增内容，又避免不必要的全量爬取。

2. **未完结剧目刷新（Phase 1.5）**：解决"爬取时未完结、源站后续更新未被收录"的遗留问题。识别条件——`episode_status` 形如"更新至第13集"（真连载、未完结）且 `update_time` 距今天在窗口期内（默认 7 天）。对这些剧目：将旧 HTML 移动到同级 `history/` 子目录归档，记录候选到进度文件，后续 Phase 2 自动重新下载最新版本，Phase 3 以"全替换"模式重建资源链接（删除旧的在线/磁力/网盘关联后重新添加）。同剧目设 7 天冷却期，防止重复刷新。

3. **增量下载（Phase 2）**：仅下载缺失的卡片对应的详情页 HTML 和封面图片，包括 Phase 1.5 归档后腾出的位置。已有卡片的内容不会重复下载。

4. **增量解析（Phase 3）**：解析新增卡片的 HTML 文件，跳过已入库的记录；但 Phase 1.5 标记的刷新候选会强制重新解析。

5. **增量更新（Phase 4）**：新增剧目直接插入数据库；已有剧目若数据有变化（如新增集数、评分更新、新增资源链接等），会自动更新元数据。刷新候选进入"全替换"分支：先删除该剧目旧的在线/磁力/网盘关联，再用最新页面的内容重建，并记录 `last_refreshed_at`。电影频道入库时还会自动规范化伪 ongoing 值（见下文）。

### 关键特性

- **增量爬取** — 始终从第1页开始，连续3页无新增卡片则提前结束，高效检测新内容
- **增量下载** — 仅下载缺失卡片的 HTML 和封面，避免重复下载
- **增量更新** — 新增剧目插入，已有剧目更新元数据和资源链接
- **未完结刷新** — 自动识别近期仍在连载的剧目，归档旧 HTML 后重新下载并全替换资源链接，同步源站最新进度（磁力/网盘/在线/评分/集数）
- **电影伪 ongoing 规范化** — 入库时自动修正电影频道的源站噪声（如 `更新至HD`→`HD`），避免污染刷新逻辑
- **全量模式** — `--full` 参数忽略已有数据，从头全量爬取所有页面
- **优雅关闭** — SIGINT 信号处理（Ctrl+C 一次 = 优雅退出，两次 = 强制终止）
- **幂等操作** — 所有数据库写入使用 `INSERT OR IGNORE`，可安全重复运行
- **连接池** — 每线程独立 requests.Session，3 次重试 + 指数退避
- **智能集数提取** — 10 种正则模式匹配（如 `[全24集]`、`第3集`、`EP5`、`S01E03`）
- **SQLite 优化** — WAL 模式、NORMAL 同步、64MB 缓存、内存临时存储

### 使用方式

```bash
# 增量运行（默认模式：爬取+下载+解析+入库，仅处理新增内容）
python qwmp4_scraper.py

# 全量运行（忽略已有卡片，从头爬取所有页面）
python qwmp4_scraper.py --full

# 跳过采集阶段（仅解析已有 HTML + 写入数据库）
python qwmp4_scraper.py --skip-crawl

# 仅采集（下载 HTML 和封面，不解析）
python qwmp4_scraper.py --crawl-only

# 测试模式（少量数据验证）
python qwmp4_scraper.py --test
```

### 定期运行建议

由于源网站会定期更新内容，建议通过 cron 或定时任务定期运行采集器：

```bash
# 每天凌晨 3 点增量更新
0 3 * * * cd /path/to/startheatre-v1 && python3 qwmp4_scraper.py >> /var/log/startheatre-crawl.log 2>&1
```

增量模式下，如果没有新内容，爬取阶段会在每个频道前几页就提前结束，整个过程非常快速。有新内容时，只会下载和解析新增的部分，不会重复处理已有数据。

**输出：** `qwmp4.db`（SQLite 数据库）、`html/`（原始 HTML）、`html/{频道}/history/`（刷新归档的旧 HTML）、`cover/`（封面图片）、`cards.json`（卡片索引）、`crawl_progress.json`（解析进度 + 刷新候选）

### 配置参数

采集器的刷新行为可通过修改 `qwmp4_scraper.py` 顶部的常量调整：

| 常量 | 默认值 | 说明 |
|------|--------|------|
| `REFRESH_WINDOW_DAYS` | 7 | `update_time` 距今天 ≤ N 天的未完结剧视为"近期可能更新"，纳入刷新 |
| `REFRESH_COOLDOWN_DAYS` | 7 | 同一剧目两次刷新的最小间隔（天），防止每次运行都重复刷新 |

---

## 数据清洗工具

`clean_movie_episode_status.py` 是独立运维脚本，用于一次性清洗电影频道 `episode_status` 字段中的"伪 ongoing"误报。

### 背景

电影频道的 `episode_status` 中存在一类源站抓取噪声，如 `更新至HD`、`更新至中`、`更新至粤语`——这里的"更新至"后跟的是画质/语言标记而非集数，剧目本身早已完结。这些伪阳性会干扰未完结刷新逻辑（误判为连载中、白白重新下载）。本脚本将这些值去掉"更新至"前缀，恢复为纯粹的画质/语言标记。

### 判定规则

对 `更新至X` / `更新第X`（且不含"完结"）的值：

| 后缀 X 内容 | 判定 | 处理 |
|------------|------|------|
| 含 `集` / `期` | 真 ongoing（保留） | 如 `更新至第13集` |
| 含数字（集数/日期/OVA02） | 真 ongoing（保留） | 如 `更新至20260504` |
| 含 OVA/OAD/EP | 真 ongoing（保留） | 如 `更新至OVA02` |
| 含 `集`+`完结` | 已完结但带集数（保留） | 如 `更新至07集完结`（去掉前缀会丢语义） |
| 仅画质/语言/其他 | 伪阳性（清洗） | `更新至HD`→`HD`、`更新至中`→`中`、`更新至粤语`→`粤语` |

### 使用方式

```bash
# 预览模式（默认，仅打印将变更的行和统计，不写库）
python clean_movie_episode_status.py

# 实际执行清洗（单事务 UPDATE）
python clean_movie_episode_status.py --apply

# 调试：仅处理前 N 行
python clean_movie_episode_status.py --limit 5
```

脚本会在单个事务内完成所有 UPDATE，并打印变更前后计数对比与残留伪阳性校验。**注意：** 本脚本只用于一次性清洗历史数据；未来新爬取的电影会在 `qwmp4_scraper.py` 入库时自动规范化（见上文"电影伪 ongoing 规范化"），无需再手动运行此脚本。

---

## 快速开始

### 环境要求

- **Go** 1.22+
- **Node.js** 18+
- **Python** 3.8+（仅数据采集时需要）

### 1. 数据采集（可选）

```bash
# 安装 Python 依赖
pip install requests beautifulsoup4 lxml

# 运行采集器
python qwmp4_scraper.py

# 产出文件：qwmp4.db、cover/
```

### 2. 前端构建

```bash
cd web

# 安装依赖
npm install

# 开发模式（含 API 代理到 localhost:8080）
npm run dev

# 生产构建
npm run build
```

### 3. 后端构建与运行

#### 方式一：Makefile 一键构建（推荐）

```bash
cd server

# 构建单二进制（自动复制前端产物 + 嵌入 + 编译）
make build

# 构建并运行
make run
```

#### 方式二：手动操作

```bash
# 复制前端构建产物
cp -r web/dist/* server/frontend/

# 编译
cd server
go build -o startheatre .

# 运行
./startheatre
```

### 4. 配置说明

编辑 `server/config.yaml`：

```yaml
server:
  port: 8080           # 服务端口

database:
  path: ../qwmp4.db    # SQLite 数据库路径

cover:
  dir: ../cover         # 封面图片目录
```

### 5. 访问应用

打开浏览器访问 `http://localhost:8080`

---

## 开发指南

### 前端开发

```bash
cd web
npm run dev
```

Vite 开发服务器运行在 `http://localhost:5173`，API 请求自动代理到 `http://localhost:8080`。

确保后端服务已启动：

```bash
cd server
go run .
```

### 数据库说明

- SQLite 数据库使用 WAL 模式，支持并发读取
- Go 后端设置 `MaxOpenConns(1)` 以遵守 SQLite 单写者约束
- 数据模型使用 GORM 的 `many2many` 标签管理多对多关系

### 主题系统

前端使用 CSS 自定义属性实现深浅色主题：

- 主题状态通过 Pinia store 管理
- 自动检测系统偏好（`prefers-color-scheme`）
- 手动切换后持久化到 `localStorage`
- Element Plus 组件的深色模式通过 CSS 覆盖实现

### 封面图片服务

- 封面图片存储在 `cover/{频道类型}/` 目录下
- 通过 `/images/{频道类型}/{文件名}` 路径访问
- 前端使用懒加载 + SVG 占位图（"暂无封面"）处理加载失败

---

## 部署

### 单二进制部署

项目支持将前端静态资源嵌入 Go 二进制，实现单文件部署：

1. 构建前端：`cd web && npm run build`
2. 构建后端：`cd server && make build`
3. 将 `startheatre` 二进制、`qwmp4.db` 数据库、`cover/` 目录部署到服务器
4. 运行 `./startheatre`

### 智能嵌入

如果 `frontend/` 目录仅包含 `.gitkeep` 文件，Go 编译时会自动跳过嵌入，此时需通过反向代理（如 Nginx）单独提供前端静态文件服务。

---

## 许可证

MIT

本项目仅供学习和研究使用，请遵守相关网站的使用条款和 robots.txt 规则。爬取数据时请注意控制请求频率，避免对目标服务器造成过大压力。
所有影视资源，图片，文字信息均来自互联网，请自行决定是否运行本项目代码，并自行承担由此行为造成的潜在的版权纠纷风险。

提示及测试： hootoovv  
设计及实现：GLM5.1 Agent @ https://chat.z.ai/ 