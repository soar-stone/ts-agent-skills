# 新项目接入

使用 README 中的 PROJECT 和 TS 变量。安装前将 templates/gitignore.example 中的规则合并到本地 .git/info/exclude 或项目忽略规则。已跟踪文件不受忽略规则保护。不要直接提交指向本地依赖的链接。

从项目根执行，已有配置保留原样。

```bash
cp -n "$TS/templates/figma.example.json" figma.json
cp -n "$TS/templates/feishu.example.json" feishu.json
```

## 飞书

填写 groups 中准确的群名，保留 readonly 为 true。首次运行检查唯一匹配，后续固定群 ID。群配置变化时先归档 .local/feishu/group-links.json 再重新索引。不要在多个账号间复用索引。

```bash
./scripts/lark-cli auth status
# 下面两步仅在没有应用或缺少授权时使用。已有应用优先复用
./scripts/lark-cli config init
./scripts/lark-cli auth login --scope "docx:document:readonly wiki:wiki:readonly sheets:spreadsheet:readonly bitable:app:readonly drive:drive.metadata:readonly im:chat:read search:message im:message.reactions:read"
```

在浏览器核对组织、身份和实际授权范围。应用管理员可能需要先开通权限。CLI 版本可能要求额外权限，按缺失项评估，不能默认全选。群消息搜索的账号权限可能广于项目查询范围。配置只约束本工具，不能限制其他 CLI 命令。仅在本机查看授权输出。

```bash
python3 scripts/feishu_group.py --refresh-titles --find 登录
./scripts/lark-cli docs +fetch --as user --doc '替换为命中的文档链接' --doc-format markdown
```

检查来源与正文版本。首次刷新会逐个读取知识库节点，后续只补缺失标题。重跑确认没有重复新增。官方依赖来自 https://github.com/larksuite/cli ，安装时固定 v1.0.101 和源码提交。

## Figma

在 figma.json 中填 name、设计 URL 中 design 后的 fileKey、页面节点 page。将 node-id 的连字符转为冒号。modules 可填模块名到画板 ID 数组的映射，不用时填空对象。页面节点和具体画板分开。

```bash
codex mcp list
# 仅在未配置时添加官方服务，经用户同意后执行
codex mcp add figma --url https://mcp.figma.com/mcp
codex mcp login figma
python3 scripts/figma_design.py --index
python3 scripts/figma_design.py --find 登录
python3 scripts/figma_design.py --screenshot 1:2
```

把 1:2 换成命中的画板。核对 .local/figma 下的 DESIGN.md、截图和来源。截图与元数据无法证明全部设计变量、资源或交互，缺失处标记待确认。更换文件或页面前先归档缓存。

## 子仓库

从子目录用相对路径调用根脚本，如 python3 ../scripts/feishu_group.py --find 登录。脚本从当前目录向上寻找最近配置。独立 Git 子仓库应在自己的项目指令中写清共享根路径，必要时在本地链接 Skill。若沙箱不能读父目录，从共享根打开工作区。
