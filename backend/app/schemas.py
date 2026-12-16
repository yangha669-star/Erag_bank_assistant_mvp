from pydantic import BaseModel,Field
from typing import List, Literal

class ChatHistoryItem(BaseModel):
    role: Literal['user', 'assistant']
    content: str = Field(max_length=4000)

class ChatRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    history: List[ChatHistoryItem] = Field(default_factory=list, max_length=8)
class SourceItem(BaseModel):
    source: str
    chunk_id: int
    score: float
    text: str
    reference_id: int | None = None
    publish_date: str | None = None
    document_status: str | None = None
    source_url: str | None = None

class ChatResponse(BaseModel):
    answer: str
    sources: List[SourceItem]
    status: Literal['answered', 'insufficient_evidence', 'retrieval_only'] = 'answered'
    notice: str | None = None
class IngestResponse(BaseModel): files_processed:int; chunks_indexed:int; message:str
