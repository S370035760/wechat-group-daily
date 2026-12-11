---
name: wechat-group-daily
description: 根据用户授权的本地微信群消息生成日报与指定日期范围周报，包括可搜索的 HTML 阅读页、单群摘要、活跃排行、时段分布、本机微信头像及 Markdown。用于微信群日报、周报或群聊信息整理，不处理自动回复或发送消息。
---

# 微信群聊日报

按用户指定日期、群和输出位置整理。未指定日期时默认用户本地时区的昨天，未指定群时读取最近会话索引中当天可能活跃的所有群。统计基于本机已有记录，不能代表服务器全部消息。日终日报不应把当日部分数据称为全天。

## 周报或指定日期范围

用户给出群名和起止日期、或要求周报时，按 [周报流程](references/weekly.md) 读取整个区间并生成同版式 HTML、Markdown 和群聊精华／群友画像长图。结束日包含在统计内。未指定范围的周报默认使用用户本地时区最近七个完整日。

## 收集

1. 查找已配置的 `wx` CLI 和本机微信账号；优先使用既有配置。不要运行可能覆盖已有密钥的 `wx init`，也不要在工具输出、技能目录或交付件中暴露密钥。
2. 在任务专用 `work/` 和 `outputs/` 创建目录。运行 `python <skill>/scripts/collect.py --date YYYY-MM-DD --work-dir <work>`；可用 `--wx <wx.exe>`、`--chat <群名或群ID>` 多次限定群、`--timezone Asia/Shanghai` 调整。脚本读取指定日及前一日的本地消息，保留原始 JSON 以便核对。`sessions` 只能发现当前索引内的群，因此标明范围；查询失败、未知分片、分页或数据异常要在成品中说明。
3. 微信本地数据库或 CLI 不可用时，先诊断配置和权限。不要伪造群、日期、计数或消息。历史消息若没有获得本机记录，直接说明局限。

## 编写

读取 `<work>/messages.json`，逐群查阅足够多的消息及前后文，完成语义归纳。使用 `python <skill>/scripts/prepare.py --input <work>/messages.json --output <work>/draft.json` 生成有真实统计但摘要留空的草稿；这不是已完成日报。填充草稿中的 `overview`、各群 `summary`、`intro`、`topics`、总览 `highlights`、`featured` 和 `followups`。禁止用关键词计数代替阅读和主题归纳。每个主题的 `sources` 至少指定一条当日真实消息的群 ID、`localId` 和 `time`，渲染时会用原始数据补全发送者与原文并校验唯一性。

重点写讨论、项目进展、资料、明确需求、活动和待确认事项；保留发布者归属及状态，避免把成员观点、促销和传闻写成事实。过滤重复、闲聊和邀请码；精简个人隐私。附件正文、图片和音视频没有解析时只写已知的标题、占位或文件名。对只有不可读占位的群设置 `limited: true`，明确内容不足。链接仅使用原消息中的网址或清楚注明由原消息跳转得来的落地页，不擅自打开或分享私人群内容。

每个群在日报正文之外增加两个切换页：群聊精华（核心话题、未解决问题、发言 TOP 10）和群友画像（代表性群友的当天角色与具体贡献）。消息数量、活跃人数与排行由脚本计算：只用可识别 `sender_username` 的非系统消息统计人数和排行；无法识别发送者的消息单独注明。

精华页可以另填 `featureHeadline` 和 `featureStory`。标题写当天最值得知道的一件事；主线用两三句串联确有联系的进展，给出关键时间、具体产出或讨论转折。主题卡用简洁标题和事实摘要交代讨论结果。画像优先选择贡献不同的成员，材料充足时给每人写一至两条带具体细节的贡献，少量消息的群按实际情况选取，不凑人数。

阅读上下文确定各群的 `openQuestions` 和 `portraits`，不足时留空并显示说明；角色称谓只描述当天可见的行为，不推断性格、职业或身份。每条贡献至少引用该成员当天在该群发送的一条消息；未解决问题应结合后续消息判断并标明时间范围。

草稿字段格式：每个 `topics`、`highlights`、`followups`、`openQuestions` 的条目均为 `{"title":"标题","text":"经整理的内容","kind":"讨论","sources":[{"groupId":"群ID","localId":123,"time":"YYYY-MM-DD HH:MM"}]}`；`kind` 可省略。每个群友画像为 `{"senderId":"原消息 sender_username","role":"当天贡献标签","contributions":[{"text":"事实描述","sources":[{"groupId":"群ID","localId":123,"time":"YYYY-MM-DD HH:MM"}]}]}`。`featured` 为 `{"title":"资料名称","kind":"资源","url":"原消息网址，可省略","source":{"groupId":"群ID","localId":123,"time":"YYYY-MM-DD HH:MM"}}`。以真实消息替换示例值；全部条目来自当日；`overview` 是文字段落数组。

## 输出

运行 `python <skill>/scripts/render.py --archive <work>/messages.json --draft <work>/draft.json --output-dir <outputs>`。生成独立 HTML（左侧搜索与单群切换、总览、统计、活跃排行、24 小时分布、原消息出处、Markdown 导出）及 Markdown。页面将选取的群消息原文嵌入本地文件，属于私人数据；不要上传 GitHub、公开网站或发给他人，除非用户明确授权具体接收方。

HTML 默认从现有 wx-cli 配置对应的本机微信头像库读取，按微信账号标识匹配话题参与者、发言榜和群友画像。仅嵌入报告里显示的成员头像，图片离线可用；缓存缺失时回退到昵称首字，必要时用 `--no-avatars` 关闭，或用 `--wx-config <配置文件>` 指定已有的 wx-cli 配置。读取加密缓存需要 Python 的 Pillow 和 pycryptodome，并依赖已经可用的本地 wx-cli 配置；缺少依赖或缓存时日报仍会生成。终端的 `avatars` 字段给出匹配数量与状态。程序不访问外部头像网址。


检查生成的日期、总数、群数、失败和时区说明，确保未完成的摘要不会被渲染；有浏览器时预览桌面和手机排版。交付 HTML 和 Markdown 的绝对路径。定时生成属于独立操作，只有用户明确要求定时才配置自动化；下载链接、日期切换等控件须与实际能力一致。
