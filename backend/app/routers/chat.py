import re

from fastapi import APIRouter, HTTPException

from app.schemas import ChatRequest, ChatResponse, SourceItem
from app.dependencies import vector_store, llm_service
from openai import APIError
from app.services.evidence import REFUSAL, check_answer, dated_notice, explicitly_insufficient, relevant_hits
from app.services.library_search import source_url
from app.config import TOP_K


router = APIRouter(
    prefix='/api',
    tags=['chat']
)


# =========================================================
# 1. 用户问题意图识别
# =========================================================

def detect_intent(question):

    q = question.replace(' ', '')

    # ---------------------------------
    # 信用卡自动还款
    # ---------------------------------
    if (
        ('信用卡' in q or '牡丹' in q)
        and any(
            word in q
            for word in [
                '自动还款',
                '自动扣款',
                '扣款',
                '还款账户',
                '还款账号'
            ]
        )
    ):
        return 'credit_card_repayment'

    # ---------------------------------
    # 信用卡申请
    # ---------------------------------
    if (
        ('信用卡' in q or '牡丹' in q)
        and any(
            word in q
            for word in [
                '申请',
                '申领',
                '条件',
                '资格',
                '怎么办卡',
                '办卡'
            ]
        )
    ):
        return 'credit_card_application'

    # ---------------------------------
    # 借记卡密码
    # ---------------------------------
    if (
        '借记卡' in q
        and any(
            word in q
            for word in [
                '密码',
                '输错',
                '锁定',
                '解锁',
                '解除锁定',
                '重置',
                '忘记密码'
            ]
        )
    ):
        return 'debit_card_password'

    # ---------------------------------
    # 借记卡功能
    # ---------------------------------
    if (
        '借记卡' in q
        and '国际借记卡' not in q
        and any(
            word in q
            for word in [
                '功能',
                '用途',
                '可以做什么',
                '能做什么',
                '有哪些'
            ]
        )
    ):
        return 'debit_card_function'

    # ---------------------------------
    # 国际借记卡
    # ---------------------------------
    if '国际借记卡' in q:
        return 'international_debit_card'

    # ---------------------------------
    # 住房贷款申请
    # ---------------------------------
    if (
        (
            '住房贷款' in q
            or '购房贷款' in q
            or '房贷' in q
        )
        and any(
            word in q
            for word in [
                '申请',
                '条件',
                '资格',
                '需要什么',
                '要求'
            ]
        )
    ):
        return 'housing_loan_application'

    return 'general'


# =========================================================
# 2. 关键词匹配评分
# =========================================================

def keyword_score(question, item):

    content = ''.join([
        str(item.get('source', '')),
        str(item.get('institution', '')),
        str(item.get('category', '')),
        str(item.get('text', ''))
    ])

    content = re.sub(
        r'\s+',
        '',
        content
    ).lower()

    intent = detect_intent(question)

    # =====================================================
    # 信用卡自动还款
    # =====================================================

    if intent == 'credit_card_repayment':

        groups = [
            (
                ['牡丹信用卡', '信用卡'],
                1.0
            ),
            (
                [
                    '自动还款业务协议书',
                    '自动还款业务',
                    '自动还款'
                ],
                4.0
            ),
            (
                [
                    '还款账户',
                    '还款账号',
                    '还款卡'
                ],
                2.5
            ),
            (
                [
                    '自动扣款',
                    '扣款'
                ],
                2.0
            ),
            (
                [
                    '到期还款日',
                    '还款日'
                ],
                1.5
            ),
            (
                [
                    '开通',
                    '申请',
                    '办理'
                ],
                1.5
            )
        ]

    # =====================================================
    # 信用卡申请
    # =====================================================

    elif intent == 'credit_card_application':

        groups = [
            (
                ['牡丹信用卡', '信用卡'],
                1.0
            ),
            (
                [
                    '申领条件',
                    '申请条件',
                    '申领资格',
                    '申请资格'
                ],
                3.0
            ),
            (
                [
                    '年满十八周岁',
                    '十八周岁',
                    '18周岁'
                ],
                2.5
            ),
            (
                [
                    '完全民事行为能力'
                ],
                2.0
            ),
            (
                [
                    '资信状况良好',
                    '资信状况',
                    '信用良好'
                ],
                2.0
            ),
            (
                [
                    '有效身份证件',
                    '身份证件'
                ],
                1.5
            ),
            (
                [
                    '填写申请表',
                    '提交相关申请资料',
                    '申领个人主卡'
                ],
                1.5
            )
        ]

    # =====================================================
    # 借记卡密码锁定 / 解锁
    # =====================================================

    elif intent == 'debit_card_password':

        groups = [
            (
                ['借记卡'],
                1.0
            ),
            (
                [
                    '连续输错密码超过3次',
                    '连续输错密码',
                    '输错密码',
                    '超过3次'
                ],
                4.0
            ),
            (
                [
                    '锁定'
                ],
                3.0
            ),
            (
                [
                    '解除锁定',
                    '解锁'
                ],
                3.0
            ),
            (
                [
                    '密码重置',
                    '遗忘密码',
                    '忘记密码'
                ],
                3.0
            ),
            (
                [
                    '有效身份证件',
                    '营业网点'
                ],
                1.5
            )
        ]

    # =====================================================
    # 普通借记卡功能
    # =====================================================

    elif intent == 'debit_card_function':

        groups = [
            (
                ['借记卡'],
                1.0
            ),
            (
                [
                    '存取现金',
                    '现金'
                ],
                1.5
            ),
            (
                [
                    '转账结算',
                    '转账'
                ],
                1.5
            ),
            (
                [
                    '消费',
                    '理财',
                    '缴费'
                ],
                1.5
            ),
            (
                [
                    '电子银行',
                    '电子现金',
                    '闪付'
                ],
                1.0
            ),
            (
                [
                    '不提供透支',
                    '不得透支',
                    '透支'
                ],
                1.0
            )
        ]

    # =====================================================
    # 国际借记卡
    # =====================================================

    elif intent == 'international_debit_card':

        groups = [
            (
                [
                    '牡丹国际借记卡',
                    '国际借记卡'
                ],
                3.0
            ),
            (
                [
                    '消费',
                    '转账结算',
                    '存取现金'
                ],
                1.5
            ),
            (
                [
                    '外币账户',
                    '人民币账户'
                ],
                1.5
            ),
            (
                [
                    '境外',
                    '外汇'
                ],
                1.5
            ),
            (
                [
                    '牡丹威士卡',
                    '牡丹万事达卡'
                ],
                1.0
            )
        ]

    # =====================================================
    # 住房贷款
    # =====================================================

    elif intent == 'housing_loan_application':

        groups = [
            (
                [
                    '个人住房贷款',
                    '住房贷款'
                ],
                1.0
            ),
            (
                [
                    '贷款对象',
                    '借款人须同时具备',
                    '借款人'
                ],
                1.5
            ),
            (
                [
                    '稳定的职业和收入',
                    '稳定收入'
                ],
                1.5
            ),
            (
                [
                    '信用良好',
                    '偿还贷款本息',
                    '还款能力'
                ],
                1.2
            ),
            (
                [
                    '购房合同',
                    '购买住房的合同'
                ],
                1.2
            ),
            (
                [
                    '身份证件',
                    '经济收入证明',
                    '提供下列资料'
                ],
                1.2
            )
        ]

    # =====================================================
    # 通用问题
    # =====================================================

    else:

        cleaned = question

        stopwords = [
            '根据参考资料',
            '请问',
            '有哪些',
            '有什么',
            '需要满足哪些',
            '需要满足',
            '主要',
            '通常',
            '如何',
            '怎么',
            '是什么',
            '可以',
            '的',
            '吗'
        ]

        for word in sorted(
            stopwords,
            key=len,
            reverse=True
        ):
            cleaned = cleaned.replace(
                word,
                ''
            )

        parts = re.findall(
            r'[\u4e00-\u9fff]+|[a-zA-Z0-9]+',
            cleaned
        )

        terms = []

        for part in parts:

            if (
                len(part) >= 4
                and re.fullmatch(
                    r'[\u4e00-\u9fff]+',
                    part
                )
            ):
                terms.extend(
                    part[i:i + 2]
                    for i in range(
                        len(part) - 1
                    )
                )

            elif len(part) >= 2:

                terms.append(
                    part
                )

        terms = list(
            dict.fromkeys(terms)
        )

        if not terms:
            return 0.0

        matched = sum(
            1
            for word in terms
            if word.lower() in content
        )

        return (
            matched / len(terms)
        )

    # =====================================================
    # 计算领域关键词得分
    # =====================================================

    total_weight = sum(
        weight
        for _, weight in groups
    )

    matched_weight = 0

    for phrases, weight in groups:

        if any(
            phrase.lower() in content
            for phrase in phrases
        ):
            matched_weight += weight

    return (
        matched_weight / total_weight
        if total_weight
        else 0.0
    )


# =========================================================
# 3. 业务意图加分 / 无关片段降权
# =========================================================

def intent_score(question, item):

    intent = detect_intent(
        question
    )

    content = str(
        item.get(
            'text',
            ''
        )
    )

    content = re.sub(
        r'\s+',
        '',
        content
    )

    source = str(
        item.get(
            'source',
            ''
        )
    )

    score = 0.0

    # =====================================================
    # 信用卡自动还款
    # =====================================================

    if intent == 'credit_card_repayment':

        positive_terms = [
            '自动还款业务协议书',
            '自动还款',
            '还款账户',
            '自动扣款',
            '扣款',
            '到期还款日'
        ]

        negative_terms = [
            '申领条件及手续',
            '年满十八周岁',
            '申领个人主卡',
            '单位卡'
        ]

        # 文件名本身就是自动还款协议，强力加分
        if '自动还款' in source:
            score += 0.35

        for word in positive_terms:
            if word in content:
                score += 0.08

        for word in negative_terms:
            if word in content:
                score -= 0.05

    # =====================================================
    # 信用卡申请
    # =====================================================

    elif intent == 'credit_card_application':

        positive_terms = [
            '申领条件及手续',
            '年满十八周岁',
            '完全民事行为能力',
            '资信状况良好',
            '有效身份证件',
            '申领个人主卡',
            '填写申请表',
            '提交相关申请资料'
        ]

        negative_terms = [
            '还款顺序',
            '逾期',
            '违约金',
            '挂失',
            '销户',
            '欠款催收',
            '分期付款'
        ]

        for word in positive_terms:
            if word in content:
                score += 0.06

        for word in negative_terms:
            if word in content:
                score -= 0.06

    # =====================================================
    # 借记卡密码
    # =====================================================

    elif intent == 'debit_card_password':

        positive_terms = [
            '连续输错密码超过3次',
            '借记卡实施锁定',
            '锁定',
            '解除锁定',
            '密码重置',
            '遗忘密码',
            '有效身份证件',
            '营业网点'
        ]

        negative_terms = [
            '电子现金',
            '国际借记卡',
            '境外',
            '外币账户',
            '闪付'
        ]

        for word in positive_terms:
            if word in content:
                score += 0.08

        for word in negative_terms:
            if word in content:
                score -= 0.05

    # =====================================================
    # 借记卡功能
    # =====================================================

    elif intent == 'debit_card_function':

        positive_terms = [
            '存取现金',
            '转账结算',
            '消费',
            '理财',
            '缴费',
            '电子银行',
            '电子现金',
            '闪付'
        ]

        for word in positive_terms:
            if word in content:
                score += 0.05

    # =====================================================
    # 国际借记卡
    # =====================================================

    elif intent == 'international_debit_card':

        positive_terms = [
            '牡丹国际借记卡',
            '消费',
            '转账结算',
            '存取现金',
            '人民币账户',
            '外币账户',
            '境外'
        ]

        for word in positive_terms:
            if word in content:
                score += 0.05

    # =====================================================
    # 住房贷款
    # =====================================================

    elif intent == 'housing_loan_application':

        positive_terms = [
            '贷款对象',
            '借款人须同时具备',
            '申请住房贷款',
            '身份证件',
            '经济收入的证明',
            '购买住房合同',
            '信用良好',
            '偿还贷款本息的能力'
        ]

        negative_terms = [
            '违约责任',
            '合同发生纠纷',
            '仲裁',
            '提起诉讼',
            '处分抵押物',
            '合同终止'
        ]

        for word in positive_terms:
            if word in content:
                score += 0.06

        for word in negative_terms:
            if word in content:
                score -= 0.08

    return score


# =========================================================
# 4. 元数据分类匹配
# =========================================================

def metadata_score(question, item):

    intent = detect_intent(
        question
    )

    category = str(
        item.get(
            'category',
            ''
        )
    )

    score = 0.0

    # ---------------------------------
    # 信用卡申请
    # ---------------------------------

    if intent == 'credit_card_application':

        if category == '信用卡':
            score += 0.20

        elif category == '信用卡还款':
            score -= 0.08

        elif category in [
            '借记卡',
            '国际借记卡'
        ]:
            score -= 0.30

    # ---------------------------------
    # 信用卡自动还款
    # ---------------------------------

    elif intent == 'credit_card_repayment':

        if category == '信用卡还款':
            score += 0.40

        elif category == '信用卡':
            score += 0.05

        elif category in [
            '借记卡',
            '国际借记卡'
        ]:
            score -= 0.30

    # ---------------------------------
    # 借记卡密码
    # ---------------------------------

    elif intent == 'debit_card_password':

        if category == '借记卡':
            score += 0.30

        elif category == '国际借记卡':
            score -= 0.30

        elif category in [
            '信用卡',
            '信用卡还款'
        ]:
            score -= 0.25

    # ---------------------------------
    # 借记卡功能
    # ---------------------------------

    elif intent == 'debit_card_function':

        if category == '借记卡':
            score += 0.25

        elif category == '国际借记卡':
            score -= 0.15

    # ---------------------------------
    # 国际借记卡
    # ---------------------------------

    elif intent == 'international_debit_card':

        if category == '国际借记卡':
            score += 0.30

        elif category == '借记卡':
            score -= 0.10

    # ---------------------------------
    # 住房贷款
    # ---------------------------------

    elif intent == 'housing_loan_application':

        if category == '住房贷款':
            score += 0.25

    return score


# =========================================================
# 5. 混合检索与重排序
# =========================================================

def hybrid_search(
    question,
    top_k=4,
    required_terms=(),
):

    if not vector_store.ready:
        return []

    # 当前知识库规模不大，全部向量召回后再重排序
    vector_hits = vector_store.search(
        question,
        top_k=len(
            vector_store.metadata
        )
    )

    ranked = []

    for item in vector_hits:
        if required_terms:
            text = re.sub(r'\s+', '', item['text'])
            if not any(term in text for term in required_terms):
                continue

        vector_score = float(
            item.get(
                'score',
                0
            )
        )

        lexical_score = keyword_score(
            question,
            item
        )

        business_score = intent_score(
            question,
            item
        )

        meta_score = metadata_score(
            question,
            item
        )

        # -------------------------------------------------
        # 综合得分
        #
        # 向量语义：45%
        # 关键词：40%
        # 业务意图：动态加减分
        # 元数据：动态加减分
        # -------------------------------------------------

        combined_score = (
            0.45 * vector_score
            + 0.40 * lexical_score
            + business_score
            + meta_score
        )

        result = dict(
            item
        )

        result['vector_score'] = vector_score
        result['keyword_score'] = lexical_score
        result['intent_score'] = business_score
        result['metadata_score'] = meta_score
        result['hybrid_score'] = combined_score

        ranked.append(
            result
        )

    ranked.sort(key=lambda x: x['hybrid_score'], reverse=True)

    return ranked[:top_k]


# =========================================================
# 6. Chat API
# =========================================================

@router.post(
    '/chat',
    response_model=ChatResponse
)
def chat(
    req: ChatRequest
):

    q = req.question.strip()

    if not q:
        raise HTTPException(
            400,
            '问题不能为空'
        )

    # Only carry information over for a likely follow-up, not a new topic.
    previous = next((m.content.strip()[:1000] for m in reversed(req.history)
                     if m.role == 'user' and m.content.strip()), '')
    follow_up = q.startswith(('那', '那么', '这个', '它', '上面', '刚才', '还有呢')) or (
        len(q) <= 12 and q.rstrip('？?。').endswith(('呢', '怎么办', '怎么收费'))
    )
    retrieval_question = f'上一个问题：{previous}；本轮请回答：{q}' if previous and follow_up else q
    supplementary = '信用卡' in previous and re.fullmatch(
        r'(?:那(?:么)?)?(?:副卡|附属卡)(?:呢|怎么办|怎么申请)?[？?。！!]*', q
    )
    required_terms = ()
    if supplementary:
        product = '牡丹信用卡' if '牡丹' in previous else '信用卡'
        retrieval_question = f'{product}副卡的申请条件是什么？'
        required_terms = ('副卡', '附属卡')
    if not vector_store.ready:
        raise HTTPException(409, '知识库尚未建立，请先到知识库管理页建立索引')

    hits = relevant_hits(hybrid_search(retrieval_question, TOP_K, required_terms))
    if not hits:
        return ChatResponse(answer=REFUSAL, sources=[], status='insufficient_evidence')

    def sources(indexes):
        result = []
        for i in indexes:
            item = hits[i - 1]
            result.append(SourceItem(
                source=item['source'],
                chunk_id=item['chunk_id'],
                score=round(item['vector_score'], 4),
                text=item['text'],
                reference_id=i,
                publish_date=str(item['publish_date']) if item.get('publish_date') else None,
                document_status=str(item.get('document_status') or '待核验'),
                source_url=source_url(item),
            ))
        return result

    def retrieval_only(message='模型暂时不可用。以下是检索片段，不是生成的业务答复。'):
        return ChatResponse(
            answer=message,
            sources=sources(range(1, len(hits) + 1)),
            status='retrieval_only',
            notice=dated_notice(hits),
        )

    if not llm_service.enabled:
        return retrieval_only()
    try:
        proposed = llm_service.answer(retrieval_question, hits)
    except APIError:
        return retrieval_only()

    answer, cited = check_answer(proposed, len(hits))
    if not cited:
        if explicitly_insufficient(proposed):
            return ChatResponse(answer=answer, sources=[], status='insufficient_evidence')
        return retrieval_only('未能生成可核对引用的答复。以下仅是检索到的相关片段，请核对原文。')
    return ChatResponse(
        answer=answer,
        sources=sources(cited),
        notice=dated_notice([hits[i - 1] for i in cited]),
    )
