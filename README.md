# University Procurement Monitor

高校采购公告监测工具：从公开的高校采购公告列表页或 RSS/Atom 订阅中提取公告，用可配置的关键词与“指纹词”规则筛选、去重，并输出 Markdown、CSV 或 JSON。

> 状态：`0.2.2`。示例中的学校、公告和链接均为合成数据。

## 为什么做这个工具

高校采购信息分散在不同学校、采购中心和代理机构网站。人工逐站查看容易漏检，普通关键词搜索又容易被同名项目、历史公告和无关采购淹没。

这个工具把监测拆成四步：

1. **采集**：读取公开 HTML 列表页（含分页）、RSS 或 Atom。
2. **提取**：统一公告标题、链接、日期、来源和摘要；可选抓取详情页，提取项目编号、采购方式、预算/成交金额、供应商和截止时间。
3. **匹配**：用 `include_any`、`include_all`、`exclude_any` 组合规则，并记录命中词和分数。
4. **去重**：用标题与链接生成指纹，保存已见状态，只报告新公告。

## 追踪高校 AI 采购

高校很少直接采购“模型”，买的是 AI 平台、算力、教学服务、微专业合作和智慧校园应用，模型藏在这些采购里。公告公开但分散，没有统一入口。仓库附带一份 AI 采购指纹词规则包 [`examples/ai-procurement.config.json`](examples/ai-procurement.config.json)（模型与平台、算力、AI 教学与微专业、智慧校园、成交结果五组规则，含常见误报排除），背景与用法见 [docs/ai-procurement-monitoring.md](docs/ai-procurement-monitoring.md)。

## 快速开始（离线示例）

要求 Python 3.11 或更高版本。当前版本只使用 Python 标准库。

```bash
PYTHONPATH=src python3 -m university_procurement_monitor validate-config \
  --config examples/demo.config.json

PYTHONPATH=src python3 -m university_procurement_monitor check \
  --config examples/demo.config.json \
  --fetch-details \
  --format markdown
```

也可以安装为本地命令：

```bash
python3 -m pip install -e .
university-procurement-monitor check --config examples/demo.config.json
```

## 只报告新公告

第一次运行写入状态文件，之后只输出未见过的新公告：

```bash
PYTHONPATH=src python3 -m university_procurement_monitor check \
  --config examples/demo.config.json \
  --state state.json \
  --only-new \
  --update-state \
  --format markdown \
  --output output/notices.md
```

状态文件只保存公告指纹、标题、链接、来源、项目编号、截止时间和首次/最近见到时间。不要把包含真实监测目标的状态文件提交到公开仓库。

## 详情字段与筛选

默认只读列表页或订阅源。加上 `--fetch-details` 后，工具会抓取将要输出的公告详情页，并提取带标签的常见字段：项目编号、采购方式、采购人、预算金额、成交金额、供应商和截止时间。金额和时间保留公告原文，不擅自换算单位或时区。

```bash
PYTHONPATH=src python3 -m university_procurement_monitor check \
  --config config.json \
  --fetch-details \
  --detail-limit 20 \
  --since 2026-01-01 \
  --min-score 15 \
  --format json \
  --output output/notices.json
```

- `--detail-scope matched`（默认）：先用标题和摘要匹配，只抓取将要输出的详情页，请求最少。
- `--detail-scope all`：先抓取全部已解析公告的详情，再用详情摘要参与匹配；覆盖更全，但请求更多。
- `--detail-limit`：限制详情页请求数，默认 50；设为 `0` 表示不限制。
- `--since YYYY-MM-DD`：排除该日期之前已标日期的公告；无日期公告会保留，避免静默漏报。
- `--min-score`：只保留达到指定规则分数的公告。

## 配置

配置文件是 JSON。最小结构如下：

```json
{
  "user_agent": "university-procurement-monitor/0.2 (+https://example.org/project)",
  "request_delay_seconds": 1.0,
  "timeout_seconds": 20,
  "respect_robots": true,
  "sources": [
    {
      "id": "example-university",
      "name": "Example University procurement notices",
      "url": "https://example.edu/procurement/",
      "type": "html",
      "enabled": true,
      "pages": 3,
      "page_url_template": "https://example.edu/procurement/index_{page}.html"
    }
  ],
  "rules": [
    {
      "id": "teaching-service",
      "label": "教学与实训服务",
      "include_any": ["教学服务", "实训平台", "技能培训"],
      "include_all": [],
      "exclude_any": ["食堂", "物业", "绿化"],
      "weight": 10
    }
  ]
}
```

### 来源类型

- `html`：静态公告列表页，提取页面中的公告链接和邻近日期。
- `rss` / `atom`：订阅源，提取标题、链接、日期和摘要。
- `auto`：根据内容自动判断 HTML 或订阅源。

本地 HTML/XML 文件也可以作为来源，便于测试解析规则。相对路径会依次按当前目录、配置文件目录及其上级目录查找。

分页来源使用 `pages` 和 `page_url_template`：`url` 是第一页，模板生成第 2 页及以后页面，模板必须包含 `{page}`。每个列表页和详情页请求之间都会等待 `request_delay_seconds`。

可选的 `url_rewrites` 会在抓取详情页前按前缀改写 URL，适合镜像站和离线测试；输出仍保留公告原始链接。示例配置用它把虚构详情链接映射到本地合成文件。

接入新来源前，建议先看[来源接入指南](docs/source-setup.md)；设计指纹词规则时，参考[规则设计指南](docs/rule-design.md)。

### 规则语义

- `include_any`：至少命中一个词。
- `include_all`：必须全部命中。
- `exclude_any`：命中任意一个词则该规则不匹配。
- `weight`：规则基础分；每个命中词再加 1 分。

匹配会忽略大小写、空白和常见标点，但不会做语义推断。命中词会完整输出，方便人工复核为什么一条公告被选出。

## 输出格式

```bash
# Markdown 表格
... check --config config.json --format markdown

# CSV，适合导入表格工具
... check --config config.json --format csv --output notices.csv

# JSON，适合接入其他程序
... check --config config.json --format json --output notices.json
```

## 使用边界

- 只监测公开页面和公开订阅源。
- 默认遵守 `robots.txt`，并在每个列表页和详情页请求之间等待 `request_delay_seconds`。
- 不绕过登录、验证码、付费墙或访问控制。
- 使用前应确认目标站点条款允许自动访问，并设置可识别的 `user_agent`。
- 详情页抓取默认关闭，必须显式加 `--fetch-details`；当前版本不执行 JavaScript。

## 开发

运行测试：

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

项目结构：

```text
src/university_procurement_monitor/
  cli.py        命令行入口
  config.py     配置解析与校验
  fetch.py      本地文件与 HTTP 获取
  parsers.py    HTML / RSS / Atom 解析
  matching.py   规则匹配、去重与排序
  state.py      已见公告状态
  output.py     Markdown / CSV / JSON 输出
examples/       合成示例数据与详情页
tests/          单元测试
docs/           架构、来源接入、规则设计与发布检查文档
```

## 路线图

- 针对常见高校采购站点的可选适配器。
- 邮件、Webhook 等通知方式。
- 定时运行示例与失败重试策略。
- 误报/漏报复盘与规则调优工具。
- 更完整的详情字段：标段、合同期限、公告类型和附件链接。

## 许可证

本项目采用 [MIT License](LICENSE)。
