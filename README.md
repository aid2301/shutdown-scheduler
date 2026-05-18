# 定时关机工具

一个轻量的 Windows 定时关机小工具，带现代白色风格界面，支持 DPI 自适应。

## 功能

- **倒计时模式** — 设置 N 分钟后自动关机
- **指定时间模式** — 设置在某个时间点关机
- **提前关闭前台应用** — 关机前 N 分钟自动关闭所有前台窗口
- **实时倒计时显示** — 剩余时间一目了然
- **一键取消** — 随时取消已设定的关机计划

## 截图

<!-- 运行后截图放这里 -->

## 使用方式

### 直接运行

双击 `shutdown_scheduler.py` 即可启动（需要 Python 3.8+ 和 Windows 系统）。

### 打包为 exe

```bash
pip install pyinstaller
pyinstaller --onefile --noconsole --icon=关机.ico shutdown_scheduler.py
```

生成的 exe 文件在 `dist/` 目录下。

## 系统要求

- Windows 7 / 10 / 11
- Python 3.8+

## 许可证

[MIT](LICENSE)
