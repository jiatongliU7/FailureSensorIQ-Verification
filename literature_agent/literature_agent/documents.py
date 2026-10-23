"""Canonical documents, PDF ingestion and exact sentence/locator preservation."""
import io
import json
import re
from pathlib import Path
from .core import digest, load_corpus


def sentences(text):
    return [s.strip() for s in re.split(r'(?<=[.!?。！？])\s+|\n\s*\n', text) if s.strip()]


def document(identifier, title, text, **metadata):
    parts = sentences(text) if isinstance(text, str) else text
    doc = dict(id=str(identifier), title=title or 'Untitled', sentences=parts,
               url='', text_source='abstract', synthetic_demo=False, **{})
    doc.update(metadata)
    doc['locators'] = doc.get('locators') or [{'sentence_id': i} for i in range(len(parts))]
    doc['content_sha256'] = digest(parts)
    return doc


def read_corpus(path):
    docs = load_corpus(path)
    rows = [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]
    for doc, row in zip(docs, rows):
        for key in ('doi', 'authors', 'year', 'study_group', 'locators'):
            if key in row:
                doc[key] = row[key]
        if 'locators' in doc and (not isinstance(doc['locators'], list) or len(doc['locators']) != len(doc['sentences'])):
            raise ValueError('locators must align with sentences')
    return docs


def pdf_document(data, title, url='', max_pages=80):
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(data))
    parts, locators = [], []
    for page_index, page in enumerate(reader.pages[:max_pages]):
        for text in sentences(page.extract_text() or ''):
            locators.append({'page': page_index + 1, 'sentence_id': len(parts)})
            parts.append(text)
    if not parts:
        raise ValueError('PDF has no extractable text; OCR is not implemented')
    return document('pdf_' + digest(data.hex())[:24], title, parts, url=url,
                    text_source='pdf_text', locators=locators,
                    extraction_truncated=len(reader.pages) > max_pages)


def deduplicate(docs):
    result, seen = [], {}
    for doc in docs:
        doi = str(doc.get('doi') or '').lower().removeprefix('https://doi.org/')
        keys = [('id', doc['id']), ('title', re.sub(r'\W+', '', doc['title'].lower()))]
        if doi:
            keys.append(('doi', doi))
        if doc['sentences']:
            keys.append(('content', digest(doc['sentences'])))
        match = next((seen[k] for k in keys if k in seen), None)
        if match is None:
            match = len(result)
            result.append({**doc, 'source_records': []})
        target = result[match]
        record = {'id': doc['id'], 'url': doc.get('url', ''), 'provider': doc.get('provider', 'local')}
        for source_record in doc.get('source_records', []) + [record]:
            if source_record not in target['source_records']:
                target['source_records'].append(source_record)
        if len(' '.join(doc['sentences'])) > len(' '.join(target['sentences'])):
            records = target['source_records']
            result[match] = {**doc, 'source_records': records}
        for key in keys:
            seen[key] = match
    return result


def chunks(doc, max_chars):
    groups, current, length = [], [], 0
    for i, text in enumerate(doc['sentences']):
        if current and length + len(text) > max_chars:
            groups.append(current)
            current, length = [], 0
        current.append(i)
        length += len(text)
    if current:
        groups.append(current)
    return [{**doc, 'id': doc['id'] + '_chunk_' + str(n), 'parent_id': doc['id'],
             'original_ids': ids, 'sentences': [doc['sentences'][i] for i in ids]}
            for n, ids in enumerate(groups)]
