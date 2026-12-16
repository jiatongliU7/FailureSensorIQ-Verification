import asyncio
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from literature_agent.agent import LiteratureAgent, normalize_claim
from literature_agent.api import create_server
from literature_agent.config import Settings
from literature_agent.core import SCHEMA, retrieve
from literature_agent.documents import document, chunks, deduplicate
from literature_agent.evaluation import evaluate
from literature_agent.models import Completion, HTTPModel
from literature_agent.sources import RemoteSearch
from literature_agent.transport import fetch_public_pdf

ROOT = Path(__file__).resolve().parents[1]


class Model:
    model = 'deterministic-test-double'
    identity = 'fixture-v1'
    def __init__(self, forged=False, conflict=False, fail=False):
        self.prompts = []
        self.forged, self.conflict, self.fail = forged, conflict, fail
    def generate(self, messages, schema):
        self.prompts.append(messages)
        if self.fail: raise RuntimeError('Provider unavailable')
        docs = json.loads(messages[1]['content'])['documents']
        doc = docs[0]
        contrary = self.conflict and 'opposite' in doc['title']
        result = {'verdict': 'REFUTED' if contrary else 'SUPPORTED', 'reason': 'Fixture judgement, not actual scientific reasoning.',
                  'evidence': [{'doc_id': 'invented' if self.forged else doc['doc_id'], 'sentence_ids': [0],
                                'stance': 'CONTRADICTS' if contrary else 'SUPPORTS',
                                'conditions': ['fixed load'], 'explanation': 'Fixture explanation.'}], 'limitations': []}
        return Completion(json.dumps(result), {'input_tokens': 100, 'output_tokens': 20, 'cost_usd': None})


class Provider:
    name = 'fixture'
    def __init__(self, docs=None, fail=False):
        self.docs = docs if docs is not None else [document('d1', 'motor vibration', ['Motor bearing damage increased vibration at fixed load.'], synthetic_demo=True, locators=[{'page': 3, 'sentence_id': 0}])]
        self.fail = fail
    def search(self, query, limit):
        if self.fail: raise RuntimeError('unavailable')
        return self.docs[:limit]


@contextmanager
def running_server(server):
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try: yield f'http://127.0.0.1:{server.server_port}'
    finally:
        server.shutdown(); server.server_close(); thread.join(timeout=3)


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.cfg = Settings(data_dir=self.temp.name, top_k=2)
    def agent(self, model=None, providers=None):
        return LiteratureAgent(self.cfg, model=model, providers=providers if providers is not None else [Provider()])

    def test_pipeline_exact_quote_locator_and_saved_report(self):
        agent = self.agent(Model())
        r = agent.verify('motor vibration')
        self.assertEqual((r['status'], r['verdict']), ('completed', 'SUPPORTED'))
        e = r['evidence'][0]
        self.assertEqual(e['quotes'][0]['locator']['page'], 3)
        self.assertEqual(e['quotes'][0]['text'], Provider().docs[0]['sentences'][0])
        self.assertEqual(agent.store.get('report', r['run_id'])['run_id'], r['run_id'])
        self.assertEqual(agent.store.get('evidence', e['evidence_id']), e)
        self.assertFalse(r['simulation_handoff']['ready_to_simulate'])
        self.assertIsNotNone(r['synthesis'])

    def test_cache_reuses_extraction_without_billing_again(self):
        model = Model(); agent = self.agent(model)
        agent.verify('motor vibration')
        r = agent.verify('motor vibration')
        self.assertGreaterEqual(r['metrics']['model_cache_hits'], 1)
        self.assertEqual(r['model_calls'][0]['usage']['input_tokens'], 0)
        self.assertEqual(len(model.prompts), 2)
        model.identity = 'new-model'
        other = self.agent(model)
        r = other.verify('motor vibration')
        self.assertEqual(r['metrics']['model_cache_hits'], 0)

    def test_forgery_and_model_failure_fail_closed(self):
        for model in (Model(forged=True), Model(fail=True)):
            r = self.agent(model).verify('motor vibration')
            self.assertEqual(r['status'], 'partial_error')
            self.assertEqual(r['verdict'], 'INCONCLUSIVE')

    def test_conflict_not_majority_vote(self):
        docs = Provider().docs + [document('d2', 'opposite motor vibration result', 'Motor vibration did not increase at fixed load.')]
        r = self.agent(Model(conflict=True), [Provider(docs)]).verify('motor vibration')
        self.assertEqual(r['verdict'], 'INCONCLUSIVE')
        self.assertEqual({e['stance'] for e in r['evidence']}, {'SUPPORTS', 'CONTRADICTS'})

    def test_search_failure_is_not_empty_evidence(self):
        r = self.agent(Model(), [Provider(fail=True)]).verify('motor vibration')
        self.assertEqual(r['status'], 'partial_error')
        self.assertEqual(r['errors'][0]['stage'], 'search')

    def test_metadata_only_and_retracted_are_not_evidence(self):
        for doc in [document('meta', 'motor vibration', ''), document('retracted', 'motor vibration', 'Motor vibration.', retracted=True)]:
            model = Model()
            r = self.agent(model, [Provider([doc])]).verify('motor vibration')
            self.assertEqual(r['status'], 'no_evidence')
            self.assertEqual(model.prompts, [])

    def test_budget_abstains(self):
        self.cfg.max_model_calls = 1
        r = self.agent(Model()).verify('motor vibration')
        self.assertEqual(r['verdict'], 'INCONCLUSIVE')
        self.assertTrue(any(e['stage'] == 'budget' for e in r['errors']))

    def test_empty_retrieval_and_chunk_indices(self):
        self.assertEqual(retrieve('motor', [], 3), [])
        doc = document('d', 'motor', ['Motor one.', 'Motor two.', 'Motor three.'])
        groups = chunks(doc, 12)
        self.assertEqual([c['original_ids'] for c in groups], [[0], [1], [2]])

    def test_duplicate_doi_is_one_publication(self):
        docs = [document('a', 'first', 'Motor.', doi='https://doi.org/10.1/X'), document('b', 'second', 'Motor longer.', doi='10.1/x')]
        merged = deduplicate(docs)
        self.assertEqual(len(merged), 1)
        self.assertEqual(len(merged[0]['source_records']), 2)

    def test_gold_never_enters_model_or_queries(self):
        model = Model(); agent = self.agent(model)
        summary = evaluate(agent, [{'claim': 'motor vibration', 'gold': 'SUPPORTED', 'secret_gold': 'SECRET_SENTINEL', 'gold_documents': ['d1'], 'gold_evidence': [{'doc_id': 'd1', 'sentence_ids': [0]}]}])
        self.assertNotIn('SECRET_SENTINEL', json.dumps(model.prompts))
        self.assertEqual(summary['accuracy_including_errors'], 1)
        self.assertEqual(summary['evidence_precision'], 1)
        self.assertEqual(summary['retrieval_recall'], 1)

    def test_evaluation_errors_remain_in_denominator(self):
        summary = evaluate(self.agent(Model(fail=True)), [{'claim': 'motor vibration', 'gold': 'INCONCLUSIVE'}])
        self.assertEqual(summary['accuracy_including_errors'], 0)
        self.assertEqual(summary['confusion_matrix']['INCONCLUSIVE']['ERROR'], 1)
        summary = evaluate(self.agent(), [{'claim': 'motor vibration', 'gold': 'INCONCLUSIVE'}], dry_run=True)
        self.assertIsNone(summary['accuracy_including_errors'])

    def test_no_evidence_is_valid_abstention_not_execution_failure(self):
        summary = evaluate(self.agent(Model(), [Provider([])]), [{'claim': 'motor vibration', 'gold': 'INCONCLUSIVE'}])
        self.assertEqual(summary['accuracy_including_errors'], 1)
        self.assertEqual(summary['confusion_matrix']['INCONCLUSIVE']['INCONCLUSIVE'], 1)

    def test_batch_prevalidates_before_calling_model(self):
        model = Model()
        with self.assertRaises(ValueError): self.agent(model).batch(['motor vibration', {'claim': ''}])
        self.assertEqual(model.prompts, [])

    def test_api_auth_input_validation_and_report_fetch(self):
        with patch.dict(os.environ, {'LIT_API_TOKEN': 'test-token'}):
            server = create_server(self.agent(), port=0)
        with running_server(server) as url:
            with self.assertRaises(HTTPError) as error: urlopen(url + '/health')
            self.assertEqual(error.exception.code, 401)
            headers = {'Authorization': 'Bearer test-token', 'Content-Type': 'application/json'}
            with urlopen(Request(url + '/v1/verify', data=json.dumps({'claim': 'motor vibration', 'dry_run': True}).encode(), headers=headers)) as response:
                report = json.load(response)
            self.assertEqual(report['status'], 'dry_run')
            with urlopen(Request(url + '/v1/reports/' + report['run_id'], headers=headers)) as response:
                self.assertEqual(json.load(response)['run_id'], report['run_id'])
            for payload in ({'claim': 'x', 'model_base_url': 'http://arbitrary'}, {'claim': 'x', 'dry_run': 'false'}):
                with self.assertRaises(HTTPError) as error: urlopen(Request(url + '/v1/verify', data=json.dumps(payload).encode(), headers=headers))
                self.assertEqual(error.exception.code, 400)
        with patch.dict(os.environ, {'LIT_API_TOKEN': ''}):
            with self.assertRaises(ValueError): create_server(self.agent(), host='0.0.0.0', port=0)

    def test_openai_http_auth_schema_and_usage(self):
        received = []
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args): pass
            def do_POST(self):
                received.append((self.path, self.headers.get('Authorization'), json.loads(self.rfile.read(int(self.headers['Content-Length'])))))
                body = json.dumps({'choices': [{'finish_reason': 'stop', 'message': {'content': '{}'}}], 'usage': {'prompt_tokens': 10, 'completion_tokens': 5}}).encode()
                self.send_response(200); self.end_headers(); self.wfile.write(body)
        with running_server(ThreadingHTTPServer(('127.0.0.1', 0), Handler)) as url:
            self.cfg.model_backend = 'openai_compatible'; self.cfg.model = 'fixture-model'; self.cfg.model_base_url = url + '/v1'
            self.cfg.input_usd_per_million = 1; self.cfg.output_usd_per_million = 2
            with patch.dict(os.environ, {'LIT_MODEL_API_KEY': 'fixture-only-secret'}):
                result = HTTPModel(self.cfg).generate([{'role': 'user', 'content': 'test'}], SCHEMA)
        self.assertEqual(received[0][0], '/v1/chat/completions')
        self.assertEqual(received[0][1], 'Bearer fixture-only-secret')
        self.assertTrue(received[0][2]['response_format']['json_schema']['strict'])
        wire_schema = received[0][2]['response_format']['json_schema']['schema']
        self.assertNotIn('uniqueItems', wire_schema['properties']['evidence']['items']['properties']['sentence_ids'])
        self.assertAlmostEqual(result.usage['cost_usd'], .00002)

    def test_provider_parsers(self):
        class Transport:
            def json(self, url, **kwargs):
                if 'openalex' in url: return {'results': [{'id': 'W1', 'title': 'Motor', 'abstract_inverted_index': {'vibration.': [1], 'Motor': [0]}}]}
                return {'data': [{'paperId': 'S1', 'title': 'Motor', 'abstract': None}]}
            def request(self, url):
                return b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>http://arxiv.org/abs/1</id><title>Motor</title><summary>Motor vibration.</summary><link title="pdf" href="https://arxiv.org/pdf/1"/></entry></feed>'
        transport = Transport()
        self.assertEqual(RemoteSearch('openalex', transport=transport).search('motor', 1)[0]['sentences'], ['Motor vibration.'])
        self.assertEqual(RemoteSearch('semantic_scholar', transport=transport).search('motor', 1)[0]['sentences'], [])
        self.assertEqual(RemoteSearch('arxiv', transport=transport).search('motor', 1)[0]['pdf_url'], 'https://arxiv.org/pdf/1')

    def test_pdf_downloader_blocks_private_targets(self):
        with self.assertRaises(ValueError): fetch_public_pdf('http://127.0.0.1/file.pdf')
        with patch('socket.getaddrinfo', return_value=[(2, 1, 6, '', ('127.0.0.1', 443))]):
            with self.assertRaises(ValueError): fetch_public_pdf('https://example.com/file.pdf')

    def test_pdf_page_locators_and_ingest_roundtrip(self):
        try:
            from pypdf import PdfWriter
            from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject
        except ImportError: self.skipTest('Install optional PDF dependency')
        import io
        from literature_agent.documents import pdf_document, read_corpus
        writer = PdfWriter()
        for text in ('Motor vibration increased.', 'Motor load was fixed.'):
            page = writer.add_blank_page(width=300, height=300)
            font = DictionaryObject({NameObject('/Type'): NameObject('/Font'), NameObject('/Subtype'): NameObject('/Type1'), NameObject('/BaseFont'): NameObject('/Helvetica')})
            page[NameObject('/Resources')] = DictionaryObject({NameObject('/Font'): DictionaryObject({NameObject('/F1'): writer._add_object(font)})})
            stream = DecodedStreamObject()
            stream.set_data(('BT /F1 12 Tf 10 200 Td (' + text + ') Tj ET').encode())
            page[NameObject('/Contents')] = writer._add_object(stream)
        buf = io.BytesIO(); writer.write(buf)
        doc = pdf_document(buf.getvalue(), 'Synthetic PDF test')
        self.assertEqual([loc['page'] for loc in doc['locators']], [1, 2])
        self.assertIn('Motor vibration increased.', doc['sentences'])
        limited = pdf_document(buf.getvalue(), 'Synthetic PDF test', max_pages=1)
        self.assertTrue(limited['extraction_truncated'])
        path = Path(self.temp.name) / 'corpus.jsonl'
        path.write_text(json.dumps(doc) + '\n')
        self.assertEqual(read_corpus(path)[0]['locators'], doc['locators'])

    def test_mcp_stdio_handshake_and_tool(self):
        try:
            from mcp import ClientSession, StdioServerParameters
            from mcp.client.stdio import stdio_client
        except ImportError: self.skipTest('Install optional MCP dependency')
        config = Path(self.temp.name) / 'config.json'
        config.write_text(json.dumps({'data_dir': str(Path(self.temp.name)/'mcp'), 'corpus_paths': [str(ROOT/'examples/demo_corpus.jsonl')]}))
        async def check():
            params = StdioServerParameters(command=sys.executable, args=['-m', 'literature_agent', '--config', str(config), 'mcp'], cwd=str(ROOT))
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    listing = await session.list_tools()
                    self.assertIn('verify_claim', [t.name for t in listing.tools])
                    result = await session.call_tool('verify_claim', {'claim': 'motor current', 'dry_run': True})
                    self.assertFalse(result.isError)
                    self.assertIn('dry_run', str(result.content))
                    report = json.loads(next(c.text for c in result.content if c.type == 'text'))
                    trace = await session.call_tool('get_run_trace', {'run_id': report['run_id']})
                    self.assertFalse(trace.isError)
                    self.assertIn('run_finished', str(trace.content))
        asyncio.run(check())


if __name__ == '__main__': unittest.main()
