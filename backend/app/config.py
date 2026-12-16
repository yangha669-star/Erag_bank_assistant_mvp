from pathlib import Path
import os
from dotenv import load_dotenv
BASE_DIR=Path(__file__).resolve().parents[1]
OFFLINE = os.getenv('BANKRAG_OFFLINE') == '1'
if not OFFLINE:
    load_dotenv(BASE_DIR/'.env')
DATA_DIR=BASE_DIR/'data'; SOURCE_DIR=DATA_DIR/'source_docs'; INDEX_DIR=DATA_DIR/'index'
SOURCE_DIR.mkdir(parents=True,exist_ok=True); INDEX_DIR.mkdir(parents=True,exist_ok=True)
LLM_BASE_URL=os.getenv('LLM_BASE_URL','').strip(); LLM_API_KEY=os.getenv('LLM_API_KEY','').strip(); LLM_MODEL=os.getenv('LLM_MODEL','').strip()
EMBEDDING_MODEL=os.getenv('EMBEDDING_MODEL','BAAI/bge-small-zh-v1.5')
TOP_K=int(os.getenv('TOP_K','4')); CHUNK_SIZE=int(os.getenv('CHUNK_SIZE','700')); CHUNK_OVERLAP=int(os.getenv('CHUNK_OVERLAP','120'))
