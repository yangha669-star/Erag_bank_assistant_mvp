import { safeSourceUrl } from './sources.js';

const oneLine = value => String(value ?? '').replace(/\s+/g, ' ').trim();
const label = { answered: '已生成回答', insufficient_evidence: '资料不足', retrieval_only: '仅检索原文' };

export function formatResponse(message) {
  const parts = [String(message?.content ?? '').trim()];
  if (label[message?.status]) parts.push('状态：' + label[message.status]);
  if (message?.notice) parts.push(oneLine(message.notice));
  if (Array.isArray(message?.sources) && message.sources.length) {
    const items = message.sources.map((s, index) => {
      const ref = s.reference_id ?? index + 1;
      const meta = [s.source, s.chunk_id == null ? null : '片段 ' + s.chunk_id,
        s.publish_date, s.document_status].map(oneLine).filter(Boolean);
      const excerpt = oneLine(s.text);
      const url = safeSourceUrl(s.source_url);
      return '- [资料' + ref + '] ' + meta.join(' · ') + (excerpt ? '\n  摘录：' + excerpt : '') +
        (url ? '\n  官方出处：' + url : '');
    });
    parts.push((message.status === 'retrieval_only' ? '相关片段（未用于生成答复）：' : '资料来源：') +
      '\n' + items.join('\n'));
  }
  return parts.filter(Boolean).join('\n\n');
}

export function formatTranscript(messages, timestamp = new Date()) {
  const entries = Array.isArray(messages) ? messages.filter(m =>
    (m?.role === 'user' || m?.role === 'assistant') && String(m.content ?? '').trim()) : [];
  if (!entries.length) return '';
  return ['# 银行知识问答 · 对话记录',
    '导出时间：' + timestamp.toISOString(),
    '课程演示，非银行官方回复。请确认不含个人信息后再分享。',
    ...entries.map(m => '## ' + (m.role === 'assistant' ? '助手' : '用户') + '\n\n' +
      (m.role === 'assistant' ? formatResponse(m) : String(m.content).trim()))
  ].join('\n\n') + '\n';
}
