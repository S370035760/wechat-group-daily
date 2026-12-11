# 微信群聊周报

1. 识别准确群名与日期区间。默认最近七个完整日，除非用户另有指定。使用现有 wx-cli 配置，本机未同步的消息无法读取。
2. 用同一日期范围执行采集、草稿和渲染。日期包含首尾两天。以下路径可按任务目录替换。

       python scripts/collect.py --chat "群名" --start-date 2026-12-01 --end-date 2026-12-07 --work-dir work/weekly
       python scripts/prepare.py --input work/weekly/messages.json --output work/weekly/draft.json

3. 阅读区间内消息并填写草稿。沿用 [SKILL.md](../SKILL.md) 的主题、出处和画像结构。每条出处保留原始群 ID、消息编号和准备脚本里的时间，用于渲染时核对。保留草稿的 period 字段。把建议与已经证实的结论分开。日期没有本机记录、消息分片有缺失或读取失败时，在周报说明。周报页面和 Markdown 引用展示日期、成员和必要文字，隐藏消息编号。
4. 检查 Python 环境已安装 Playwright。长图使用本机 Edge、Chrome 或 Playwright Chromium，可用 --browser-executable 指定安装路径。

       python -m pip install playwright
       python -m playwright install chromium
       python scripts/render.py --archive work/weekly/messages.json --draft work/weekly/draft.json --output-dir outputs

5. 交付独立 HTML、Markdown，以及每个群的群聊精华和群友画像 PNG。打开 HTML 确认日期、条数、切换按钮、出处与图片正常。周报使用昵称首字，长图内的出处保持折叠。仅需 HTML 和 Markdown 时才使用 --no-long-images。避免把实际消息、微信头像、生成报告或配置发布到公共仓库。
