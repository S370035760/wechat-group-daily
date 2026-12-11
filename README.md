# 微信群聊日报 · WeChat Group Daily

**[下载 v4.1 技能 ZIP（日报与周报）](https://github.com/S370035760/wechat-group-daily/releases/download/v4.1/wechat-group-daily-v4.1.zip)**

**[打开在线演示](https://s370035760.github.io/wechat-group-daily/)** · **[下载 v4 技能 ZIP](https://github.com/S370035760/wechat-group-daily/releases/download/v4/wechat-group-daily-v4.zip)**

**[下载 Mac 预览版 ZIP（Apple Silicon）](https://github.com/S370035760/wechat-group-daily/releases/download/v4-macos-preview.1/wechat-group-daily-v4-macos-preview.zip)** · 真实微信读库还没实测；首次初始化和头像缓存也待 Mac 实机验收。

在线演示无需登录，使用虚构数据。

**周报已加入当前源码。** 指定群名与起止日期即可通过技能生成同版式的 HTML、Markdown 和长图。旧 v4 Release 压缩包仍是发布时的版本。[虚构周报 HTML 文件](demo/weekly.html) · [群聊精华长图](demo/weekly-essence.png) · [群友画像长图](demo/weekly-portraits.png) · [使用说明](wechat-group-daily/references/weekly.md)

把已有的本机微信群记录整理成一份支持搜索、切换群和核对出处的日报。适用于 Codex 技能。

- **每日总览**：看消息量、活跃群、时段分布和跨群重点。
- **群聊精华**：按主题看当天主线、参与者、待解问题和发言排行。
- **群友画像**：记录成员当天的具体贡献，可展开原消息。
- **详细日报**：查资料、统计和出处，也可导出 Markdown。

![每日总览预览](demo/overview.png)

## 体验与使用

打开 [demo/index.html](demo/index.html) 查看合成数据演示，下载到本机后可直接用浏览器打开。该页面使用虚构记录与昵称首字。

将 [wechat-group-daily](wechat-group-daily) 文件夹放进 Codex 技能目录。在已配置 wx-cli 的机器上，对 Codex 说「用微信群聊日报技能生成昨天某某群的日报」。见 [SKILL.md](wechat-group-daily/SKILL.md)。

生成器默认读取本机已有的微信头像缓存，按账号标识匹配后嵌入 HTML。头像功能需要 Pillow，读取加密缓存还需要 pycryptodome，并使用机器上已有的 wx-cli 配置。缺少头像时显示昵称首字；可以用 --no-avatars 关闭。生成好的 HTML 可离线打开。

GitHub 仓库只需发布源码与 demo。实际生成的日报可能包含群消息原文和群友头像，请保存在本机。
