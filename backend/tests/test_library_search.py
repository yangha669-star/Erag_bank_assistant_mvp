import unittest
from app.services.library_search import search_chunks

class LibrarySearchTests(unittest.TestCase):
    def setUp(self):
        self.chunks = [
            {'source':'征信异议.md','chunk_id':1,'text':'本人信用报告中存在错误，可以向征信中心申请。'},
            {'source':'电子银行.md','chunk_id':2,'text':'身份需核验，仅能查询自己的信用报告。'},
            {'source':'房贷.md','chunk_id':0,'text':'房屋贷款可咨询 ICBC。'}
        ]

    def test_combined_query(self):
        self.assertEqual([r['source'] for r in search_chunks(self.chunks, '信用报告，异议')],
                         ['征信异议.md'])

    def test_missing_and_blank(self):
        self.assertEqual(search_chunks(self.chunks, '火星'), [])
        self.assertEqual(search_chunks(self.chunks, '  '), [])

    def test_case_insensitive(self):
        self.assertEqual(search_chunks(self.chunks, 'icbc')[0]['chunk_id'], 0)

    def test_match_after_long_prefix(self):
        text = '甲' * 700 + '住房贷款'
        result = search_chunks([{'source':'档案.md','chunk_id':3,'text':text}], '住房贷款', 1)
        self.assertIn('住房贷款', result[0]['excerpt'])
        self.assertTrue(result[0]['excerpt'].startswith('…'))

    def test_limit(self):
        self.assertEqual(len(search_chunks(self.chunks, '信用报告', 1)), 1)
