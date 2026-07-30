# multi-agent-learning-plan

一个用于学习多 Agent 工程的内容生成项目。

当前项目模拟“公众号 + 视频号内容生产”流程：系统每天从本地素材库读取文本素材，选择一篇适合发布的内容，分别生成公众号文案和视频号文案，再经过审核 Agent 检查，通过后导出为 Markdown 文件。

## 当前技术栈

- Python 3.10+
- DeepSeek API
- MCP Python SDK
- LangGraph

## 当前流程

```text
MCP Server 读取素材
  -> MaterialAgent 选择素材
  -> CopywritingAgent 生成公众号/视频号文案
  -> ReviewAgent 审核
  -> 审核失败则改写
  -> 审核通过则导出 Markdown
```

## 目录结构

```text
src/
  agents/              多 Agent：素材选择、文案生成、审核
  config/              项目配置和 .env 加载
  exporters/           导出 Markdown 文件
  llm/                 DeepSeek API 最小客户端
  mcp_clients/         MCP 客户端，调用素材库工具
  mcp_servers/         MCP 服务端，提供本地素材读取工具
  models/              Material、Draft、ReviewResult、WorkflowState 等数据模型
  workflows/           普通工作流、LangGraph 工作流、学习版 LangGraph 工作流
knowledge_base/
  pending/             本地素材目录，实际素材默认不上传 GitHub
outputs/               生成结果目录，默认不上传 GitHub
```

## 安装

```cmd
cd /d D:\develop\python\multi-agent-learning-plan
conda create -n agent-learn python=3.10
conda activate agent-learn
pip install -r requirements.txt
```

## 配置环境变量

复制示例配置：

```cmd
copy .env.example .env
```

然后打开 `.env`，填写：

```text
DEEPSEEK_API_KEY=你的DeepSeekKey
```

`.env` 已经写入 `.gitignore`，不要上传到 GitHub。

## 准备素材

把 `.md` 或 `.txt` 文本素材放到：

```text
knowledge_base/pending
```

素材文件默认不会上传 GitHub。如果要提供示例素材，建议自己写一份很短的原创样例。

## 运行

检查配置：

```cmd
python src\main.py check-config
```

运行完整 LangGraph 工作流：

```cmd
python src\main.py run
```

也可以运行学习版 LangGraph：

```cmd
python src\workflows\simple_langgraph_workflow.py
```

生成结果会输出到：

```text
outputs/日期/official_account.md
outputs/日期/channels.md
```

## GitHub 上传建议

第一次上传：

```cmd
git init
git add .
git commit -m "init multi-agent content workflow"
git branch -M main
git remote add origin 你的GitHub仓库地址
git push -u origin main
```

注意：上传前确认不要提交 `.env`、`outputs/`、真实素材、API Key。
