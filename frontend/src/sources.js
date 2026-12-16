export function safeSourceUrl(value) {
  try {
    const url = new URL(value);
    return ['http:', 'https:'].includes(url.protocol) && !url.username && !url.password ? url.href : null;
  } catch {
    return null;
  }
}

export function linkCitations(html, sources = [], messageIndex) {
  const references = new Set(sources.map((source, index) => Number(source.reference_id ?? index + 1)));
  return html.replace(/\[\s*资料\s*(\d+)\s*\]/g, (citation, rawId) => {
    const id = Number(rawId);
    if (!references.has(id)) return citation;
    return `<a class="citation-link" href="#source-${messageIndex}-${id}">[资料${id}]</a>`;
  });
}
