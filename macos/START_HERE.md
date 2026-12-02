# 微信群聊日报 v4 · Apple Silicon Mac 预览版

适用于 M 系列 Mac 的原生 arm64 终端。需要 Codex、Python 3.10+ 和一个能读取当前账号本机微信群消息的 wx-cli 环境。Intel Mac 不在此包范围。

**一眼区分演示和实机验收**：打开 **demo/index.html** 只会显示虚构数据。通过本机群消息抽查并成功生成 HTML、Markdown，才算这台 Mac 能生成真实日报。

## 一、安装 wx-cli 二进制

在终端进入解压后的交付目录（可以输入 cd 和空格，把解压文件夹拖进终端），执行：

    uname -m
    python3 --version
    bash ./install-wx-macos.sh
    export PATH="$HOME/.local/bin:$PATH"
    wx --help

第一行应显示 **arm64**。安装脚本下载 [wx-cli v0.3.0 的 ARM64 发行文件](https://github.com/hum0r23/wx-cli/releases/tag/v0.3.0)，校验 GitHub 公布的 SHA-256，并装到 **~/.local/bin/wx**。发现已有 wx 时保留现有安装。上面的 PATH 只对当前终端生效；下次也可以使用完整路径 **$HOME/.local/bin/wx**。

## 二、确认自己的微信记录能读取

保持 Mac 微信登录，打开你要测试的群，确认当天消息已同步。已有可用 wx-cli 配置时，先执行：

    wx sessions -n 5

这只能说明能列出会话。再选择一个你确认有消息的日期，执行：

    python3 ./check_mac.py "实际微信群名" --date YYYY-MM-DD

换成自己的群名和日期。脚本只抽查并输出该日期的条数；它不是全天统计，也不打印原消息。日期按北京时间计算。找不到命令时可追加 **--wx "$HOME/.local/bin/wx"**。

**如果是第一次搭 wx-cli，安装命令本身不会初始化微信。** 如果 wx 无法读取已授权的本机账号，请先确认当前微信版本与 wx-cli 的兼容性。Mac 微信的首次初始化、系统权限、微信升级后的兼容性均未使用实际账号验证。包内脚本不会修改微信签名、系统安全设置或现有配置。读不到真实消息时暂停，演示能打开和技能能安装都不能代替这一步。

## 三、装 Codex 技能

仍在解压目录运行：

    python3 ./install_skill.py

默认安装到 **~/.codex/skills/wechat-group-daily**；如果设置了 **CODEX_HOME**，则使用其 **skills** 子目录。自定义路径可用 **--skills-dir "/你的/技能目录"**。已有同名技能时会停止并保留原文件。

重新打开 Codex，在新对话里发送下面的指令：

> 用 wechat-group-daily 技能生成「实际微信群名」在 YYYY-MM-DD 的单群真实日报。先读取本机 wx-cli 消息。输出 HTML 和 Markdown 到本机。先不要读取头像。没有真实消息就告诉我读取失败，不要用演示补齐。

有需要时，在指令里补充 wx 的绝对路径。这个 Mac 包的采集脚本也会在 PATH 找不到 wx 时检查 **~/.local/bin/wx**。

## 四、真实日报验收

1. 抽查命令返回非零条数，日期和群名与预期一致。
2. Codex 给出本机 HTML 和 Markdown 的实际文件路径。打开 HTML，确认上方没有「演示数据」，日期和群名正确。
3. 在群聊精华点开一条「查看原消息出处」，与 Mac 微信里那条消息核对时间和内容。再打开 Markdown，核对同一条主题。
4. 后续若想显示头像，给 Codex 所用的 Python 环境安装 **Pillow** 和 **pycryptodome**，并在生成日报时要求使用本机缓存。Mac 头像库兼容性未实测，缺失时显示昵称首字。

**验证范围**：本包区分合成数据烟测和真实微信验收。Apple Silicon 真机登录微信后的读库、首次初始化与头像均未实测。生成的真实日报留在本机，公开展示请使用附带演示。
