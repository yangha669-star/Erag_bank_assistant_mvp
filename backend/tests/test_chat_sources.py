import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from app.schemas import ChatRequest


def load_chat_router():
    path = Path(__file__).resolve().parents[1] / 'app' / 'routers' / 'chat.py'
    spec = importlib.util.spec_from_file_location('chat_router_for_tests', path)
    module = importlib.util.module_from_spec(spec)
    dependencies = SimpleNamespace(vector_store=None, llm_service=None)
    with patch.dict(sys.modules, {'app.dependencies': dependencies}):
        spec.loader.exec_module(module)
    return module


class ChatSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chat = load_chat_router()

    def test_follow_up_focuses_on_supplementary_card_and_keeps_full_cited_text(self):
        chat = self.chat
        main = {'source': '章程.pdf', 'chunk_id': 1, 'text': '正文' * 300, 'vector_score': .8}
        clause = '支持副卡办理的资料原文'
        supplementary = {**main, 'chunk_id': 2, 'text': main['text'] + clause}
        request = ChatRequest(question='那副卡呢？', history=[
            {'role': 'user', 'content': '牡丹信用卡申请需要满足哪些条件？'},
        ])
        with (
            patch.object(chat, 'vector_store') as store,
            patch.object(chat, 'hybrid_search', return_value=[main, supplementary]) as search,
            patch.object(chat, 'llm_service') as model,
        ):
            store.ready = True
            model.enabled = True
            model.answer.return_value = '见[ 资料 ２ ]。'
            result = chat.chat(request)

        self.assertEqual(search.call_args.args[0], '牡丹信用卡副卡的申请条件是什么？')
        self.assertIn('副卡', search.call_args.args[2])
        self.assertEqual(result.answer, '见[资料2]。')
        self.assertEqual([source.reference_id for source in result.sources], [2])
        self.assertTrue(result.sources[0].text.endswith(clause))

    def test_unrelated_question_does_not_reuse_prior_card_context(self):
        chat = self.chat
        request = ChatRequest(question='怎么做番茄炒蛋？', history=[
            {'role': 'user', 'content': '牡丹信用卡申请需要满足哪些条件？'},
        ])
        with (
            patch.object(chat, 'vector_store') as store,
            patch.object(chat, 'hybrid_search', return_value=[]) as search,
            patch.object(chat, 'llm_service') as model,
        ):
            store.ready = True
            result = chat.chat(request)
        self.assertEqual(search.call_args.args[0], request.question)
        self.assertEqual(result.status, 'insufficient_evidence')
        model.answer.assert_not_called()
