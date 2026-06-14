# LLM Wiki — Minimal Viable Knowledge Base

基于 [llm-wiki.md](llm-wiki.md) 思想构建的最小可行 wiki 系统。LLM 增量式地构建和维护一个结构化的、相互链接的 markdown 知识库。

## 核心理念

传统的 RAG 系统：每次提问时从原始文档中检索相关片段，LLM 从零开始重新发现知识。**没有积累，没有成长。**

LLM Wiki 的思路不同：**LLM 不只是检索，而是持续构建和维护一个持久化的 wiki。** 当你添加新资料时，LLM 会阅读、提取关键信息，并更新整个 wiki——创建实体页面、修订话题总结、标注新旧数据之间的矛盾。知识被编译一次，然后持续更新，不是每次提问都重新推导。

```
传统 RAG:  原始文档 → 检索 → 临时答案（用完即弃）
LLM Wiki:  原始文档 → LLM → wiki 页面（持久积累，互相链接）
```

**三个核心角色：**
- **你**：负责寻找资料、提出好问题、思考这些知识的含义
- **LLM**：负责所有"苦力活"——总结、交叉引用、归档、维护一致性
- **Wiki**：你们共同构建的、不断增长的知识资产

## 项目结构

```
wiki/
├── README.md               ← 你正在看的文件
├── llm-wiki.md             ← 原始理念文档
├── config.yaml             ← 配置文件（路径、LLM设置、wiki规范）
├── requirements.txt        ← Python 依赖
├── cli.py                  ← 命令行入口
├── wiki_engine/            ← 核心引擎包
│   ├── __init__.py
│   ├── engine.py           ← 主编排器（ingest/query/lint）
│   ├── llm_client.py       ← LLM API 封装（Anthropic Claude）
│   ├── indexer.py          ← wiki/index.md 管理
│   └── logger.py           ← wiki/log.md 管理
├── raw/                    ← 原始资料（不可变，LLM 只读）
│   └── .gitkeep
└── wiki/                   ← LLM 生成的 wiki 页面
    ├── index.md            ← 所有页面的目录（按类别组织）
    └── log.md              ← 操作日志（按时间排列）
```

## 三层架构

对应 llm-wiki.md 中描述的三层：

| 层 | 位置 | 说明 |
|---|---|---|
| **原始资料 (Raw Sources)** | `raw/` | 你收集的资料。不可变——LLM 只读不写。 |
| **Wiki** | `wiki/` | LLM 生成和维护的 markdown 文件。所有页面由 LLM 编写。 |
| **Schema（规范）** | `config.yaml` + 代码中的 system prompt | 告诉 LLM wiki 的结构、命名规范、工作流程。 |

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

> `requirements.txt` 同时列出了 `openai`（DeepSeek 需要）和 `anthropic`（Claude 需要）。
> 如果你只用其中一个 provider，另一个可以不装。

### 2. 选择 LLM Provider 并设置 API Key

**默认使用 DeepSeek（成本低，推荐）**：

```bash
export DEEPSEEK_API_KEY="sk-your-deepseek-key"
```

**或者切换到 Claude**：在 `config.yaml` 中修改 `llm.provider` 为 `"anthropic"`：

```bash
export ANTHROPIC_API_KEY="sk-ant-your-key-here"
```

**切换 provider 只需两步**：
1. 修改 `config.yaml` 中 `llm.provider` 的值（`"deepseek"` 或 `"anthropic"`）
2. 设置对应 provider 的环境变量

> 如果没有 API key，引擎会以 "prompt-only" 模式运行——打印 prompt 但不调用 API。你可以把打印的内容复制粘贴到任何 LLM 中手动操作。

### 3. 添加第一份资料

在 `raw/` 目录下放入你的第一篇资料（支持 `.md` markdown 和 `.txt` 纯文本），然后运行：

```bash
python cli.py ingest raw/你的文件.md
```

引擎会：
1. 读取你的源文件
2. 调用 Claude 分析内容
3. 创建新的 wiki 页面（实体页、概念页、源摘要页等）
4. 更新已有的相关页面
5. 更新 `wiki/index.md`
6. 在 `wiki/log.md` 中记录操作

### 4. 提问

```bash
python cli.py query "你的问题？"
```

引擎会搜索 index，找到相关页面，让 LLM 综合回答。如果 LLM 认为答案值得保留，可以保存为 wiki 页面——这样你的探索成果也会积累下来。

### 5. 健康检查

```bash
python cli.py lint
```

LLM 会检查整个 wiki 的问题：矛盾、过时信息、孤立页面、缺失的交叉引用等。

### 6. 查看状态

```bash
python cli.py index          # 查看 wiki 目录
python cli.py log --last 10  # 查看最近 10 条操作记录
```

## 三种操作详解

### Ingest（摄入）

```
raw/article.md  →  [LLM 分析]  →  wiki/entity-xxx.md    (新页面)
                                 →  wiki/concept-yyy.md   (新页面)
                                 →  wiki/source-zzz.md    (源摘要)
                                 →  更新 wiki/index.md
                                 →  追加 wiki/log.md
```

单篇资料可能生成 3-10 个新页面或更新。LLM 会：
- 提取关键实体（人、组织、地点）并为它们创建页面
- 提取核心概念并为它们创建页面
- 为资料本身创建摘要页面
- 标注与其他 wiki 内容的交叉引用
- 标记与已有内容之间的矛盾

### Query（查询）

```
你的问题  →  [搜索 index]  →  读取相关页面  →  [LLM 综合]  →  带引用的答案
                                                              ↓（可选）
                                                         保存为 wiki 页面
```

### Lint（检查）

```
所有 wiki 页面  →  [LLM 全面检查]  →  问题报告：
                                    - 矛盾的内容
                                    - 过时的信息
                                    - 孤立页面
                                    - 缺失的页面
                                    - 知识空白
```

## 关键设计决策

### 为什么用 markdown？

- **人类可读**：你可以用任何编辑器打开查看
- **LLM 友好**：LLM 训练数据中有大量 markdown
- **工具生态丰富**：Obsidian、GitHub、任何文本编辑器都能处理
- **Git 友好**：wiki 就是一个 git 仓库，天然享有版本控制

### 为什么用 index.md 而不是向量搜索？

llm-wiki.md 指出，在中等规模（~100 个资料，~几百页）下，让 LLM 先读 index 再深入具体页面工作得"出奇地好"。这避免了 embedding 基础设施的复杂性。当 wiki 增长到需要更高级搜索时，可以集成 [qmd](https://github.com/tobi/qmd) 之类的工具。

### 为什么 LLM 只做"脑力活"？

引擎（Python 代码）负责所有"体力活"：文件读写、index 维护、log 记录、LLM 输出的解析。LLM 只负责需要理解的事情：分析内容、找联系、写文章。这个分离让系统更容易理解和修改。

## 未来扩展方向

这个最小可行系统为以下扩展留下了空间（代码中用 `🔧 EXTENSION POINT` 标记）：

### 短期（你应该先做的）

- [ ] **更智能的 page 更新**：目前新内容追加到已有页面末尾。可以实现从 LLM 输出中解析出要插入的位置
- [ ] **查询时的向量搜索**：当 index 搜索不够时，集成 qmd 或简单的 TF-IDF
- [ ] **批量摄入**：一次处理 raw/ 目录下的所有文件
- [ ] **page 模板**：为不同类型的页面（实体、概念、对比）提供更具体的模板

### 中期（系统逐渐成熟后）

- [ ] **Web 搜索增强**：ingest 时让 LLM 搜索 web 来补充上下文
- [ ] **审核模式**：在写入前让用户审核 LLM 生成的页面
- [ ] **Marp 幻灯片导出**：从 wiki 内容生成演示文稿
- [ ] **Obsidian Dataview 集成**：在页面 frontmatter 中添加更多元数据
- [ ] **Web 界面**：用 Flask/FastAPI 做一个简单的 web UI
- [ ] **MCP Server**：让 Claude Code 或其他 AI 工具直接使用 wiki

### 长期（系统理念的进一步延伸）

- [ ] **多用户协作**：团队成员各自的 wiki，通过 PR 合并
- [ ] **自动发现资料**：LLM 根据知识空白主动建议要找的资料
- [ ] **图数据库后端**：用 Neo4j 之类存储实体关系，超越纯 markdown
- [ ] **定时 lint**：cron job 定期健康检查并自动修复简单问题

## 代码阅读指南

如果你是第一次接触 AI 应用系统，建议按以下顺序阅读代码：

1. **`config.yaml`** — 了解系统的可配置项，包括如何切换 LLM provider
2. **`wiki_engine/llm_client.py`** — 理解多 provider 架构（BaseLLMClient → DeepSeekClient / AnthropicClient）+ system prompt 如何"调教" LLM
3. **`wiki_engine/engine.py`** — 理解 ingest/query/lint 三个核心流程
4. **`wiki_engine/indexer.py`** — 理解 index 的维护逻辑
5. **`wiki_engine/logger.py`** — 理解 log 的追加逻辑
6. **`cli.py`** — 理解命令行接口

代码中写了大量注释，解释了**为什么**这样设计，而不仅仅是**做了什么**。

## 与 llm-wiki.md 的对应关系

| llm-wiki.md 概念 | 本项目实现 |
|---|---|
| 原始资料层 | `raw/` 目录 |
| Wiki 层 | `wiki/` 目录，由 engine 管理 |
| Schema 层 | `config.yaml` + `llm_client.py` 中的 system prompt |
| Ingest 操作 | `engine.ingest()` |
| Query 操作 | `engine.query()` |
| Lint 操作 | `engine.lint()` |
| index.md | `indexer.py` 管理 |
| log.md | `logger.py` 管理 |
| grep 解析 log | `cli.py log` 命令 |
| 可选 CLI 工具 | `cli.py` 本身 |

## 许可

这个项目是你学习和构建更大系统的起点。随意修改、扩展、分享。
