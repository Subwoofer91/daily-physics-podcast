# AGENTS.md — Daily Physics Podcast Pipeline

## 项目目标
每天自动从 arXiv + Phys.org 等源拉取物理相关新内容，
用 Gemini API 筛选用户感兴趣的 5 篇，生成播客对话脚本，
用 Gemini TTS 合成音频，发布为可订阅的播客 RSS feed。

## 技术栈
- Python 3.12（必须）
- 包管理：pip + requirements.txt（不用 Poetry 或 uv）
- 部署目标：Linux 服务器（阿里云 Ubuntu 22.04），通过 cron 每天触发
- 存储：音频文件上传到阿里云 OSS（S3 兼容 API）

## 关键约定
- 所有密钥通过环境变量注入，不得 hardcode
- 配置项放 `config.yaml`，用户兴趣关键词、arXiv 类别、TTS 声音偏好等
- 所有函数必须有 type hints 和 docstring
- 错误不要吞掉，记入日志，用 Python 标准库 logging
- 不要引入不必要的依赖（不用 Poetry、不用 Pydantic v2 以外的 validation 库）

## 目录结构（请严格遵守）
daily-physics-podcast/
├── src/
│   ├── init.py
│   ├── collectors/        # 采集模块（arXiv、RSS）
│   ├── curator.py         # 用 Gemini 筛选 + 生成脚本
│   ├── synthesizer.py     # TTS 合成音频
│   ├── publisher.py       # 上传 OSS + 更新 RSS
│   └── main.py            # 入口，串起整个流程
├── tests/
├── config.yaml.example    # 配置模板
├── requirements.txt
├── .env.example           # 环境变量模板
└── README.md

## 测试要求
- 每个模块至少一个 pytest 用例
- 用 `unittest.mock` mock 掉所有外部网络调用
- `pytest tests/` 必须通过才能提 PR

## 禁止事项
- 不要用 async/await，保持同步代码（简单优先）
- 不要用任何 Web framework（不需要 FastAPI/Flask）
- 不要写任何需要持续运行的服务进程
- 不要在代码里提 NotebookLM 自动化（会违反 Google ToS）
