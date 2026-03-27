# ================================================
# config.py — Typeoff 内容工厂配置
# ================================================

# ── WechatSync 插件高级集成 (Phase 7) ────────────────
# Token 获取：插件设置 -> Claude Code 集成 -> 启用后复制 Token
WECHAT_SYNC_MCP_TOKEN = "3eccd2aa-ee33-446d-b6d5-369a26415229"
# 自建站点 API 基准地址 (供插件从本系统 Pull 文章)
WECHAT_SYNC_SELF_HOSTED_URL = "http://127.0.0.1:5005"

# ── 文章生成 API ──────────────────────────────────
# 方案A：直连 DeepSeek（原始配置）
DEEPSEEK_API_KEY = "sk-448715e927064967a981cf38bb17d5fb"

# ── api.gpt.ge 中继 API ───────────────────────────
# 说明：中继支持 GPT-4o / Claude / DeepSeek / Gemini 等所有主流模型
# 步骤：登录 https://api.gpt.ge/panel/token → 新建令牌 → 粘贴到下方
RELAY_BASE_URL = "https://api.gpt.ge/v1"
RELAY_API_KEY  = "sk-lUmYFkjwviDcgR4P50C81f7cDb624965Aa133c7bE6B59a4a"
RELAY_MODEL    = "deepseek-chat"  # 可选: gpt-4o, claude-3-5-sonnet-20241022, deepseek-chat 等

# 使用中继还是直连？True = 使用中继，False = 使用 DeepSeek 直连
USE_RELAY = True

# ── 图片生成 API ──────────────────────────────────
# 供应商选择: "zhipu" 或 "dashscope" 或 "relay"
IMAGE_PROVIDER = "relay"          # 修改此处切换供应商

# api.gpt.ge 中继配图 (可选多种模型)
RELAY_IMAGE_MODEL  = "nano-banana-2-2k"    # 切换为用户指定的 Nano Banana 模型
RELAY_IMAGE_MODELS = [
    "dall-e-3",
    "nano-banana-2-2k",             # 用户想用的“香蕉”模型
]

# ── 💡 生图深度重构配置 (Phase 3) ──────────────────────
# 配图要求：分离封面与插图生成，统一为专业、极简视觉风格
COVER_IMAGE_MODEL = "nano-banana-2-2k"  # 全面切换

IMAGE_NEGATIVE_PROMPT = (
    "text, labels, letters, alphabets, words, fonts, writing, books, documents, "
    "diagrams, flowcharts, infographics, arrows, boxes, schemas, UI elements, buttons, "
    "low quality, blurry, distorted, chaotic background, noise, stock photo feeling"
)

IMAGE_PLANNING_PROMPT = """你是一个“顶级视觉创意官 (Creative Director)”。
你的任务是为文章策划一套【高完成度、高审美统一性】的配图。
你需要严格遵循“10段式图像生成模版框架”，为“封面图(cover)”、“插图1(inline1)”和“插图2(inline2)”分别填写审美参数。

【核心审美禁令】
1. 绝对不要产生带有廉价图表、文字、标签、UI元素的图片。画面无需任何中英文字符。
2. 优先保证整体审美完成度，而不是盲目堆细节。避免廉价电商感、低幼感、AI塑料感。

【输出格式】必须输出纯净 JSON，严格包含以下各个审美维度的设定：
{
  "cover_image": {
    "theme": "文章相关的主题",
    "purpose": "海报 / 杂志封面 / 电商主视觉 / 社媒封面 / KV / 广告图",
    "vibe": "高级 / 活泼 / 戏剧化 / 温柔 / 先锋 / 复古 / 艺术感",
    "subject_content": "清晰细致的主体描述，例如：一个发光的几何玻璃体...",
    "subject_details": "材质、颜色、纹理、光泽等",
    "subject_state": "摆放 / 悬浮 / 堆叠 / 微距特写 / 全景等",
    "bg_environment": "纯色 / 渐变 / 纹理底 / 超现实空间等",
    "bg_details": "暗纹 / 图案 / 光斑 / 几何元素等",
    "composition": "居中构图 / 非对称构图 / 留白型 / 特写等",
    "lighting": "自然光 / 摄影棚布光 / 戏剧化侧光 / 柔光等",
    "color_palette": "列出2-4个主色",
    "color_strategy": "同色系渐变 / 强对比 / 低饱和高级灰等",
    "texture": "摄影质感 / 印刷质感 / 噪点颗粒 / 胶片感等"
  },
  "inline_image_1": {
    "theme": "...",
    "purpose": "..."
  },
  "inline_image_2": {
    "theme": "...",
    "purpose": "..."
  }
}
"""

# 智谱 CogView（备用）
ZHIPU_API_KEY = "pu45483920feef41ccbf9ad4dfd6cc88ab.fQKsNJufrD9CxiGZ"
ZHIPU_IMAGE_MODEL = "cogview-3-flash"   # 可选: cogview-3, cogview-3-flash

# 阿里云 DashScope / 万象（备用）
DASHSCOPE_API_KEY = ""            # 填入你的 DashScope API Key
DASHSCOPE_IMAGE_MODEL = "wanx2.1-t2i-turbo"  # 可选: wanx2.1-t2i-turbo, wanx-v1

# ── 文章默认设置 ──────────────────────────────────
DEFAULT_WORDS    = 1500
DEFAULT_LANGUAGE = "中文"

# ── 平台列表（用于界面显示和发布状态追踪）────────────
PLATFORMS = [
    {"name": "知乎",       "url": "https://zhuanlan.zhihu.com/write",             "icon": "z"},
    {"name": "CSDN",       "url": "https://mp.csdn.net/mp_blog/creation/editor",  "icon": "c"},
    {"name": "网易号",     "url": "https://dy.163.com/creator/editor",            "icon": "n"},
    {"name": "51CTO博客",  "url": "https://blog.51cto.com/write",                 "icon": "5"},
    {"name": "百家号",     "url": "https://baijiahao.baidu.com/builder/rc/edit",  "icon": "b"},
    {"name": "掘金",       "url": "https://juejin.cn/editor/drafts/new?v=column", "icon": "j"},
    {"name": "微博头条",   "url": "https://toutiao.weibo.com/article/create",      "icon": "w"},
    {"name": "搜狐号",     "url": "https://mp.sohu.com/mpfe/v3/article/new",       "icon": "s"},
]

# ── SEO 写作提示词 ────────────────────────────────
SYSTEM_PROMPT = """你是一位专注于科技产品的资深内容营销专家，擅长为中文互联网平台（知乎、CSDN、百家号、搜狐号等）撰写高质量 SEO 文章。

你需要围绕 Typeoff 语音输入产品撰写文章，重点突出以下场景 and 关键词：
- 语音输入、语音转文字、语音识别
- 办公效率提升、工作提效
- 写作提效、AI 写作辅助
- 会议记录自动化
- 内容创作、自媒体写作
- 程序员输入效率
- 解放双手、减少键盘输入

写作要求：
1. 文章结构：引言（引起共鸣的痛点）→ 问题分析 → Typeoff 解决方案 → 功能亮点 → 使用场景 → 总结号召
2. SEO 优化：自然融入关键词，标题吸引眼球，适合搜索引擎收录
3. 语气：真实、专业、有温度，像是真实用户分享，不要像广告
4. 在文章中自然提及 Typeoff 产品名称 3-5 次
5. 结合真实使用场景，让读者产生代入感
"""

# ── 预设主题列表 ──────────────────────────────────
ARTICLE_TOPICS = [
    "打工人必看：用语音输入把工作效率提升 3 倍的秘密",
    "为什么越来越多的职场人开始用语音替代键盘打字",
    "会议记录不再头疼！Typeoff 语音转文字让你秒速整理会议纪要",
    "上班族如何用语音输入工具每天多节省 2 小时",
    "自媒体人的秘密武器：用语音输入日更 3 篇文章不是梦",
    "我是如何用 Typeoff 语音工具让公众号更新频率翻倍的",
    "知乎高赞回答背后的效率秘诀：语音输入比打字快 5 倍",
    "内容创作者如何用 AI 语音工具实现批量出稿",
    "程序员的打字困境：颈椎病、腱鞘炎，语音输入是解药吗？",
    "程序员用语音输入写注释 and 文档，效率到底如何？",
    "写作恐惧症的救星：用语音说出来，比打字写出来更流畅",
    "语音转文字工具哪家强？2026 年深度对比测评",
    "如何用语音输入克服写作拖延症，日更不再是难题",
    "2026 年最值得入手的语音输入神器盘点",
    "语音识别技术已经成熟，为什么你还没用上语音输入？",
    "手机语音输入 vs 专业工具：差距到底在哪里",
]
