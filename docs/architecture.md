# 版本与恢复

每次安装按 VERSION、管理器及 Skill 文件摘要生成项目本地版本目录。项目入口通过 .local/ts-skills/current 指向当前版本。安装器从 npm 获取固定版飞书 CLI，从官方 Git 仓库核对指定提交后提取七个 Skill 与许可。两种依赖均就绪才切换链接。

从工具仓库执行，PROJECT 为目标项目绝对路径。

```bash
python3 scripts/doctor.py --project "$PROJECT"
python3 scripts/update.py --project "$PROJECT"
python3 scripts/uninstall.py --project "$PROJECT"
```

以上为独立操作。doctor 检查文件和工具版本，授权与数据另行实测。升级用选定发布标签对应的 update.py，回退用旧标签的 update.py。卸载仅解除安装器管理的链接，保留版本、缓存、项目指令和授权。再次安装可复用本地版本。手工链接与手工追加的指令单独处理。请勿并发安装或直接修改发行目录。
