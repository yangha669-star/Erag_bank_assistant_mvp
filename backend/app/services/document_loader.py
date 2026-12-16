from pathlib import Path
from typing import List,Dict
import fitz
from docx import Document
SUPPORTED={'.pdf','.docx','.txt','.md'}
def _pdf(p):
    d=fitz.open(p); return '\n'.join(x.get_text('text') for x in d)
def _docx(p):
    d=Document(p); return '\n'.join(x.text for x in d.paragraphs)
def load_documents(folder:Path)->List[Dict]:
    out=[]
    for p in sorted(folder.iterdir()):
        if not p.is_file() or p.suffix.lower() not in SUPPORTED: continue
        text=_pdf(p) if p.suffix.lower()=='.pdf' else (_docx(p) if p.suffix.lower()=='.docx' else p.read_text(encoding='utf-8',errors='ignore'))
        text='\n'.join(x.strip() for x in text.splitlines() if x.strip())
        if text: out.append({'source':p.name,'text':text})
    return out
