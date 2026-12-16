from fastapi import (
    APIRouter,
    UploadFile,
    File,
    HTTPException,
    Query
)

from pathlib import Path, PureWindowsPath
from typing import List
from threading import Lock

from app.config import (
    SOURCE_DIR,
    CHUNK_SIZE,
    CHUNK_OVERLAP
)

from app.services.document_loader import (
    load_documents,
    SUPPORTED
)

from app.services.chunker import (
    chunk_text,
    infer_document_metadata
)

from app.dependencies import vector_store
from app.schemas import IngestResponse
from app.services.library_search import search_chunks


router = APIRouter(
    prefix='/api',
    tags=['knowledge-base']
)


MAX_FILE_BYTES = 16 * 1024 * 1024
MAX_FILES = 8
knowledge_lock = Lock()

@router.get('/search')
def search(q: str = Query(min_length=1, max_length=120), limit: int = Query(20, ge=1, le=30)):
    if not q.strip():
        raise HTTPException(400, '请输入搜索关键词')
    if not vector_store.ready:
        raise HTTPException(409, '索引尚未建立，请先重建索引')
    return {'results': search_chunks(vector_store.metadata, q, limit)}

@router.get('/documents')
def documents():
    return {'documents': [
        {'name': path.name, 'bytes': path.stat().st_size}
        for path in sorted(SOURCE_DIR.iterdir())
        if path.is_file() and not path.is_symlink() and path.suffix.lower() in SUPPORTED
    ]}

@router.post('/upload')
def upload(files: List[UploadFile] = File(...)):
    if not 1 <= len(files) <= MAX_FILES:
        raise HTTPException(400, f'每次最多上传 {MAX_FILES} 份文档')
    with knowledge_lock:
        pending = {}
        existing = {p.name.casefold() for p in SOURCE_DIR.iterdir()}
        for f in files:
            name = f.filename or ''
            path = PureWindowsPath(name)
            if (not name or len(name) > 180 or path.name != name
                    or path.is_reserved() or any(c in name for c in '<>:"/\\|?*')
                    or any(ord(c) < 32 for c in name)
                    or Path(name).suffix.lower() not in SUPPORTED):
                raise HTTPException(400, '文件名或格式无效')
            if name.casefold() in existing:
                raise HTTPException(409, f'文件已存在，不会覆盖：{name}')
            existing.add(name.casefold())
            content = f.file.read(MAX_FILE_BYTES + 1)
            if not content or len(content) > MAX_FILE_BYTES:
                raise HTTPException(400, f'文件为空或超过 16 MiB：{name}')
            pending[name] = content
        for name, content in pending.items():
            with (SOURCE_DIR / name).open('xb') as output:
                output.write(content)
    return {'uploaded': list(pending)}


@router.post(
    '/ingest',
    response_model=IngestResponse
)
def ingest():
    if not knowledge_lock.acquire(blocking=False):
        raise HTTPException(409, '知识库正在更新，请稍后再试')
    try:
        return _build_index()
    finally:
        knowledge_lock.release()

def _build_index():
    docs = load_documents(
        SOURCE_DIR
    )

    if not docs:
        raise HTTPException(
            400,
            '没有可处理文档'
        )

    chunks = []

    for d in docs:

        # 根据文件名识别文档元数据
        metadata = infer_document_metadata(
            d['source']
        )

        document_chunks = chunk_text(
            d['text'],
            d['source'],
            CHUNK_SIZE,
            CHUNK_OVERLAP,
            metadata=metadata
        )

        chunks += document_chunks

    if not chunks:
        raise HTTPException(400, '文档中没有可索引的文本')
    n = vector_store.build(chunks)

    return IngestResponse(
        files_processed=len(docs),
        chunks_indexed=n,
        message='知识库构建完成'
    )