import test from 'node:test';
import assert from 'node:assert/strict';
import { formatResponse, formatTranscript } from '../src/transcript.js';

test('copy preserves cited id, file and document status', () => {
  const result = formatResponse({content:'答复[资料3]', status:'answered', notice:'以官方渠道为准。',
    sources:[{reference_id:3, source:'章程.pdf', chunk_id:18, publish_date:'2026-04', document_status:'待核验', text:'公开片段'}]});
  assert.match(result, /\[资料3\] 章程\.pdf · 片段 18 · 2026-04 · 待核验/);
  assert.match(result, /摘录：公开片段/);
  assert.match(result, /以官方渠道为准/);
});
test('retrieval-only excerpts are not described as answer citations', () => {
  const value = formatResponse({content:'服务暂不可用',status:'retrieval_only',sources:[{source:'原文.pdf'}]});
  assert.match(value, /相关片段（未用于生成答复）/);
  assert.doesNotMatch(value, /资料来源：/);
});
test('export preserves order but not internal roles', () => {
  const value = formatTranscript([{role:'user',content:'怎么还款？'},{role:'assistant',content:'见[资料1]'},
    {role:'system',content:'not included'}], new Date('2026-01-01T00:00:00Z'));
  assert.match(value, /用户[\s\S]+怎么还款[\s\S]+助手[\s\S]+见\[资料1\]/);
  assert.doesNotMatch(value, /not included/);
});
test('empty transcript is not downloadable', () => {
  assert.equal(formatTranscript([{role:'assistant',content:'  '}]), '');
});
