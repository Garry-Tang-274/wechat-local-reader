# 微信本地读取 · WeChat Local Reader

在 Windows 上对 Codex 说「总结某某群最近 5 条消息」。它会按名称找到你授权的微信会话，只取少量消息，再用你登录的 ChatGPT 账号总结。不需要控制微信窗口。

**[下载 Windows x64 安装包](https://github.com/Garry-Tang-274/wechat-local-reader/releases/latest/download/WeChat-Local-Reader-Setup-x64.exe)** · [所有版本](https://github.com/Garry-Tang-274/wechat-local-reader/releases)

## 第一次使用

1. **准备账号。** 需要 Windows x64、本机已有的个人微信 4.x 聊天记录、你自己的 **64 位十六进制数据库口令**，以及能使用 Codex 的 ChatGPT 账号。数据库口令不等于微信登录密码。本工具不会从微信进程提取口令。没有口令也能安装、做样例自检，但不能读自己的记录。
2. **双击安装包。** 它按当前 Windows 用户安装 Node、Python、SQLCipher、开源读取组件和本地 MCP 服务。不需要管理员权限、Git、npm 或系统 Python。安装程序未做商业代码签名；请从上面的仓库 Release 下载。不需要关闭 SmartScreen、杀毒或防火墙；单位策略禁止未签名程序时，请交给管理员审核。
3. **在完成页选「现在配置本地读取」。** 向导登记 Codex 的本地 MCP。若没有可用的原生 Codex 客户端，会从 OpenAI 的 npm 包下载固定版本并验证完整性。选择账号；非默认位置可粘贴包含 `db_storage` 的账号文件夹路径。在自己的控制台输入数据库口令（不回显），等提示联系人库与消息库均已验证。中途退出可从开始菜单继续。
4. **打开开始菜单 → 微信本地读取 → 用 ChatGPT 读微信。** 在 Codex 中用自己的 ChatGPT 账号登录，不用填写模型 API key。已经打开的 Codex 会话请重开。首次先问「找到名称包含『某某』的群」，确认名称后问「总结这个群最近 5 条；列出待办和日期，没有就说没有」。安装程序不会安装或替你登录微信。

没有自己的数据？**开始菜单 → 离线样例自检** 会临时生成一个加密的虚构群，实际走一遍三个 MCP 工具，不登录模型、不收集个人聊天。这证明本地链路可用，不代表你的账号已授权。

[“没搜到”是什么意思？](docs/reading-results.md) 用一个虚构的读书会改期通知，看看如何选对群、判断结果有没有查全。也可以[跑一次第 241 条消息的例子](docs/reading-results.md#试一条放在第-241-行的消息)，不需要微信账号。

## 能做什么

| 指令 | 实际范围 |
|---|---|
| 找某个联系人或群 | 搜昵称、备注或会话名 |
| 读最近消息 / 查某段日期 | 每次最多返回 30 条；日期按北京时间 |
| 查关键词 | 在指定会话内有界扫描，最多 8 页 × 30 条，不是全库搜索 |
| 总结 / 提取待办 | 由你当前的 Codex 模型根据工具返回的消息生成，不是额外的 API 服务 |

本地服务不提供发送、撤回、删除、未读数或推送。它读取已同步到**这台电脑**的数据，不是手机实时镜像。使用时电脑须开机。配置目标是支持本地 stdio MCP 的 Codex 客户端（安装包提供命令行入口）；不会让普通 ChatGPT 网页或手机端自动获得本机连接。

## 数据和权限

- 本地路径：默认程序在 `%LOCALAPPDATA%\Programs\WeChatLocalReader`。授权保存在 `%LOCALAPPDATA%\WeChatLocalReader\state\access.bin`，用 Windows 当前用户的 DPAPI 加密。授权不写入 MCP 参数，不与其他 WeFlow 安装共用。
- 数据库只读；有活动 WAL 日志时只读复制加密文件到临时目录，再查询副本。大库可能需要额外临时空间；强制中止进程可能遗留临时副本。
- 不上传完整数据库，不开 HTTP 端口。**只要模型调用工具读取正文，返回的片段就会进入当前 ChatGPT 会话**；只查消息、不要求总结也一样。
- 开始菜单可重新配置或撤销授权。退出 Codex 即结束该客户端启动的读取服务；改配置或撤销后请关闭旧会话。卸载在 Windows「已安装的应用」中进行。本工具不会删除原微信数据、Codex 账号或其他 MCP 条目。
- 已有同名 `weflow_local` 指向别处时，安装器会停在登记步骤，绝不替换旧入口。请保留现有可用配置；要迁移需先自行处理同名冲突。

## 组件与构建

本项目的 MCP 接口、Windows 向导和打包由本项目维护。数据库格式、分片和消息解析复用 [weflow-cli 1.21.17](https://github.com/zhuobichen/weflow-cli) 的只读源码（MIT，见 [来源说明](vendor/weflow/README.md)）。不包含它的完整 CLI、进程扫描、发信通道，也不需要 WeFlow Electron GUI。不是腾讯、OpenAI 或上游 WeFlow 的官方发行版。

构建机：Windows x64、Python 3.12 x64、Node/npm 和 Inno Setup 6。执行 `python tools/build.py`，生成 `out/WeChat-Local-Reader-Setup-x64.exe`；设置环境变量 `ISCC` 可指定编译器。安装包的输入只来自显式列出的程序文件和公开发行依赖，不包含开发者本机资料。构建后可执行 `build\stage\node\node.exe build\stage\app\selftest.mjs`。

