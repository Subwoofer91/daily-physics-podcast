# daily-physics-podcast

## 项目简介
每天自动从 arXiv + Phys.org 等源拉取物理相关新内容，用 Gemini API 筛选用户感兴趣的 5 篇，生成播客对话脚本，用 Gemini TTS 合成音频，发布为可订阅的播客 RSS feed。

## 目录说明
daily-physics-podcast/
├── src/                   # 源代码目录
│   ├── collectors/        # 采集模块（arXiv、RSS）
│   ├── curator.py         # 用 Gemini 筛选 + 生成脚本
│   ├── synthesizer.py     # TTS 合成音频
│   ├── publisher.py       # 上传 OSS + 更新 RSS
│   └── main.py            # 入口，串起整个流程
├── tests/                 # 测试代码目录
├── config.yaml.example    # 配置模板
├── requirements.txt       # 项目依赖
├── .env.example           # 环境变量模板
└── README.md              # 项目文档
