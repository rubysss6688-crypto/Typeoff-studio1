#!/usr/bin/env python3
"""
Typeoff 内容工厂 — Flask Web 后端 v3
python3 app.py → http://localhost:5000
"""
import os, sys, json, re, hashlib, urllib.request, requests, markdown, time, base64, io, zipfile
from openai import OpenAI
from typing import Optional, Dict, Any
from datetime import datetime
from pathlib import Path
from flask import Flask, render_template, request, Response, jsonify, send_from_directory, send_file
from PIL import Image

# ── 路径 ──────────────────────────────────────────
BASE_DIR     = Path(__file__).parent
ARTICLES_DIR = BASE_DIR / "articles"
IMAGES_DIR   = BASE_DIR / "images"
CONFIG_DIR   = BASE_DIR / "config"
ARTICLES_DIR.mkdir(exist_ok=True)
IMAGES_DIR.mkdir(exist_ok=True)

sys.path.insert(0, str(CONFIG_DIR))
from config import (
    DEEPSEEK_API_KEY,
    RELAY_BASE_URL, RELAY_API_KEY, RELAY_MODEL, USE_RELAY, RELAY_IMAGE_MODEL,
    ZHIPU_API_KEY, ZHIPU_IMAGE_MODEL,
    DASHSCOPE_API_KEY, DASHSCOPE_IMAGE_MODEL,
    IMAGE_PROVIDER,
    DEFAULT_WORDS, SYSTEM_PROMPT, ARTICLE_TOPICS, PLATFORMS,
    IMAGE_PLANNING_PROMPT, IMAGE_NEGATIVE_PROMPT, COVER_IMAGE_MODEL
)

app = Flask(__name__)

# ═══════════════════════════════════════════════════
#  图片引擎抽象层
# ═══════════════════════════════════════════════════

class ImageError(Exception):
    """Structured image generation error with a category."""
    def __init__(self, msg: str, category: str = "unknown"):
        super().__init__(msg)
        self.category = category   # missing_key | no_balance | bad_model | api_error | network


def _categorize_error(raw: str) -> str:
    """Map raw exception message → error category string."""
    s = raw.lower()
    if any(k in s for k in ("authentication", "auth", "401", "invalid", "api key", "access denied", "身份验证")):
        return "missing_key"
    if any(k in s for k in ("balance", "quota", "credit", "insufficient", "余额", "欠费", "limit")):
        return "no_balance"
    if any(k in s for k in ("model", "not found", "does not exist", "404", "invalid model")):
        return "bad_model"
    if any(k in s for k in ("timeout", "connect", "network", "unreachable", "connection")):
        return "network"
    return "api_error"


def _category_to_zh(cat: str) -> str:
    return {
        "missing_key": "❌ API Key 无效或未配置，请在 config.py 中填写正确的密钥",
        "no_balance":  "💳 账户余额不足，请充值后重试",
        "bad_model":   "🤖 模型名称有误，请检查 config.py 中的 IMAGE_MODEL 配置",
        "network":     "🌐 网络连接失败，请检查网络或稍后重试",
        "api_error":   "⚠️ API 返回错误，请稍后重试",
        "unknown":     "❓ 未知错误，请查看终端日志",
    }.get(cat, "❓ 未知错误")


def _download_image(url: str, suffix: str) -> str:
    """Download from URL → local /images/ folder, return local path like /images/xxx.jpg"""
    ts    = datetime.now().strftime("%Y%m%d_%H%M%S")
    h     = hashlib.md5(url.encode()).hexdigest()[:6]
    fname = f"{ts}_{suffix}_{h}.jpg"
    fpath = IMAGES_DIR / fname
    urllib.request.urlretrieve(url, fpath)
    return f"/images/{fname}"


def _save_b64_image(b64_string: str, suffix: str) -> str:
    """Decode base64 string → local /images/ folder, return local path."""
    ts    = datetime.now().strftime("%Y%m%d_%H%M%S")
    # 使用前100位生成哈希以防冲突
    # [Phase 26] 确保 b64_string 为字符串再切片
    h     = hashlib.md5(str(b64_string)[:100].encode()).hexdigest()[:6]
    fname = f"{ts}_{suffix}_{h}.jpg"
    fpath = IMAGES_DIR / fname
    with open(fpath, "wb") as f:
        f.write(base64.b64decode(b64_string))
    return f"/images/{fname}"


def _apply_editorial_framework(image_path_relative: str):
    """
    [Phase 25] Typeoff Horizontal Editorial Header Framework v1
    在文章封面图 (Cover) 右下角叠印官方 Horizontal Logo。
    """
    try:
        abs_path = BASE_DIR / image_path_relative.lstrip('/')
        if not abs_path.exists(): return
        
        # 1. 打开原图
        img = Image.open(abs_path).convert("RGBA")
        width, height = img.size
        
        # 2. 打开官方 Logo
        logo_path = BASE_DIR / "static" / "brand" / "logo_horizontal.png"
        if not logo_path.exists():
            print(f"  [FRAMEWORK] Warning: Logo not found at {logo_path}")
            return
            
        logo = Image.open(logo_path).convert("RGBA")
        lw, lh = logo.size
        
        # 3. 计算 Logo 缩放 (宽度占背景的 15%-18%)
        target_lw = int(width * 0.18)
        target_lh = int(lh * (target_lw / lw))
        logo = logo.resize((target_lw, target_lh), Image.Resampling.LANCZOS)
        
        # 4. 计算位置 (右下角，4% 边距)
        margin = int(width * 0.04)
        pos = (width - target_lw - margin, height - target_lh - margin)
        
        # 5. 叠印
        img.paste(logo, pos, logo)
        
        # 6. 转回 RGB 并保存 (覆盖原图)
        final_img = img.convert("RGB")
        final_img.save(abs_path, "JPEG", quality=95)
        print(f"  [FRAMEWORK] Applied Typeoff v1 to {image_path_relative}")
        
    except Exception as e:
        print(f"  [FRAMEWORK ERROR] {e}")


def gen_image_zhipu(prompt: str, suffix: str, size: str = "1344x768") -> str:
    """Generate via Zhipu CogView. Returns local path. Raises ImageError on failure."""
    key = ZHIPU_API_KEY.strip()
    if not key or "在这里" in key:
        raise ImageError("智谱 API Key 未配置", "missing_key")
    try:
        from zhipuai import ZhipuAI
        client = ZhipuAI(api_key=key)
        res    = client.images.generations(
            model=ZHIPU_IMAGE_MODEL,
            prompt=prompt,
            size=size,
        )
        remote_url = res.data[0].url
        path = _download_image(remote_url, suffix)
        if suffix == "cover": _apply_editorial_framework(path)
        return path
    except ImageError:
        raise
    except Exception as e:
        cat = _categorize_error(str(e))
        raise ImageError(f"智谱图片生成失败: {e}", cat) from e


def gen_image_dashscope(prompt: str, suffix: str, size: str = "1344*768") -> str:
    """Generate via Alibaba DashScope Wanxiang. Returns local path. Raises ImageError on failure."""
    key = DASHSCOPE_API_KEY.strip()
    if not key:
        raise ImageError("DashScope API Key 未配置", "missing_key")
    try:
        import dashscope
        from dashscope import ImageSynthesis
        dashscope.api_key = key
        rsp = ImageSynthesis.call(
            model=DASHSCOPE_IMAGE_MODEL,
            prompt=prompt,
            n=1,
            size=size,
        )
        if rsp.status_code != 200:
            raise Exception(f"status={rsp.status_code} msg={rsp.message}")
        remote_url = rsp.output.results[0].url
        path = _download_image(remote_url, suffix)
        if suffix == "cover": _apply_editorial_framework(path)
        return path
    except ImageError:
        raise
    except Exception as e:
        cat = _categorize_error(str(e))
        raise ImageError(f"DashScope 图片生成失败: {e}", cat) from e


def gen_image_relay(prompt: str, suffix: str, size: str = "1024x1024", model: Optional[str] = None) -> str:
    """Generate via Relay API (DALL-E/Flux etc). Returns local path. Raises ImageError."""
    key = RELAY_API_KEY.strip()
    if not key:
        raise ImageError("中继 API Key 未配置", "missing_key")
    
    target_model = model or RELAY_IMAGE_MODEL
    try:
        # [Phase 24] 鉴于 Nano Banana 可能响应较慢，将超时上限拉伸至 180s
        client = OpenAI(api_key=key, base_url=RELAY_BASE_URL, timeout=180.0)
        res = client.images.generate(
            model=target_model,
            prompt=prompt,
            size=size,
            n=1
        )
        
        # [Phase 24] 处理某些模型（如 Banana）不返回 URL 而是 None 的情况
        item = res.data[0]
        remote_url = getattr(item, 'url', None)
        
        if not remote_url:
            # 尝试获取 base64 (某些模型返回 b64_json)
            b64 = getattr(item, 'b64_json', None)
            if b64:
                print("  [DEBUG] Using b64_json for image content.")
                path = _save_b64_image(b64, suffix)
                if suffix == "cover": _apply_editorial_framework(path)
                return path
            raise ImageError(f"API 返回了空 URL 且无 Base64 数据: {item}", "api_error")
            
        print(f"  [DEBUG] API Success URL: {remote_url}")
        path = _download_image(remote_url, suffix)
        if suffix == "cover": _apply_editorial_framework(path)
        return path
    except ImageError:
        raise
    except Exception as e:
        # [Phase 18] 智能容错：如果是模型无权访问 (403/无权使用)，自动尝试默认模型
        from config import RELAY_IMAGE_MODEL as DEFAULT_MODEL
        err_msg = str(e)
        if model and model != DEFAULT_MODEL and ("无权" in err_msg or "403" in err_msg or "Model not found" in err_msg):
            print(f"  [RETRY] 模型 {model} 授权失败/不存在，自动尝试默认模型 {DEFAULT_MODEL}...")
            return gen_image_relay(prompt, suffix, size, model=DEFAULT_MODEL)
            
        cat = _categorize_error(err_msg)
        print(f"  [REPLAY ERROR] {err_msg}")
        raise ImageError(f"中继图片生成失败: {e}", cat) from e


def gen_image(prompt: str, suffix: str, ratio: str = "cover", model: Optional[str] = None) -> Dict[str, Any]:
    """
    Unified image generator. Returns dict:
      {"ok": True,  "path": "/images/..."}
      {"ok": False, "category": "...", "message": "...（中文）"}
    """
    size_zhipu     = "1344x768" if ratio == "cover" else "1024x768"
    size_dashscope = "1344*768" if ratio == "cover" else "1024*768"
    # Relay size logic (More careful)
    target_model = model or RELAY_IMAGE_MODEL
    if "dall-e-3" in target_model.lower():
        size_relay = "1792x1024" if ratio == "cover" else "1024x1024"
    else:
        # For Flux/SD models in relay, 1024x1024 is the most compatible default
        size_relay = "1024x1024"
        
    print(f"[DEBUG] Generating image: provider={IMAGE_PROVIDER}, model={target_model}, size={size_relay}, ratio={ratio}")

    try:
        if IMAGE_PROVIDER == "dashscope":
            path = gen_image_dashscope(prompt, suffix, size_dashscope)
        elif IMAGE_PROVIDER == "relay":
            path = gen_image_relay(prompt, suffix, size_relay, model=model)
        else:
            path = gen_image_zhipu(prompt, suffix, size_zhipu)
        return {"ok": True, "path": path}
    except ImageError as e:
        print(f"[IMAGE ERROR][{e.category}] {e}")
        # [Debugging] 对 api_error 和 unknown 类别，注入原始报错信息辅助用户排查
        msg = _category_to_zh(e.category)
        if e.category in ["api_error", "unknown"]:
            msg = f"{msg} (原信息: {e.args[0]})"
        return {"ok": False, "category": e.category, "message": msg}
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"[IMAGE ERROR][unknown] {e}")
        return {"ok": False, "category": "unknown", "message": _category_to_zh("unknown")}


# ═══════════════════════════════════════════════════
#  文章生成
# ═══════════════════════════════════════════════════

def _get_llm_client():
    """Return (client, model_name) — uses relay if configured, else DeepSeek direct."""
    if USE_RELAY and RELAY_API_KEY.strip():
        return OpenAI(api_key=RELAY_API_KEY, base_url=RELAY_BASE_URL), RELAY_MODEL
    return OpenAI(api_key=DEEPSEEK_API_KEY, base_url="https://api.deepseek.com"), "deepseek-chat"


def gen_article(client, topic: str, words: int, model: str = "deepseek-chat") -> str:
    res = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user",   "content": (
                f"写一篇标题为【{topic}】的 SEO 文章，要求：\n"
                f"1. 约 {words} 字，Markdown 格式\n"
                "2. 结构：引言（共鸣痛点）→ 问题分析 → Typeoff 解决方案 → 使用场景 → 总结\n"
                "3. 自然融入关键词，提及 Typeoff 3-5 次，真实用户视角"
            )}
        ]
    )
    return res.choices[0].message.content


def gen_seo(client, topic: str, content: str, model: str = "deepseek-chat") -> dict:
    res = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "你是 SEO 专家，根据文章内容生成 SEO 元数据"},
            {"role": "user",   "content": (
                f"文章标题：{topic}\n文章摘要：{content[:500]}\n\n"
                "请生成 JSON 格式的 SEO 元数据，包含：\n"
                '{"seo_title":"(60字以内，含核心关键词)","meta_description":"(120字以内，含转化引导)",'
                '"keywords":["关键词1","关键词2","关键词3","关键词4","关键词5"],"reading_time":"X 分钟"}'
            )}
        ]
    )
    text = res.choices[0].message.content
    m = re.search(r'\{.*\}', text, re.DOTALL)
    if m:
        try:
            return json.loads(m.group())
        except Exception:
            pass
    return {"seo_title": topic, "meta_description": "", "keywords": [], "reading_time": "5 分钟"}


def _insert_images_into_md(content: str, image_paths: list) -> str:
    """Insert inline images after h2 headings in Markdown."""
    lines = content.split("\n")
    h2_idxs = [i for i, l in enumerate(lines) if l.startswith("## ")]
    result  = list(lines)
    offset  = 0
    for n, path in enumerate(image_paths):
        if n < len(h2_idxs):
            pos = int(h2_idxs[n]) + int(offset) + 2
            result.insert(pos, f"\n![插图{n+1}]({path})\n")
            offset = int(offset) + 1
    return "\n".join(result)


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


# ═══════════════════════════════════════════════════
#  Flask 路由
# ═══════════════════════════════════════════════════

@app.route("/api/generate", methods=["POST"])
def api_generate():
    body  = request.json or {}
    topic = body.get("topic", "").strip()
    words = int(body.get("words", DEFAULT_WORDS))

    if not topic:
        return jsonify({"error": "主题不能为空"}), 400

    def stream():
        try:
            ds, llm_model = _get_llm_client()

            # Step 1 — Article (Streaming [Phase 28])
            yield sse("progress", {"step": 1, "msg": f"AI 正在实时创作文章（{llm_model}）…"})
            
            content = ""
            # 注意：此处直接从脚本层获取生成器
            from scripts.generate_article import generate_article as stream_gen
            for chunk in stream_gen(topic, words):
                content += chunk
                yield sse("article_chunk", {"delta": chunk})

            # Step 2 — SEO
            yield sse("progress", {"step": 2, "msg": "生成 SEO 元数据…"})
            seo = gen_seo(ds, topic, content, model=llm_model)

            # Step 3 — Save Text Version
            yield sse("progress", {"step": 3, "msg": "保存纯文字草稿…"})
            ts        = datetime.now().strftime("%Y%m%d_%H%M")
            safe_name = re.sub(r'[^\w\u4e00-\u9fff]', '_', topic)[:40]
            fname     = f"{ts}_{safe_name}.md"

            md_full  = f"# {topic}\n\n"
            # [Phase 19] metadata is no longer stored in body text to avoid clutter
            md_full += content

            (ARTICLES_DIR / fname).write_text(md_full, encoding="utf-8")

            yield sse("done", {
                "filename": fname,
                "content":  content,
                "seo":      seo,
            })

        except Exception as e:
            yield sse("error", {"msg": str(e)})

    return Response(stream(), mimetype="text/event-stream",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.route("/api/image/prompts", methods=["POST"])
def api_image_prompts():
    body = request.json or {}
    content = body.get("content", "")
    cover_prompt = body.get("cover_prompt", "").strip()
    
    ds, llm_model = _get_llm_client()
    
    # Style Diversity Injector (Phase 23)
    styles = [
        "1. 丝网印极繁海报风",
        "2. 高端美食杂志封面风",
        "3. 奢侈品牌广告大片风",
        "4. 新复古编辑海报风",
        "5. 日系生活方式杂志风",
        "6. 超现实静物艺术摄影风",
        "7. 包豪斯现代主义海报风",
        "8. Y2K未来糖感商业视觉风",
        "9. 法式拼贴编辑风",
        "10. 东方版画节气美学风"
    ]
    import random
    selected_style = random.choice(styles)
    
    # [ACTION] REAL Vision Analysis
    ref_image = body.get("ref_image")
    style_hint = ""
    if ref_image:
        # Extract filename from path /images/xxx
        fname = ref_image.split("/")[-1]
        fpath = IMAGES_DIR / fname
        if fpath.exists():
            try:
                # Use Relay API to analyze image (Vision)
                with open(fpath, "rb") as image_file:
                    base64_image = base64.b64encode(image_file.read()).decode('utf-8')
                
                vision_res = requests.post(
                    f"{RELAY_BASE_URL}/chat/completions",
                    headers={"Authorization": f"Bearer {RELAY_API_KEY}", "Content-Type": "application/json"},
                    json={
                        "model": "gpt-4o-mini", # Use a vision-capable model
                        "messages": [
                            {
                                "role": "user",
                                "content": [
                                    {"type": "text", "text": "Describe the artistic style, color palette, lighting, and composition of this image in 50 words as a prompt for DALL-E. Focus ONLY on visual traits, no text analysis."},
                                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"}}
                                ]
                            }
                        ],
                        "max_tokens": 150
                    }
                ).json()
                style_hint = vision_res['choices'][0]['message']['content']
                print(f"  [VISION] Analysis success: {style_hint[:50]}...")
            except Exception as e:
                print(f"  [VISION] Analysis failed: {e}")
                style_hint = "Follow the palette and minimal tech aesthetic of the reference."

    # Generate Prompt using LLM
    prompt_builder_sys = IMAGE_PLANNING_PROMPT + f"\n\nCRITICAL: The artistic direction for this article should be: {selected_style}."
    if style_hint:
        prompt_builder_sys += f"\n\n[STYLE ANCHOR]: {style_hint}"
    
    user_msg = f"文章信息：\n{content[:800]}\n"
    if cover_prompt:
         user_msg += f"\n用户特别要求的视觉偏好：{cover_prompt}"
    
    if ref_image:
         user_msg += f"\n[REFERENCE] 请确保生成的图片提示词在色彩和构图上严格参考用户提供的风格基调。"
         
    res = ds.chat.completions.create(
        model=llm_model,
        messages=[
           {"role": "system", "content": prompt_builder_sys},
           {"role": "user", "content": user_msg}
        ],
        response_format={"type": "json_object"} if "gpt" in llm_model or "deepseek" in llm_model else None
    )
    
    try:
        data = json.loads(res.choices[0].message.content)
    except:
        import re
        m = re.search(r'\{.*\}', res.choices[0].message.content, re.DOTALL)
        data = json.loads(m.group()) if m else {}
        
    def build_img_prompt(img_data):
        if not img_data or not isinstance(img_data, dict): return ""
        if not img_data.get('subject_content'): return ""
        
        prompt = f"""
请根据以下要求生成一张高完成度、高审美统一性的图片。

【1. 核心任务】
主题：{img_data.get('theme', '商业/科技')}
用途：{img_data.get('purpose', 'KV')}
画幅：16:9
画面气质：{img_data.get('vibe', '高级')}

【2. 主体设定】
主体内容：{img_data.get('subject_content', '抽象的几何体或质感静物')}
主体细节：{img_data.get('subject_details', '高级材质，极致细节')}
主体状态：{img_data.get('subject_state', '悬浮呈现')}
主体要求：主体必须清晰、突出、完整，成为视觉中心，不能被背景和装饰抢走注意力。

【3. 场景与背景】
背景环境：{img_data.get('bg_environment', '纯色背景')}
背景细节：{img_data.get('bg_details', '微妙的暗纹或光影')}
空间关系：前景、中景、背景层次明确，画面有景深和空气感，不要糊成一片。

【4. 构图要求】
构图方式：{img_data.get('composition', '居中构图')}
视觉重点：第一眼先看到主体，第二眼看到局部细节辅助元素
版式要求：构图稳定，疏密有节奏，元素之间有呼吸感，不杂乱，不堆砌，不平均分布。

【5. 光影与色彩】
光线：{img_data.get('lighting', '摄影棚柔光')}
光影要求：光影自然且高级，避免廉价塑料感，避免过曝，避免脏灰。
主色调：{img_data.get('color_palette', '莫兰迪高级灰调')}
色彩策略：{img_data.get('color_strategy', '色彩克制统一')}
色彩要求：色彩统一、克制、耐看，有记忆点，不要杂色过多。

【6. 风格机制】
本次唯一主风格：{selected_style}
本次选中的风格，需要完整影响：构图, 材质表现, 色彩逻辑, 装饰元素, 整体氛围。

【7. 字体与文案排版】
是否需要文字：否 (NO TEXT AT ALL)
主标题：无
副标题/栏目文案：无
文字风格：无
排版要求：画面中绝对不要出现任何英文字母、汉字、单词或标签。完全无需文字。必须是一张纯净的插画或摄影大片。

【8. 质感要求】
质感特征：{img_data.get('texture', '顶级商业摄影质感')}
细节要求：细节丰富但不能碎，局部精致，整体统一。

【9. 审美约束】
优先保证整体审美完成度，而不是盲目堆细节。优先保证主体、版式、色彩三者统一。
避免：廉价电商感, 低幼感, AI塑料感, 素材拼贴感, 元素杂乱, 过度对称, 字体随意, 主体不清, 颜色脏乱, 过度特效, 视觉中心缺失。

【10. 输出标准】
输出一张具有传播感、设计感、商业完成度的图片。第一眼抓人，第二眼耐看，细节真实，构图成熟，风格鲜明统一。
"""
        return prompt.strip()

    cover_val = data.get("cover_image", {})
    if not isinstance(cover_val, dict): cover_val = {}
    cover_p = build_img_prompt(cover_val)
    
    inline1_val = data.get("inline_image_1", {})
    if not isinstance(inline1_val, dict): inline1_val = {}
    inline1_p = build_img_prompt(inline1_val)
    
    inline2_val = data.get("inline_image_2", {})
    if not isinstance(inline2_val, dict): inline2_val = {}
    inline2_p = build_img_prompt(inline2_val)
        
    return jsonify({
        "cover": cover_p or "Minimalist abstract workspace vector illustration",
        "inline1": inline1_p,
        "inline2": inline2_p
    })


@app.route("/api/image/generate", methods=["POST"])
def api_image_generate():
    body   = request.json or {}
    prompt = body.get("prompt", "").strip()
    # 前端传来的可能是 type 或 ratio
    ratio  = body.get("type") or body.get("ratio") or "cover"
    model  = body.get("model") # 可选的中继模型
    suffix = body.get("suffix", "img")
    
    if not prompt:
        return jsonify({"ok": False, "message": "提示词不能为空"}), 400
        
    full_prompt = f"{prompt}, {IMAGE_NEGATIVE_PROMPT}"
    res = gen_image(full_prompt, suffix, ratio, model=model)
    return jsonify(res)


@app.route("/api/article/update", methods=["POST"])
def api_article_update():
    body = request.json or {}
    filename = body.get("filename")
    cover_url = body.get("cover_url")
    inline_images = body.get("inline_images", [])
    
    if not filename: return jsonify({"error": "Missing filename"}), 400
    fpath = ARTICLES_DIR / filename
    if not fpath.exists(): return jsonify({"error": "File not found"}), 404
    
    content = fpath.read_text("utf-8")
    
    # Simple replacement strategy for inserting the cover and inline images
    # 1. Insert cover below H1 if provided
    if cover_url and "![封面图]" not in content:
        content = re.sub(r'^(# .+?\n)', f'\\1\n![封面图]({cover_url})\n', content, count=1)
        
    # 2. Insert inline images
    if inline_images:
        content = _insert_images_into_md(content, inline_images)
        
    fpath.write_text(content, encoding="utf-8")
    return jsonify({"msg": "ok", "content": content})


# ═══════════════════════════════════════════════════
#  WordPress REST API Shim (伪装成 WP 站点)
# ═══════════════════════════════════════════════════

@app.before_request
def log_and_handle_options():
    """Print requests and handle CORS preflight OPTIONS."""
    print(f"  [HTTP] {request.method} {request.path}")
    if request.method == 'OPTIONS':
        from flask import make_response
        response = make_response()
        response.headers["Access-Control-Allow-Origin"] = request.headers.get("Origin", "*")
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS, PUT, DELETE, PATCH"
        response.headers["Access-Control-Allow-Headers"] = "*"
        response.headers["Access-Control-Allow-Private-Network"] = "true"
        response.headers["Access-Control-Max-Age"] = "3600"
        return response

@app.after_request
def add_wp_headers(response):
    """Add WordPress discovery headers and CORS to all responses."""
    response.headers["X-Powered-By"] = "WordPress/Simulation"
    response.headers["Link"] = f'<{request.url_root}wp-json/>; rel="https://api.w.org/"'
    # CORS (Crucial for browser extensions and mixed content)
    response.headers["Access-Control-Allow-Origin"] = request.headers.get("Origin", "*")
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS, PUT, DELETE, PATCH"
    response.headers["Access-Control-Allow-Headers"] = "*"
    response.headers["Access-Control-Expose-Headers"] = "*"
    response.headers["Access-Control-Allow-Private-Network"] = "true"
    response.headers["Access-Control-Allow-Credentials"] = "true"
    return response

# ── Reference Image Upload ───────────────────────────
@app.route("/api/upload/reference", methods=["POST"])
def api_upload_reference():
    if 'file' not in request.files:
        return jsonify({"error": "No file"}), 400
    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "Empty filename"}), 400
    
    # Save to a temp location for stylistic reference
    ref_path = IMAGES_DIR / f"ref_{int(time.time())}_{file.filename}"
    file.save(str(ref_path))
    return jsonify({"ok": True, "path": f"/images/{ref_path.name}"})

# ── 路由兼容：多路径支持 ─────────────────────────────
@app.route("/wp-json", methods=["GET", "OPTIONS"])
@app.route("/wp-json/", methods=["GET", "OPTIONS"])
@app.route("/index.php/wp-json/", methods=["GET", "OPTIONS"])
def api_wp_root():
    """WordPress discovery root."""
    return api_wp_root_data()

# ── 路由兼容：全路径捕获器 (诊断用) ──────────────────
@app.route("/wp-json/<path:rest>", methods=["GET", "POST", "OPTIONS"])
@app.route("/index.php/wp-json/<path:rest>", methods=["GET", "POST", "OPTIONS"])
def api_wp_catchall(rest):
    print(f"  [CATCH-ALL] {request.method} /wp-json/{rest}")
    return jsonify({"msg": "mocked"}), 200

def api_wp_root_data():
    return jsonify({
        "name": "Typeoff AI Content Factory",
        "description": "AI Workspace",
        "url": request.url_root,
        "namespaces": ["wp/v2"],
        "authentication": [],
        "routes": {
            "/wp/v2/posts": {"methods": ["GET", "POST"]},
            "/jwt-auth/v1/token": {"methods": ["POST"]}
        }
    })

@app.route("/xmlrpc.php", methods=["GET", "POST"])
def api_xmlrpc():
    """Simulate XML-RPC endpoint for discovery."""
    if request.method == "GET":
        return '<?xml version="1.0"?><rsd version="1.0" xmlns="http://archipelago.phrasewise.com/rsd"><service><engineName>WordPress</engineName><engineLink>https://wordpress.org/</engineLink><homePageLink>'+request.url_root+'</homePageLink><apis><api name="WordPress" blogID="1" preferred="true" apiLink="'+request.url_root+'xmlrpc.php" /><api name="MetaWeblog" blogID="1" preferred="false" apiLink="'+request.url_root+'xmlrpc.php" /></apis></service></rsd>'
    
    # 🕵️ Snipe the method name from XML
    method = "unknown"
    try:
        body = request.data.decode("utf-8")
        match = re.search(r"<methodName>(.*?)</methodName>", body)
        method = match.group(1) if match else "unknown"
        print(f"  [XML-RPC] Method: {method}")
    except:
        pass

    # Standard wp.getUsersBlogs response
    xml_tpl = f"""<?xml version="1.0"?>
<methodResponse>
  <params>
    <param>
      <value>
        <array>
          <data>
            <value>
              <struct>
                <member><name>isAdmin</name><value><boolean>1</boolean></member>
                <member><name>url</name><value><string>{request.url_root}</string></member>
                <member><name>blogid</name><value><string>1</string></member>
                <member><name>blogName</name><value><string>Typeoff AI 内容工厂</string></member>
                <member><name>xmlrpc</name><value><string>{request.url_root}xmlrpc.php</string></member>
              </struct>
            </value>
          </data>
        </array>
      </value>
    </param>
  </params>
</methodResponse>"""
    return Response(xml_tpl, mimetype="text/xml")

@app.route("/wp-json/wp/v2/", methods=["GET", "OPTIONS"])
def api_wp_v2_info():
    return jsonify({
        "name": "Typeoff AI",
        "description": "AI SEO Factory",
        "url": request.url_root,
        "home": request.url_root,
        "gmt_offset": "8",
        "timezone_string": "Asia/Shanghai",
        "namespaces": ["wp/v2"],
        "authentication": [],
        "routes": { "/wp/v2/posts": {"methods": ["GET", "POST"]} }
    })

@app.route("/wp-json/wp/v2/types", methods=["GET", "OPTIONS"])
@app.route("/index.php/wp-json/wp/v2/types", methods=["GET", "OPTIONS"])
def api_wp_types():
    return jsonify({
        "post": {"name": "Posts", "slug": "post", "hierarchical": False, "rest_base": "posts"}
    })

@app.route("/wp-json/wp/v2/users/me", methods=["GET", "POST", "OPTIONS"])
@app.route("/index.php/wp-json/wp/v2/users/me", methods=["GET", "POST", "OPTIONS"])
def api_wp_users_me():
    return jsonify({"id": 1, "name": "admin", "slug": "admin", "roles": ["administrator"]})

@app.route("/wp-login.php", methods=["GET", "POST"])
def api_wp_fake_login():
    return "Fake WP Login"

@app.route("/wp-json/wp/v2/posts", methods=["GET", "POST"])
@app.route("/index.php/wp-json/wp/v2/posts", methods=["GET", "POST"])
def api_wp_posts():
    """WordPress standard: return list of posts."""
    files = sorted(ARTICLES_DIR.glob("*.md"), key=lambda f: f.stat().st_mtime, reverse=True)
    results = []
    for i, f in enumerate(files):
        title = f.name.split("_", 2)[-1].replace(".md","").replace("_"," ")
        content = f.read_text("utf-8")
        
        # [Phase 19] Strip legacy SEO metadata lines for clean distribution
        content = re.sub(r'^\*\*SEO 标题\*\*:[^\n]+\n*', '', content, flags=re.MULTILINE|re.IGNORECASE)
        content = re.sub(r'^\*\*关键词\*\*:[^\n]+\n*', '', content, flags=re.MULTILINE|re.IGNORECASE)
        content = re.sub(r'^---\n+', '', content, flags=re.MULTILINE, count=1)
        
        html = markdown.markdown(content)
        
        # WP format
        results.append({
            "id": i + 1,
            "date": datetime.fromtimestamp(f.stat().st_mtime).isoformat(),
            "title": {"rendered": title},
            "content": {"rendered": html},
            "slug": f.name,
            "status": "publish",
            "link": f"/api/wechatsync/article/{f.name}" # Internal link
        })
    return jsonify(results)

@app.route("/wp-json/jwt-auth/v1/token", methods=["POST"])
def api_wp_auth():
    """Fake JWT auth to bypass login check."""
    return jsonify({
        "token": "fake-jwt-token-for-wechatsync",
        "user_email": "admin@typeoff.ai",
        "user_nicename": "admin",
        "user_display_name": "Typeoff Admin"
    })

# WechatSync standard (Keep it for redundancy)
@app.route("/api/wechatsync/articles")
def api_wechatsync_list():
    """WechatSync standard for self-hosted sites: returns list of articles."""
    files = sorted(ARTICLES_DIR.glob("*.md"), key=lambda f: f.stat().st_mtime, reverse=True)
    results = []
    for f in files:
        # Extract title from filename (or content)
        title = f.name.split("_", 2)[-1].replace(".md","").replace("_"," ")
        results.append({
            "id": f.name,
            "title": title,
            "url": f"/api/wechatsync/article/{f.name}",
            "created_at": f.stat().st_mtime
        })
    return jsonify({"code": 0, "data": results})

@app.route("/api/wechatsync/article/<filename>")
def api_wechatsync_detail(filename):
    """Returns article details in WechatSync format."""
    fpath = ARTICLES_DIR / filename
    if not fpath.exists(): return jsonify({"code": 1, "msg": "File not found"}), 404
    
    content = fpath.read_text("utf-8")
    
    # [Phase 19] Strip legacy SEO metadata lines
    content = re.sub(r'^\*\*SEO 标题\*\*:[^\n]+\n*', '', content, flags=re.MULTILINE|re.IGNORECASE)
    content = re.sub(r'^\*\*关键词\*\*:[^\n]+\n*', '', content, flags=re.MULTILINE|re.IGNORECASE)
    content = re.sub(r'^---\n+', '', content, flags=re.MULTILINE, count=1)
    
    # Convert MD to HTML for the plugin
    import markdown
    html = markdown.markdown(content)
    
    # Try to find a cover image
    cover = ""
    match = re.search(r'!\[封面图\]\((.+?)\)', content)
    if match: cover = match.group(1)
    
    return jsonify({
        "code": 0,
        "data": {
            "title": filename.split("_", 2)[-1].replace(".md","").replace("_"," "),
            "content": html,
            "author": "Typeoff AI",
            "thumb": cover
        }
    })

@app.route("/api/article/images/zip/<filename>")
def api_article_images_zip(filename):
    """Packages all images associated with an article into a ZIP file."""
    # Prefix: YYYYMMDD_HHMM
    prefix = "_".join(filename.split("_")[:2])
    
    match_files = list(IMAGES_DIR.glob(f"{prefix}_*"))
    if not match_files:
        return jsonify({"error": "No images found for this article prefix."}), 404
        
    mem_file = io.BytesIO()
    with zipfile.ZipFile(mem_file, 'w') as zf:
        for f in match_files:
            zf.write(f, f.name)
            
    mem_file.seek(0)
    title_safe = filename.split("_", 2)[-1].replace(".md","")
    return send_file(
        mem_file,
        mimetype='application/zip',
        as_attachment=True,
        download_name=f"images_{prefix}_{title_safe}.zip"
    )

@app.route("/api/github/sync", methods=["POST"])
def api_github_sync():
    """Triggers the automated Git sync workflow."""
    from scripts.git_sync import run_git_sync
    try:
        success, msg = run_git_sync()
        return jsonify({"code": 0 if success else 1, "msg": msg})
    except Exception as e:
        return jsonify({"code": 1, "msg": f"系统错误: {e}"})

@app.route("/api/articles")
def api_articles():
    files = sorted(ARTICLES_DIR.glob("*.md"), key=lambda f: f.stat().st_mtime, reverse=True)
    return jsonify([{
        "filename": f.name,
        "title":    f.name.split("_", 2)[-1].replace(".md","").replace("_"," "),
        "size":     f.stat().st_size,
        "mtime":    datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d %H:%M"),
    } for f in files[:50]])


@app.route("/api/topics")
def api_topics():
    return jsonify(ARTICLE_TOPICS)


@app.route("/api/platforms")
def api_platforms():
    return jsonify(PLATFORMS)


@app.route("/api/config")
def api_config():
    """Return non-sensitive config info for the Settings page."""
    from config import RELAY_IMAGE_MODELS
    return jsonify({
        "image_provider":    IMAGE_PROVIDER,
        "zhipu_model":       ZHIPU_IMAGE_MODEL,
        "dashscope_model":   DASHSCOPE_IMAGE_MODEL,
        "relay_model":       RELAY_IMAGE_MODEL,
        "relay_models":      RELAY_IMAGE_MODELS,
        "zhipu_key_set":     bool(ZHIPU_API_KEY.strip() and "在这里" not in ZHIPU_API_KEY),
        "dashscope_key_set": bool(DASHSCOPE_API_KEY.strip()),
        "relay_key_set":     bool(RELAY_API_KEY.strip()),
        "deepseek_key_set":  bool(DEEPSEEK_API_KEY.strip()),
        "platform_count":    len(PLATFORMS),
        "topic_count":       len(ARTICLE_TOPICS),
    })


@app.route("/api/article/<path:filename>")
def api_article(filename):
    fpath = ARTICLES_DIR / filename
    if not fpath.exists():
        return jsonify({"error": "not found"}), 404
    return jsonify({"content": fpath.read_text(encoding="utf-8")})


@app.route("/images/<path:filename>")
def serve_image(filename):
    return send_from_directory(IMAGES_DIR, filename)


@app.route("/api/article/save", methods=["POST"])
def api_article_save():
    """Update existing article content from the library."""
    data = request.json
    filename = data.get("filename")
    content = data.get("content")
    if not filename or not content:
        return jsonify({"error": "Missing data"}), 400
    
    path = ARTICLES_DIR / filename
    if not path.exists():
        return jsonify({"error": "File not found"}), 404
        
    try:
        path.write_text(content, encoding="utf-8")
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/topics/refresh", methods=["POST"])
def api_topics_refresh():
    """Use AI to generate 16 fresh SEO topics dynamically."""
    from config import ARTICLE_TOPICS
    prompt = f"""你是一个顶级的 SEO 内容策划师。
由于现有的 16 个主题已经用腻了（见下文参考），请你为 Typeoff 语音输入产品策划 16 个全新的标题。

【要求】
1. 风格多变：包括教程类、痛点吐槽类、测评类、故事分享类。
2. 强 SEO：必须包含“语音输入”、“效率”、“转文字”等高频词汇。
3. 吸引力：标题要能直接拉动点击。
4. 绝对原创：不要和现有的重复。
5. 仅输出 JSON 字符串数组，格式为: ["标题1", "标题2", ...]

【现有主题参考】
{ARTICLE_TOPICS}
"""
    try:
        client, model = _get_llm_client()
        resp = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            response_format={'type': 'json_object'} if not USE_RELAY else None
        )
        res = resp.choices[0].message.content
            
        import json
        data = json.loads(res)
        if isinstance(data, list):
            topics = data
        elif isinstance(data, dict):
            topics = data.get("topics") or list(data.values())[0] if data else []
        else:
            topics = []
            
        return jsonify({"topics": topics[:16]})
    except Exception as e:
        print(f"Error refreshing topics: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/")
def index():
    if request.args.get("rest_route") == "/": return api_wp_root_data()
    return render_template("index.html")


if __name__ == "__main__":
    print("\n" + "="*56)
    print("  🎙️  Typeoff 内容工厂 v3")
    print("="*56)
    print(f"  图片供应商: {IMAGE_PROVIDER}")
    print(f"  平台数量:   {len(PLATFORMS)} 个 + 自定义")
    print(f"  访问地址:   http://127.0.0.1:5005")
    print("="*56 + "\n")
    app.run(host='0.0.0.0', debug=False, port=5005, threaded=True)
