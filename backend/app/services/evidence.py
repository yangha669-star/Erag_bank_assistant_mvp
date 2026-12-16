"""Local RAG evidence policy; scores are heuristics, not probabilities."""
import re

REFUSAL = '当前知识库资料不足，无法确认。请补充具体业务或资料；现行政策以银行官方渠道为准。'
CURRENT_NOTICE = '知识库并非实时更新；当前费率、额度及办理条件请以银行官方渠道为准。'
CITATION = re.compile(r'\[\s*资料\s*(\d+)\s*\]')
ALT_CITATION = re.compile(r'【\s*(?:资料|来源)\s*(\d+)\s*】|\[\s*来源\s*(\d+)\s*\]')


def explicitly_insufficient(answer):
    return bool(re.match(r"^(?:[\[【]资料不足[\]】]|(?:当前知识库|现有|所给)?资料不足[，,\s]*无法确认)",
                         (answer or '').lstrip(' \n\t#*')))


def relevant_hits(hits):
    return [h for h in hits if (
        h.get('vector_score', 0) >= VECTOR_STRONG
        or h.get('vector_score', 0) >= VECTOR_FLOOR and h.get('keyword_score', 0) > 0
    )]


def cited_indexes(answer, n):
    indexes = [int(m.group(1)) for m in CITATION.finditer(answer)]
    if not indexes or any(i < 1 or i > n for i in indexes):
        return []
    return list(dict.fromkeys(indexes))


def check_answer(answer, n):
    answer = (answer or '').strip()
    if not answer or explicitly_insufficient(answer):
        return REFUSAL, []
    answer = ALT_CITATION.sub(lambda match: f'[资料{int(match.group(1) or match.group(2))}]', answer)
    answer = CITATION.sub(lambda match: f'[资料{int(match.group(1))}]', answer)
    refs = cited_indexes(answer, n)
    if not refs:
        return REFUSAL, []
    without_refs = CITATION.sub('', answer).strip(' \t\r\n。；;')
    if not without_refs:
        return REFUSAL, []
    return answer, refs


def dated_notice(hits):
    for hit in hits:
        status = str(hit.get('document_status') or '待核验')
        if any(mark in status for mark in ('历史', '核验', '未知')) or not hit.get('publish_date'):
            return '资料时效提示：所引用资料含历史版本或日期/有效性待核验。' + CURRENT_NOTICE
    return CURRENT_NOTICE


VECTOR_STRONG = 0.68
VECTOR_FLOOR = 0.56
