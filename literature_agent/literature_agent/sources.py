"""Replaceable search providers; metadata-only results are never evidence."""
from concurrent.futures import ThreadPoolExecutor
import os
import re
import threading
import time
from typing import Protocol
from urllib.parse import urlencode
import xml.etree.ElementTree as ET
from .index import LocalSearch
from .documents import document, deduplicate
from .transport import Transport


class SearchProvider(Protocol):
    name: str
    def search(self, query: str, limit: int) -> list[dict]: ...


class RemoteSearch:
    _arxiv_lock = threading.Lock()
    _last_arxiv = 0.0
    def __init__(self, name, timeout=20, transport=None):
        self.name = name
        self.transport = transport or Transport(timeout)

    def search(self, query, limit):
        if self.name == 'arxiv':
            with self._arxiv_lock:
                time.sleep(max(0, 3 - (time.monotonic() - RemoteSearch._last_arxiv)))
                RemoteSearch._last_arxiv = time.monotonic()
                raw = self.transport.request('https://export.arxiv.org/api/query?' + urlencode({'search_query': 'all:' + query, 'max_results': limit}))
            root = ET.fromstring(raw)
            ns = {'a': 'http://www.w3.org/2005/Atom'}
            return [document(e.findtext('a:id', '', ns), e.findtext('a:title', '', ns).strip(),
                             e.findtext('a:summary', '', ns), url=e.findtext('a:id', '', ns), provider=self.name,
                             pdf_url=next((x.attrib['href'] for x in e.findall('a:link', ns) if x.attrib.get('title') == 'pdf'), ''),
                             authors=[x.findtext('a:name', '', ns) for x in e.findall('a:author', ns)])
                    for e in root.findall('a:entry', ns)]
        if self.name == 'openalex':
            params = {'search': query, 'per_page': limit}
            if os.getenv('OPENALEX_API_KEY'): params['api_key'] = os.environ['OPENALEX_API_KEY']
            reply = self.transport.json('https://api.openalex.org/works?' + urlencode(params))
            docs = []
            for row in reply.get('results', []):
                index = row.get('abstract_inverted_index') or {}
                words = sorted((pos, word) for word, positions in index.items() for pos in positions)
                docs.append(document(row['id'], row.get('title'), ' '.join(word for _, word in words),
                    url=row.get('doi') or row['id'], doi=row.get('doi'), year=row.get('publication_year'),
                    provider=self.name, retracted=row.get('is_retracted', False),
                    pdf_url=(row.get('best_oa_location') or {}).get('pdf_url') or ''))
            return docs
        if self.name == 'semantic_scholar':
            params = {'query': query, 'limit': limit, 'fields': 'title,abstract,authors,year,url,externalIds,openAccessPdf'}
            headers = {'x-api-key': os.environ['SEMANTIC_SCHOLAR_API_KEY']} if os.getenv('SEMANTIC_SCHOLAR_API_KEY') else {}
            reply = self.transport.json('https://api.semanticscholar.org/graph/v1/paper/search?' + urlencode(params), headers=headers)
            return [document(r['paperId'], r.get('title'), r.get('abstract') or '', url=r.get('url') or '',
                    doi=(r.get('externalIds') or {}).get('DOI'), year=r.get('year'), provider=self.name,
                    authors=[a.get('name') for a in r.get('authors', [])],
                    pdf_url=(r.get('openAccessPdf') or {}).get('url') or '') for r in reply.get('data', [])]
        raise ValueError('Unknown provider')


class SearchEngine:
    def __init__(self, settings, store, docs, providers=None):
        self.settings, self.store = settings, store
        self.call_gate = threading.BoundedSemaphore(settings.max_search_concurrency)
        self.providers = providers if providers is not None else [
            LocalSearch(docs, settings.local_cache_size) if name == 'local'
            else RemoteSearch(name, settings.search_timeout)
            for name in settings.sources
        ]

    def _search(self, provider, query):
        with self.call_gate:
            return provider.search(query, self.settings.per_source_limit)

    def search(self, queries):
        def one(task):
            provider, query = task
            key = [provider.name, query, self.settings.per_source_limit]
            try:
                if type(provider) is LocalSearch:
                    docs, hit = provider.lookup(query, self.settings.per_source_limit)
                elif provider.name == 'local':
                    docs, hit = self._search(provider, query), False
                else:
                    docs, hit = self.store.get_or_compute(
                        'search-v1', key, self.settings.search_ttl_seconds,
                        lambda: self._search(provider, query))
                return docs, {'provider': provider.name, 'query': query, 'cached': hit, 'count': len(docs)}
            except Exception as exc:
                event = {'provider': provider.name, 'query': query, 'error': type(exc).__name__}
                # Only known transport diagnostics are safe to expose; custom provider exceptions may contain secrets.
                message = str(exc)
                if re.fullmatch(r'Provider returned HTTP [0-9]{3}', message) or message in {'Provider connection failed or timed out', 'Provider returned invalid JSON', 'Provider response exceeds size limit'}:
                    event['detail'] = message
                return [], event
        tasks = [(provider, query) for query in queries for provider in self.providers]
        if len(tasks) <= 1 or all(type(provider) is LocalSearch for provider, _ in tasks):
            results = list(map(one, tasks))
        else:
            with ThreadPoolExecutor(max_workers=self.settings.workers) as pool:
                results = list(pool.map(one, tasks))
        return deduplicate([d for docs, _ in results for d in docs]), [event for _, event in results]
