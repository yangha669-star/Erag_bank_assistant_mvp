from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import chat,ingest,health
app=FastAPI(title='RAG银行业务知识智能问答助手',version='0.1.0')
app.add_middleware(CORSMiddleware,allow_origins=['*'],allow_credentials=True,allow_methods=['*'],allow_headers=['*'])
app.include_router(health.router); app.include_router(chat.router); app.include_router(ingest.router)
@app.get('/')
def root(): return {'name':'RAG银行业务知识智能问答助手','docs':'/docs','health':'/health'}
