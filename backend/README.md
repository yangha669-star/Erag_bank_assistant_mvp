# 后端启动

1. `python -m venv .venv`
2. Windows：`.venv\Scripts\activate`
3. `pip install -r requirements.txt`
4. 复制 `.env.example` 为 `.env`，填写 LLM 配置
5. `python -m uvicorn app.main:app --reload`
6. 打开 `http://127.0.0.1:8000/docs`

首次使用：先 `/api/upload` 上传资料，再 `/api/ingest` 建库，最后 `/api/chat` 提问。
