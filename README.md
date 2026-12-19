# Triple Stone Agent Skills

[![MIT](https://img.shields.io/badge/license-MIT-2563eb)](LICENSE) [![Python](https://img.shields.io/badge/python-3.10%2B-3776ab)](docs/getting-started.md) [![Release](https://img.shields.io/badge/release-v0.1.2-15803d)](CHANGELOG.md)

**Give your coding agent the product requirements and design frames behind a change.**

Two project-local skills for Feishu and Figma, with read-only workflows and source links.

开发前，让 AI 找到相关的飞书需求和 Figma 画板，带着出处检查代码。你可以从一个具体问题开始：

> 天气卡片在离线时应该显示上次的数据，还是空状态？请核对需求、画板和当前实现，列出证据与冲突，先别改代码。

| Skill | 做什么 | 你能核对什么 |
| --- | --- | --- |
| [Feishu Project Sync](skills/feishu-project-sync/SKILL.md) | 搜索指定群里分享的链接，跨群去重，按标题查找 | 来源群、原文链接、按需读取的正文版本 |
| [Figma Design Sync](skills/figma-design-sync/SKILL.md) | 检索画板，生成截图与设计快照 | 节点链接、抓取时间、`DESIGN.md` 与变更差异 |

两个工具都按需运行，无需常驻服务。历史链接可能失效，原生设计标注需要通过 MCP 单独核对。请在交付前检查来源与未验证项。

[快速接入](docs/getting-started.md) · [数据边界](docs/security.md) · [参与贡献](CONTRIBUTING.md) · [更新记录](CHANGELOG.md)

## 直接发给你的 AI Coding Agent

> 请在当前项目接入 https://github.com/soar-stone/ts-agent-skills 的 v0.1.2。先确认工作目录，阅读仓库 README.md、AGENTS.md 和对应 Agent 指南。检查现有文件，保留已有配置和项目指令。在项目本地安装，按需向我要群名和 Figma 选区链接，授权只在本机完成。请用真实功能检索一份需求和一张画板，报告文档版本、节点、实际验证结果及缺失项。不要修改业务代码、外发原文或提交客户资料。

| 使用环境 | 启用方式 |
| --- | --- |
| [Codex CLI](docs/agents/codex.md) | 项目 .agents/skills 和 AGENTS.md |
| [Claude Code](docs/agents/claude-code.md) | 链接至 .claude/skills 并使用 CLAUDE.md |
| [Cursor](docs/agents/cursor.md) | 项目 Skills 和 Rules |
| [GitHub Copilot](docs/agents/copilot.md) | 支持 Agent Skills 的客户端 |
| [Gemini CLI](docs/agents/gemini.md) | 项目 Skills 和 GEMINI.md |
| [其他工具](docs/agents/generic.md) | 直接阅读 SKILL.md，调用脚本 |

WSL2 下已验证脚本和 Codex Figma MCP。其他客户端提供接入说明，尚未逐一实测。设计标注需要另行通过 Figma MCP 只读核对，截图命令不包含此步骤。任何客户端运行设计同步都需要本机 Codex CLI 和已授权的 figma MCP。飞书独立使用官方 CLI。

## Quick start · 在项目中安装

需要 Python 3.10+、Git、npm、curl 和支持符号链接的 Linux、WSL2 或 macOS 环境。先在目标项目根目录运行以下命令。工具仓库与目标项目分开放。

```bash
PROJECT="$PWD"
TS="$HOME/mysource/triple-stone/ts-agent-skills"
git clone --branch v0.1.2 https://github.com/soar-stone/ts-agent-skills.git "$TS"
python3 "$TS/scripts/install.py" --project "$PROJECT"
```

已有工具仓库可直接使用对应版本。安装器默认安装两个 Skill 以及飞书官方依赖。根据[接入指南](docs/getting-started.md)填写项目配置、完成授权，再运行以下命令。

```bash
python3 "$TS/scripts/doctor.py" --project "$PROJECT"
python3 scripts/feishu_group.py --find 登录
python3 scripts/figma_design.py --index
python3 scripts/figma_design.py --find 登录
```

将 [项目指令片段](templates/AGENTS.example.md) 合并进目标项目对应的指令文件。安装器不会覆盖已有指令，也不会启动后台服务。新会话可试问「请核对登录接口与最新需求、设计的差异，给出依据，先不改代码」。

## 维护与测试

- [安装与验收](docs/getting-started.md) · [版本与回退](docs/architecture.md) · [客户数据隔离](docs/security.md)
- [Figma 读取流程](skills/figma-design-sync/SKILL.md) · [飞书双群及多群检索](skills/feishu-project-sync/SKILL.md)
- 离线回归在工具仓库运行 `python3 -B -m unittest discover tests`。真实验证仅在授权的隔离项目进行。

## 参与贡献

欢迎提交文档改进、兼容性修复和可复现的测试。第一次参与可以从一个会让检索漏掉链接的虚构样例开始。请先阅读 [贡献指南](CONTRIBUTING.md)。

## 许可和第三方组件

本仓库代码和文档采用 [MIT 许可](LICENSE)。复制或分发软件及其实质部分时，请保留版权和许可声明。

安装器另行下载 [Lark CLI 与官方 Skills](https://github.com/larksuite/cli/tree/v1.0.101)，保留其 [原始许可](https://github.com/larksuite/cli/blob/v1.0.101/LICENSE)。Codex CLI、Figma MCP 和平台服务遵循各自条款。项目文档、群消息、设计稿和用户授权均不随本仓库分发。

提交 Issue 或 PR 时请使用虚构数据，避免粘贴真实链接、授权输出、截图或客户名称。
