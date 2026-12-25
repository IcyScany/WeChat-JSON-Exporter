# WeChat JSON Exporter（微信聊天记录导出器）

轻量版本地微信聊天记录导出工具，仅导出 JSON，不包含 PDF、图片、语音或附件处理。

## 功能

- 自动发现本机微信 4.x 用户
- 手动选择微信用户目录
- 搜索并选择联系人或群聊
- 按开始、结束日期筛选
- 导出过滤后的聊天记录为 JSON

## 运行

```powershell
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -e .
.venv\Scripts\python.exe app.py
```

也可以双击 `start.cmd`。

## 命令行

```powershell
.venv\Scripts\python.exe -m wechat_json_exporter.cli `
  --conversation wxid_example `
  --output outputs\chat.json `
  --start 2026-08-21 `
  --end 2026-08-22
```

## 安装后命令

```powershell
wechat-json-exporter --conversation wxid_example --output chat.json
wechat-json-exporter-gui
```

## 打包为 Windows 可执行文件

在项目根目录中执行：

```powershell
.venv\Scripts\python.exe -m pip install pyinstaller
.venv\Scripts\python.exe -m PyInstaller --clean --noconfirm build\wechat-json-exporter.spec
```

打包完成后，可执行文件位于 `build\wechat-json-exporter\wechat-json-exporter.exe`。

默认 JSON 输出路径为项目当前目录下的 `data\chat.json`。也可以通过界面或命令行参数指定其他位置：

```powershell
.venv\Scripts\python.exe -m wechat_json_exporter.cli --conversation wxid_example
.venv\Scripts\python.exe -m wechat_json_exporter.cli --conversation wxid_example --output outputs\chat.json
```
