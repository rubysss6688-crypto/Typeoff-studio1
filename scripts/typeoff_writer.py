#!/usr/bin/env python3
# =============================================
# Typeoff SEO 内容工厂 v2.0
# 专为 Typeoff 语音输入产品持续产出 SEO 文章
# 使用：python3 scripts/typeoff_writer.py
# =============================================

import os
import sys
from datetime import datetime

# 加载配置
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "config"))
from config import DEEPSEEK_API_KEY, DEFAULT_WORDS, SYSTEM_PROMPT, ARTICLE_TOPICS

def get_client():
    """创建 AI 客户端"""
    try:
        from openai import OpenAI
    except ImportError:
        print("📦 正在安装依赖...")
        os.system(f"{sys.executable} -m pip install -q openai")
        from openai import OpenAI
    return OpenAI(api_key=DEEPSEEK_API_KEY, base_url="https://api.deepseek.com")

def generate_article(client, topic: str, words: int = DEFAULT_WORDS) -> str:
    """调用 AI 生成 Typeoff 主题 SEO 文章"""
    print(f"  🤖 AI 创作中，预计 30-60 秒...")
    response = client.chat.completions.create(
        model="deepseek-chat",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"请写一篇标题为【{topic}】的 SEO 文章，要求：\n"
                    f"1. 约 {words} 字\n"
                    f"2. Markdown 格式\n"
                    f"3. 结构：引言（共鸣痛点）→ 问题分析 → Typeoff 解决方案 → 使用场景 → 总结\n"
                    f"4. 自然融入 SEO 关键词：语音输入、语音转文字、Typeoff\n"
                    f"5. 像真实用户分享，不像广告，有代入感"
                )
            }
        ]
    )
    return response.choices[0].message.content

def save_article(topic: str, content: str) -> str:
    """保存文章"""
    articles_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "articles")
    os.makedirs(articles_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    safe_name = topic.replace(" ", "_").replace("/", "")[:40]
    filepath = os.path.join(articles_dir, f"{timestamp}_{safe_name}.md")
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(f"# {topic}\n\n")
        f.write(content)
    return filepath

def show_menu():
    """显示主菜单"""
    print("\n" + "=" * 55)
    print("   🎙️  Typeoff SEO 内容工厂 v2.0")
    print("=" * 55)
    print("\n请选择模式：")
    print("  [1] 从预设主题列表选择生成")
    print("  [2] 自定义主题生成")
    print("  [3] 批量生成全部预设主题")
    print("  [0] 退出")
    return input("\n请输入选项（0-3）：").strip()

def mode_pick_topic(client):
    """模式1：从预设列表选择"""
    print("\n📋 预设主题列表：\n")
    for i, topic in enumerate(ARTICLE_TOPICS, 1):
        print(f"  [{i:2d}] {topic}")
    choice = input(f"\n请输入序号（1-{len(ARTICLE_TOPICS)}）：").strip()
    if not choice.isdigit() or not (1 <= int(choice) <= len(ARTICLE_TOPICS)):
        print("❌ 输入有误")
        return
    topic = ARTICLE_TOPICS[int(choice) - 1]
    print(f"\n✅ 已选择：{topic}")
    generate_and_save(client, topic)

def mode_custom(client):
    """模式2：自定义主题"""
    topic = input("\n📌 请输入文章主题：").strip()
    if not topic:
        print("❌ 主题不能为空")
        return
    generate_and_save(client, topic)

def mode_batch(client):
    """模式3：批量生成所有预设主题"""
    print(f"\n⚠️  将生成 {len(ARTICLE_TOPICS)} 篇文章，预计耗时 {len(ARTICLE_TOPICS) * 1} 分钟")
    confirm = input("确认开始？(y/n)：").strip().lower()
    if confirm != "y":
        return
    for i, topic in enumerate(ARTICLE_TOPICS, 1):
        print(f"\n[{i}/{len(ARTICLE_TOPICS)}] 正在生成：{topic}")
        generate_and_save(client, topic)
    print(f"\n🎉 全部完成！{len(ARTICLE_TOPICS)} 篇文章已保存到 articles/ 文件夹")

def generate_and_save(client, topic: str):
    """生成并保存单篇文章"""
    try:
        content = generate_article(client, topic)
        filepath = save_article(topic, content)
        print(f"  ✅ 保存成功：{os.path.basename(filepath)}")
        print(f"\n  --- 预览（前 200 字）---")
        print("  " + content[:200].replace("\n", "\n  ") + "...")
    except Exception as e:
        print(f"  ❌ 生成失败：{e}")
        if "402" in str(e) or "Insufficient Balance" in str(e):
            print("  💳 余额不足！请登录充值：https://platform.deepseek.com/usage")

def main():
    # 检查 API Key
    if "在这里" in DEEPSEEK_API_KEY or len(DEEPSEEK_API_KEY) < 20:
        print("⚠️  请先在 config/config.py 填写 DEEPSEEK_API_KEY")
        return

    client = get_client()

    while True:
        choice = show_menu()
        if choice == "0":
            print("\n👋 再见！")
            break
        elif choice == "1":
            mode_pick_topic(client)
        elif choice == "2":
            mode_custom(client)
        elif choice == "3":
            mode_batch(client)
        else:
            print("❌ 请输入 0-3")

        input("\n按回车继续...")

if __name__ == "__main__":
    main()
