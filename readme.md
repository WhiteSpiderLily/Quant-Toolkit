# AI Quant Toolkit

## Claude Code 安装与卸载

### 前置条件

1. 安装 Claude Code，并确认 `claude` 命令可用：

```bash
claude --version
```

2. 在当前项目环境安装 AIQT。需要数据源能力时安装 `data` extra：

```bash
python -m pip install -e ".[data]"
```

3. 可选：先检查 AIQT 运行状态：

```bash
python -m ai_quant_toolkit doctor --json
```

### 可安装 bundle

- `signal-researcher`
- `strategy-builder`
- `signal-research`
- `strategy-research`
- `data-source`

### 安装到 Claude Code

安装到当前用户：

```bash
python -m ai_quant_toolkit install --platform claude-code --bundle signal-researcher --scope user
```

安装到当前项目：

```bash
python -m ai_quant_toolkit install --platform claude-code --bundle signal-researcher --scope project
```

把 `signal-researcher` 替换成需要的 bundle 名称。`--scope` 不传时默认是 `user`。

需要先预览 Claude Code 插件命令时：

```bash
python -m ai_quant_toolkit install --platform claude-code --bundle signal-researcher --scope user --dry-run
```

安装命令会生成 AIQT marketplace，并执行：

```bash
claude plugin marketplace add ~/.aiqt/marketplace
claude plugin install aiqt-signal-researcher@aiqt -s user
```

如果需要配置 Tushare token：

```bash
python -m ai_quant_toolkit install --platform claude-code --bundle data-source --tushare-token YOUR_TOKEN
```

### 验证安装

```bash
python -m ai_quant_toolkit doctor --json
```

确认输出里 `platforms.claude-code.bundles.<bundle>.status` 为 `installed`。

### 从 Claude Code 卸载

卸载用户级 bundle：

```bash
python -m ai_quant_toolkit uninstall --platform claude-code --bundle signal-researcher --scope user
```

卸载项目级 bundle：

```bash
python -m ai_quant_toolkit uninstall --platform claude-code --bundle signal-researcher --scope project
```

底层等价于：

```bash
claude plugin uninstall aiqt-signal-researcher -s user
```

卸载后再次检查：

```bash
python -m ai_quant_toolkit doctor --json
```
