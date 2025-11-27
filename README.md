# LeakWatch 内存泄漏检测工具

## 项目简介
LeakWatch 是面向 Linux 环境的轻量级内存泄漏监控与检测 CLI 工具，通过读取 `/proc/<pid>` 指标对进程的 RSS/PSS/SWAP 进行周期采样，结合阈值与斜率判定策略输出泄漏报告，并支持命令行一键拉起目标进程观察。

## 核心特性
- **多模式进程监控**：支持指定现有 PID 或使用 `--spawn` 启动并监视新进程。
- **可配置采样策略**：采样间隔、持续时间、RSS 阈值、斜率阈值、最短观测窗口均可自定义。
- **多格式报告**：默认彩色控制台输出，可切换为 JSON 以便对接告警系统。
- **健壮采集**：自动处理权限不足、`smaps_rollup` 不可用与进程提前退出等情况。
- **单元测试覆盖**：提供 pytest 用例保障核心模块的正确性。

## 快速开始
```bash
git clone <your_repo_url>
cd codex
python3 -m venv .venv && source .venv/bin/activate
pip install -e .[dev]
```

## 使用示例
### 监控已存在的 PID
```bash
leakwatch --pid 12345 --interval 2 --duration 60 --rss-threshold-mib 30
```

### 启动并监控命令
```bash
leakwatch --spawn "python3 demo.py" --json --slope-threshold 64 --kill-child
```

当检测到疑似泄漏时 CLI 将返回退出码 `2`，否则返回 `0`，便于在 CI/监控脚本中串联。

## 项目结构
```
src/leakwatch/    # 采样、分析、报告与 CLI 核心模块
tests/            # pytest 单元测试
docs/             # 需求分析模板等文档
```

## 运行测试
```bash
python3 -m pytest -q
```

## 后续计划
- 自适应阈值/趋势学习
- 多进程/容器协同追踪
- Webhook/Prometheus 输出
