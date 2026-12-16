import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import RLock
import numpy as np
import faiss
from sentence_transformers import SentenceTransformer
from app.config import INDEX_DIR,EMBEDDING_MODEL,OFFLINE
INDEX_FILE=INDEX_DIR/'bank.faiss'; META_FILE=INDEX_DIR/'metadata.json'
class VectorStore:
    def __init__(self):
        self._snapshot_lock = RLock()
        self.model = SentenceTransformer(EMBEDDING_MODEL, local_files_only=OFFLINE)
        self.index = None
        self.metadata = []
        self._load()
    def _load(self):
        if INDEX_FILE.exists() and META_FILE.exists():
            self.index=faiss.deserialize_index(np.frombuffer(INDEX_FILE.read_bytes(), dtype=np.uint8)); self.metadata=json.loads(META_FILE.read_text(encoding='utf-8'))
    @property
    def ready(self): return self.index is not None and bool(self.metadata)
    def build(self, chunks):
        texts = [c['text'] for c in chunks]
        vec = np.asarray(self.model.encode(texts, normalize_embeddings=True, show_progress_bar=True),
                         dtype='float32')
        idx = faiss.IndexFlatIP(vec.shape[1])
        idx.add(vec)
        # The Windows FAISS build cannot write Chinese paths directly, and its
        # serialize_index helper fails for this wheel. Stage in the OS temp dir.
        with TemporaryDirectory(prefix='bankrag-faiss-') as tmp:
            disk_path = Path(tmp) / 'index.faiss'
            if not str(disk_path).isascii():
                raise RuntimeError('FAISS 需要仅含 ASCII 字符的 Windows 临时目录')
            faiss.write_index(idx, str(disk_path))
            encoded = disk_path.read_bytes()
            checked = faiss.read_index(str(disk_path))
            if checked.ntotal != len(chunks):
                raise RuntimeError('写入的索引与资料片段数不一致')
        meta = json.dumps(chunks, ensure_ascii=False, indent=2).encode('utf-8')
        with TemporaryDirectory(prefix='.bankrag-index-', dir=INDEX_DIR) as tmp:
            stage = Path(tmp)
            new_index, new_meta = stage / 'bank.faiss', stage / 'metadata.json'
            new_index.write_bytes(encoded)
            new_meta.write_bytes(meta)
            with self._snapshot_lock:
                previous = INDEX_FILE.read_bytes() if INDEX_FILE.exists() else None
                new_index.replace(INDEX_FILE)
                try:
                    new_meta.replace(META_FILE)
                except OSError:
                    if previous is None:
                        INDEX_FILE.unlink()
                    else:
                        restore = stage / 'previous.faiss'
                        restore.write_bytes(previous)
                        restore.replace(INDEX_FILE)
                    raise
                self.index, self.metadata = idx, chunks
        return len(chunks)
    def search(self,q,top_k=4):
        with self._snapshot_lock:
            index, metadata = self.index, self.metadata
        if index is None or not metadata: return []
        v=np.asarray(self.model.encode([q],normalize_embeddings=True),dtype='float32')
        scores,ids=index.search(v,min(top_k,len(metadata)))
        out=[]
        for s,i in zip(scores[0],ids[0]):
            if i<0: continue
            item=dict(metadata[i]); item['score']=float(s); out.append(item)
        return out
