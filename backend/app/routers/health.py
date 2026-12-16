from fastapi import APIRouter
from app.dependencies import vector_store
router=APIRouter(tags=['health'])
@router.get('/health')
def health(): return {'status':'ok','index_ready':vector_store.ready,'chunks':len(vector_store.metadata)}
