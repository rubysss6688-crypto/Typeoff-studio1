# ai-writer 工作区

这是你的 AI 文章写作 + 自动发布工具工作区。

## 📁 文件结构

```
ai-writer/
├── articles/              ← AI 生成的文章保存在这里
├── scripts/
│   └── generate_article.py   ← 运行这个来生成文章
└── config/
    └── config.py             ← 填写你的 API Key 在这里
```

## 🚀 使用步骤

### 第一次使用

1. 打开 `config/config.py`，把你的 DeepSeek API Key 填进去
2. 打开终端，运行：

```bash
cd ~/Desktop/ai-writer
pip3 install openai
python3 scripts/generate_article.py
```

3. 按提示输入文章主题，等待 AI 生成
4. 生成的文章保存在 `articles/` 文件夹

## ❓ 遇到问题？

把错误信息截图发给 AI 助手，它会帮你解决。
