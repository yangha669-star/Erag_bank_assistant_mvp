import assert from 'node:assert/strict';
import test from 'node:test';
import { linkCitations, safeSourceUrl } from '../src/sources.js';
import { formatResponse } from '../src/transcript.js';

test('only matching references link to cards within their own response', () => {
  const sources = [{ reference_id: 3 }];
  const body = linkCitations('详见[ 资料 3 ]，[资料1]', sources, 5);
  assert.match(body, /href="#source-5-3">\[资料3\]/);
  assert.match(body, /，\[资料1\]$/);
  assert.match(linkCitations('[资料1]', [{}], 2), /href="#source-2-1"/);
});

test('export includes valid official links and skips unsupported URL schemes', () => {
  const url = 'https://www.icbc.com.cn/page/example.html';
  const message = { content: '答复', sources: [{ source_url: url }] };
  assert.ok(formatResponse(message).includes(url));
  assert.equal(safeSourceUrl('javascript:alert(1)'), null);
  assert.equal(safeSourceUrl('https://name:password@example.com/'), null);
});
