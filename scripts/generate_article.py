#!/usr/bin/env python3
# =============================================
# AI 文章生成工具 v1.0
# 使用方法：直接运行，按提示输入主题即可
# =============================================

import os
import sys
from datetime import datetime

# 从 config.py 读取 API Key
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "config"))
from config import DEEPSEEK_API_KEY as API_KEY

def check_dependencies():
    """检查依赖是否安装"""
    try:
        from openai import OpenAI
        return True
    except ImportError:
        print("❌ 缺少依赖，正在自动安装...")
        os.system(f"{sys.executable} -m pip install openai")
        print("✅ 安装完成，请重新运行脚本")
        sys.exit(0)

def generate_article(topic: str, words: int = 1500):
    """Calling DeepSeek AI with Streaming. Yields text chunks."""
    from openai import OpenAI

    client = OpenAI(
        api_key=API_KEY,
        base_url="https://api.deepseek.com"
    )

    print(f"\n🤖 AI 正在实时创作《{topic}》，公网链路已加固...")

    response = client.chat.completions.create(
        model="deepseek-chat",
        messages=[
            {
                "role": "system",
                "content": (
                    "你是一位资深内容创作者，擅长用通俗易懂的语言撰写高质量科技文章。"
                    "文章结构清晰，有引言、正文多个小节、总结，适合在知乎、CSDN、百家号等平台发布。"
                    "语气专业但亲切，能吸引读者阅读完整文章。"
                )
            },
            {
                "role": "user",
                "content": (
                    f"请写一篇关于【{topic}】的文章，要求：\n"
                    f"1. 约 {words} 字\n"
                    f"2. 使用 Markdown 格式\n"
                    f"3. 包含：标题、引言、3-5 个小节、总结\n"
                    f"4. 内容实用，有干货，适合新手阅读"
                )
            }
        ],
        stream=True  # [Phase 28] 开启流式
    )

    full_content = ""
    for chunk in response:
        delta = chunk.choices[0].delta.content
        if delta:
            full_content += delta
            yield delta  # 实时吐出字流

    # 打印预览
    print(f"\n✅ 内容生成完毕。总长度: {len(full_content)}")

def save_article(topic: str, content: str) -> str:
    """保存文章到 articles 文件夹"""
    # 确保 articles 文件夹存在
    articles_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "articles")
    os.makedirs(articles_dir, exist_ok=True)

    # 生成文件名（时间戳 + 主题）
    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    safe_topic = topic.replace(" ", "_").replace("/", "_")[:30]
    filename = f"{timestamp}_{safe_topic}.md"
    filepath = os.path.join(articles_dir, filename)

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)

    return filepath

def main():
    print("=" * 50)
    print("   🖊️  AI 文章生成工具 v1.0")
    print("=" * 50)

    # 检查 API Key 是否已配置
    if "在这里粘贴" in API_KEY or "你的密钥" in API_KEY:
        print("\n⚠️  请先打开 config/config.py，将 DEEPSEEK_API_KEY 替换成你的 DeepSeek 密钥")
        print("   获取地址：https://platform.deepseek.com/api_keys")
        input("\n按回车退出...")
        return

    # 检查依赖
    check_dependencies()

    # 交互式输入
    print("\n请输入文章信息（直接回车使用默认值）：")
    topic = input("📌 文章主题（例如：Python 入门指南）：").strip()
    if not topic:
        topic = "Python 入门完整指南：从零开始学编程"

    words_input = input("📏 文章字数（默认 1500）：").strip()
    words = int(words_input) if words_input.isdigit() else 1500

    # 生成文章
    try:
        # [Phase 28] 因为函数变成了生成器，需要循环获取完整内容
        chunks = []
        for chunk in generate_article(topic, words):
            chunks.append(chunk)
            # 实时打印到终端
            print(chunk, end="", flush=True)
        
        content = "".join(chunks)

        # 保存文章
        filepath = save_article(topic, content)

        print(f"\n{'='*50}")
        print(f"✅ 文章生成成功！")
        print(f"📁 保存位置：{filepath}")
        print(f"{'='*50}")
        print("\n--- 文章预览（前 400 字）---\n")
        print(content[:400] + "...\n")

    except Exception as e:
        print(f"\n❌ 发生错误：{e}")
        print("\n💡 常见原因：")
        print("   1. API Key 填写错误（检查有没有多余空格）")
        print("   2. 网络连接问题（检查能否访问 api.deepseek.com）")
        print("   3. 账户余额不足（登录 platform.deepseek.com 查看）")

    input("\n按回车退出...")

if __name__ == "__main__":
    main()
