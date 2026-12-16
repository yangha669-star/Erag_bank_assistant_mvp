import unittest
from app.services.evidence import check_answer, dated_notice, relevant_hits, REFUSAL, VECTOR_FLOOR, VECTOR_STRONG

class EvidenceTests(unittest.TestCase):
    def test_irrelevant(self):
        self.assertEqual(relevant_hits([{'vector_score': .1, 'keyword_score': 0}]), [])

    def test_semantic_match(self):
        self.assertEqual(len(relevant_hits([{'vector_score': VECTOR_STRONG, 'keyword_score': 0}])), 1)

    def test_lexical_support_needs_semantic_floor(self):
        self.assertEqual(relevant_hits([{'vector_score': VECTOR_FLOOR - .01, 'keyword_score': 9}]), [])
        self.assertEqual(len(relevant_hits([{'vector_score': VECTOR_FLOOR, 'keyword_score': 1}])), 1)

    def test_missing_citation(self):
        self.assertEqual(check_answer('费率十个点。', 3), (REFUSAL, []))

    def test_invalid_reference(self):
        self.assertEqual(check_answer('条件见[资料1]，费率见[资料9]。', 3), (REFUSAL, []))

    def test_citation_without_answer(self):
        self.assertEqual(check_answer('[资料1]', 3), (REFUSAL, []))

    def test_resolve_only_cited_sources(self):
        self.assertEqual(check_answer('参见[资料2]，补充见[资料1][资料2]。', 3)[1], [2, 1])

    def test_model_refusal(self):
        self.assertEqual(check_answer('当前知识库资料不足，无法确认。[资料1]', 3), (REFUSAL, []))

    def test_old_or_undated_information(self):
        self.assertIn('历史版本', dated_notice([{'document_status':'历史资料', 'publish_date':'2009'}]))
        self.assertIn('待核验', dated_notice([{}]))

    def test_normalize_chinese_citation_brackets(self):
        self.assertEqual(check_answer('详见【资料２】与[来源1]。', 2),
                         ('详见[资料2]与[资料1]。', [2, 1]))

    def test_canonicalize_spaces_and_fullwidth_digits(self):
        self.assertEqual(check_answer('办理条件见[ 资料 ２ ]。', 3),
                         ('办理条件见[资料2]。', [2]))

    def test_partial_answer_not_mistaken_for_total_refusal(self):
        self.assertEqual(check_answer('办理方式见[资料1]。其余资料不足，无法确认。', 2)[1], [1])
