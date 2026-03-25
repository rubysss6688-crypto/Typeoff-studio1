#!/usr/bin/env python3
"""
Typeoff 内容工厂 — Flask Web 后端
运行：python3 app.py
访问：http://localhost:5000
"""
import os, sys, json, time, re, base64, hashlib
from typing import Optional
from datetime import datetime
from pathlib import Path
from flask import Flask, render_template, request, Response, jsonify, send_from_directory

# ── 路径配置 ──────────────────────────────────────
BASE_DIR     = Path(__file__).parent
ARTICLES_DIR = BASE_DIR / "articles"
IMAGES_DIR   = BASE_DIR / "images"
CONFIG_DIR   = BASE_DIR / "config"

ARTICLES_DIR.mkdir(exist_ok=True)
IMAGES_DIR.mkdir(exist_ok=True)

sys.path.insert(0, str(CONFIG_DIR))
from config import (
    DEEPSEEK_API_KEY, ZHIPU_API_KEY,
    DEFAULT_WORDS, SYSTEM_PROMPT, ARTICLE_TOPICS
)

app = Flask(__name__)

# ── AI 客户端工厂 ─────────────────────────────────
def get_deepseek():
    from openai import OpenAI
    return OpenAI(api_key=DEEPSEEK_API_KEY, base_url="https://api.deepseek.com")

def get_zhipu():
    from zhipuai import ZhipuAI
    return ZhipuAI(api_key=ZHIPU_API_KEY)

# ── SSE 工具 ──────────────────────────────────────
def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"

# ── 生成文章正文 ──────────────────────────────────
def gen_article(client, topic: str, words: int) -> str:
    res = client.chat.completions.create(
        model="deepseek-chat",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user",   "content": (
                f"写一篇标题为【{topic}】的 SEO 文章，要求：\n"
                f"1. 约 {words} 字，Markdown 格式\n"
                f"2. 结构：引言（共鸣痛点）→ 问题分析 → Typeoff 解决方案 → 使用场景 → 总结\n"
                f"3. 自然融入关键词，提及 Typeoff 3-5 次，真实用户视角"
            )}
        ]
    )
    return res.choices[0].message.content

# ── 生成 SEO 元数据 ───────────────────────────────
def gen_seo(client, topic: str, content: str) -> dict:
    res = client.chat.completions.create(
        model="deepseek-chat",
        messages=[
            {"role": "system", "content": "你是 SEO 专家，根据文章内容生成 SEO 元数据"},
            {"role": "user",   "content": (
                f"文章标题：{topic}\n文章摘要：{content[:500]}\n\n"
                "请生成 JSON 格式的 SEO 元数据，包含：\n"
                '{"seo_title":"(60字以内，含核心关键词)","meta_description":"(120字以内，含转化引导)","keywords":["关键词1","关键词2","关键词3","关键词4","关键词5"],"reading_time":"X 分钟"}'
            )}
        ]
    )
    text = res.choices[0].message.content
    # 提取 JSON
    m = re.search(r'\{.*\}', text, re.DOTALL)
    if m:
        try:
            return json.loads(m.group())
        except Exception:
            pass
    return {"seo_title": topic, "meta_description": "", "keywords": [], "reading_time": "5 分钟"}

# ── 生成图片（智谱 CogView）──────────────────────
def gen_image(client_zhipu, prompt_cn: str, suffix: str) -> Optional[str]:
    try:
        res = client_zhipu.images.generations(
            model="cogview-3-flash",
            prompt=prompt_cn,
            size="1344x768"
        )
        url = res.data[0].url
        # 下载并本地保存
        import urllib.request
        ts  = datetime.now().strftime("%Y%m%d_%H%M%S")
        h   = hashlib.md5(prompt_cn.encode()).hexdigest()[:6]
        fname = f"{ts}_{suffix}_{h}.jpg"
        fpath = IMAGES_DIR / fname
        urllib.request.urlretrieve(url, fpath)
        return f"/images/{fname}"
    except Exception as e:
        print(f"[图片生成失败] {e}")
        return None

# ── 核心：SSE 生成流 ──────────────────────────────
@app.route("/api/generate", methods=["POST"])
def api_generate():
    data  = request.json or {}
    topic = data.get("topic", "").strip()
    words = int(data.get("words", DEFAULT_WORDS))

    if not topic:
        return jsonify({"error": "主题不能为空"}), 400

    def stream():
        try:
            ds = get_deepseek()
            zh = get_zhipu() if ZHIPU_API_KEY and "在这里" not in ZHIPU_API_KEY else None

            # Step 1: 写文章
            yield sse("progress", {"step": 1, "msg": "AI 正在创作文章，请稍候…"})
            content = gen_article(ds, topic, words)

            # Step 2: SEO 元数据
            yield sse("progress", {"step": 2, "msg": "生成 SEO 元数据…"})
            seo = gen_seo(ds, topic, content)

            # Step 3: 封面图
            cover_url = None
            if zh:
                yield sse("progress", {"step": 3, "msg": "生成封面图…"})
                cover_prompt = (
                    f"科技风格商务插画，主题：{topic}，"
                    "画面简洁现代，蓝紫渐变背景，科技感强，高清，专业"
                )
                cover_url = gen_image(zh, cover_prompt, "cover")
            else:
                yield sse("progress", {"step": 3, "msg": "跳过封面图（未配置智谱 Key）"})

            # Step 4: 插图
            images = []
            if zh:
                yield sse("progress", {"step": 4, "msg": "生成文章插图…"})
                for i, img_topic in enumerate([
                    f"职场人士使用语音输入工具高效办公场景，关于：{topic[:20]}，扁平插画风格，简洁现代",
                    f"Typeoff 语音输入软件用户界面展示，科技感，蓝紫色调，商务简洁风格"
                ], 1):
                    url = gen_image(zh, img_topic, f"inline_{i}")
                    if url:
                        images.append(url)
            else:
                yield sse("progress", {"step": 4, "msg": "跳过插图（未配置智谱 Key）"})

            # Step 5: 插入图片到文章
            yield sse("progress", {"step": 5, "msg": "整合图文，保存文章…"})

            # 在适当位置插入插图
            lines = content.split("\n")
            h2_positions = [i for i, l in enumerate(lines) if l.startswith("## ")]
            final_lines = list(lines)
            offset = 0
            for idx, img_url in enumerate(images):
                if idx < len(h2_positions):
                    pos = h2_positions[idx] + offset + 2
                    img_md = f"\n![插图{idx+1}]({img_url})\n"
                    final_lines.insert(pos, img_md)
                    offset += 1
            final_content = "\n".join(final_lines)

            # 保存文章
            ts        = datetime.now().strftime("%Y%m%d_%H%M")
            safe_name = re.sub(r'[^\w\u4e00-\u9fff]', '_', topic)[:40]
            fname     = f"{ts}_{safe_name}.md"
            fpath     = ARTICLES_DIR / fname

            md_full = f"# {topic}\n\n"
            if cover_url:
                md_full += f"![封面图]({cover_url})\n\n"
            md_full += f"**SEO 标题**: {seo.get('seo_title','')}\n\n"
            md_full += f"**关键词**: {', '.join(seo.get('keywords',[]))}\n\n---\n\n"
            md_full += final_content

            with open(fpath, "w", encoding="utf-8") as f:
                f.write(md_full)

            # 完成
            yield sse("done", {
                "filename":    fname,
                "content":     final_content,
                "cover_url":   cover_url,
                "images":      images,
                "seo":         seo,
            })

        except Exception as e:
            yield sse("error", {"msg": str(e)})

    return Response(stream(), mimetype="text/event-stream",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

# ── 文章列表 ──────────────────────────────────────
@app.route("/api/articles")
def api_articles():
    files = sorted(ARTICLES_DIR.glob("*.md"), key=lambda f: f.stat().st_mtime, reverse=True)
    result = []
    for f in files[:50]:
        result.append({
            "filename": f.name,
            "title":    f.name.split("_", 2)[-1].replace(".md", "").replace("_", " "),
            "size":     f.stat().st_size,
            "mtime":    datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d %H:%M"),
        })
    return jsonify(result)

# ── 获取主题列表 ──────────────────────────────────
@app.route("/api/topics")
def api_topics():
    return jsonify(ARTICLE_TOPICS)

# ── 读取单篇文章 ──────────────────────────────────
@app.route("/api/article/<path:filename>")
def api_article(filename):
    fpath = ARTICLES_DIR / filename
    if not fpath.exists():
        return jsonify({"error": "not found"}), 404
    return jsonify({"content": fpath.read_text(encoding="utf-8")})

# ── 静态文件 ──────────────────────────────────────
@app.route("/images/<path:filename>")
def serve_image(filename):
    return send_from_directory(IMAGES_DIR, filename)

@app.route("/")
def index():
    return render_template("index.html")

if __name__ == "__main__":
    print("\n" + "="*55)
    print("   🎙️  Typeoff 内容工厂 Web 服务")
    print("="*55)
    print("   打开浏览器访问：http://localhost:5000")
    print("="*55 + "\n")
    app.run(debug=False, port=5000, threaded=True)
