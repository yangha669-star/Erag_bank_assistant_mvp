import re
from urllib.parse import urlsplit


def source_url(chunk):
    value = chunk.get('source_url')
    if isinstance(value, str):
        try:
            parsed = urlsplit(value)
            if parsed.scheme in ('https', 'http') and parsed.hostname and not parsed.username and not parsed.password:
                return value
        except ValueError:
            pass
    return None


def search_chunks(chunks, query, limit=20):
    terms = list(dict.fromkeys(t.casefold() for t in re.split(r'[\s,，、;；]+', query.strip()) if t))
    if not terms:
        return []
    matched = []
    for chunk in chunks:
        source = str(chunk['source'])
        text = str(chunk['text'])
        title, body = source.casefold(), text.casefold()
        if not all(term in title or term in body for term in terms):
            continue
        score = sum((8 if term in title else 0) + min(body.count(term), 6) for term in terms)
        positions = [body.find(term) for term in terms if term in body]
        first = min(positions) if positions else 0
        start = max(0, first - 55)
        snippet = text[start:start + 380].strip()
        snippet = ('…' if start else '') + snippet + ('…' if start + 380 < len(text) else '')
        matched.append((score, source, chunk['chunk_id'], {
            'source': source,
            'chunk_id': chunk['chunk_id'],
            'excerpt': snippet,
            'institution': chunk.get('institution'),
            'category': chunk.get('category'),
            'publish_date': chunk.get('publish_date'),
            'document_status': chunk.get('document_status'),
            'source_url': source_url(chunk),
        }))
    matched.sort(key=lambda item: (-item[0], item[1], item[2]))
    return [item[3] for item in matched[:limit]]
