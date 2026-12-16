from pathlib import Path
import json

_SOURCE_CATALOG = Path(__file__).resolve().parents[2] / 'data' / 'source_catalog.json'

def infer_document_metadata(source):
    if _SOURCE_CATALOG.is_file():
        catalog = json.loads(_SOURCE_CATALOG.read_text(encoding='utf-8'))
        if source in catalog:
            return dict(catalog[source])


    # 去掉文件名中的空格，避免中文命名格式影响识别
    name = source.replace(' ', '').lower()

    # 牡丹信用卡章程
    if '牡丹信用卡章程' in name:
        return {
            'institution': '中国工商银行',
            'category': '信用卡',
            'publish_date': '2026-04',
            'document_status': '现行资料'
        }

    # 信用卡个人卡领用合约
    if '领用合约' in name and '个人卡' in name and '国际借记卡' not in name:
        return {
            'institution': '中国工商银行',
            'category': '信用卡',
            'publish_date': '2026-04',
            'document_status': '现行资料'
        }

    # 信用卡单位卡领用合约
    if '领用合约' in name and '单位卡' in name:
        return {
            'institution': '中国工商银行',
            'category': '信用卡',
            'publish_date': '2026-04',
            'document_status': '现行资料'
        }

    # 信用卡自动还款
    if '自动还款' in name:
        return {
            'institution': '中国工商银行',
            'category': '信用卡还款',
            'publish_date': '2026-04',
            'document_status': '现行资料'
        }

    # 普通借记卡
    if '借记卡章程' in name and '国际借记卡' not in name:
        return {
            'institution': '中国工商银行',
            'category': '借记卡',
            'publish_date': '2026',
            'document_status': '现行资料'
        }

    # 电子银行
    if '电子银行章程' in name:
        return {
            'institution': '中国工商银行',
            'category': '电子银行',
            'publish_date': '2026-04',
            'document_status': '现行资料'
        }

    # 国际借记卡章程
    if '国际借记卡章程' in name:
        return {
            'institution': '中国工商银行',
            'category': '国际借记卡',
            'publish_date': '2026-04',
            'document_status': '现行资料'
        }

    # 国际借记卡领用合约
    if '国际借记卡' in name and '领用合约' in name:
        return {
            'institution': '中国工商银行',
            'category': '国际借记卡',
            'publish_date': '2026-04',
            'document_status': '现行资料'
        }

    return {
        'institution': '待核验',
        'category': '其他业务',
        'publish_date': '未知',
        'document_status': '待核验'
    }


def chunk_text(
    text,
    source,
    chunk_size,
    overlap,
    metadata=None
):
    if overlap >= chunk_size:
        raise ValueError(
            'overlap must be smaller than chunk_size'
        )

    chunks = []
    start = 0
    cid = 0
    n = len(text)

    metadata = metadata or {}

    while start < n:

        end = min(
            start + chunk_size,
            n
        )

        if end < n:

            cut = max(
                text.rfind('\n', start, end),
                text.rfind('。', start, end),
                text.rfind('；', start, end)
            )

            if cut > start + chunk_size // 2:
                end = cut + 1

        piece = text[start:end].strip()

        if piece:

            item = {
                'source': source,
                'chunk_id': cid,
                'text': piece
            }

            # 加入机构、业务类型、时间等元数据
            item.update(metadata)

            chunks.append(item)

            cid += 1

        if end >= n:
            break

        start = max(
            end - overlap,
            start + 1
        )

    return chunks