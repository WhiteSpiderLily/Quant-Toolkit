# AIQT 安装与调试说明

## 检查 Claude Code

```bash
claude --version
```

## 预览安装命令

添加 `--dry-run` 可预览 AIQT 将执行的 Claude Code 插件命令：

```bash
python -m ai_quant_toolkit install --platform claude-code --bundle signal-researcher --scope user --dry-run
```

安装过程会生成 AIQT marketplace，并调用类似以下命令：

```bash
claude plugin marketplace add ~/.aiqt/marketplace
claude plugin install aiqt-signal-researcher@aiqt -s user
```
