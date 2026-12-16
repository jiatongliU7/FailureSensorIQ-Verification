"""Exact lexical retrieval for one fixed local corpus snapshot."""

from array import array
from collections import Counter, OrderedDict
from copy import deepcopy
from heapq import nsmallest
import math
from threading import Lock

from .core import tokens


class LocalSearch:
    """An agent owns this index. Reload the agent to replace its corpus and cache."""

    name = "local"

    def __init__(self, docs, cache_size=256):
        self.docs = tuple(docs)
        self._lock = Lock()
        self._cache = OrderedDict()
        self._capacity = cache_size
        self._postings = {}
        lengths = []
        for i, doc in enumerate(self.docs):
            counts = Counter(tokens(doc["title"] + " " + " ".join(doc["sentences"])))
            lengths.append(sum(counts.values()))
            for term, freq in counts.items():
                if term not in self._postings:
                    self._postings[term] = array("I"), array("d")
                indices, weights = self._postings[term]
                indices.append(i)
                weights.append(freq)

        # Replace term counts in place with exact BM25 contributions. Keep the
        # expression and accumulation order of core.retrieve, including ties.
        size = len(self.docs)
        avg = sum(lengths) / max(size, 1) or 1
        for indices, weights in self._postings.values():
            df = len(indices)
            idf = math.log(1 + (size - df + 0.5) / (df + 0.5))
            for pos, i in enumerate(indices):
                freq = weights[pos]
                weights[pos] = (
                    idf * freq * 2.5 / (freq + 1.5 * (0.25 + 0.75 * lengths[i] / avg))
                )

    def _rank(self, query, limit):
        scores = {}
        for term in set(tokens(query)):
            posting = self._postings.get(term)
            if posting is None:
                continue
            for i, contribution in zip(*posting):
                scores[i] = scores.get(i, 0.0) + contribution
        top = nsmallest(
            limit, scores, key=lambda i: (-scores[i], self.docs[i]["id"], i)
        )
        return tuple((i, round(scores[i], 6)) for i in top)

    def lookup(self, query, limit):
        if limit < 1:
            raise ValueError("top_k must be positive")
        key = (query, limit)
        with self._lock:
            ranked = self._cache.get(key)
            if ranked is not None:
                self._cache.move_to_end(key)
        hit = ranked is not None
        if not hit:
            ranked = self._rank(query, limit)
            if self._capacity:
                with self._lock:
                    self._cache[key] = ranked
                    self._cache.move_to_end(key)
                    if len(self._cache) > self._capacity:
                        self._cache.popitem(last=False)
        # No shared mutable sentences or locators escape via a search result.
        return [
            dict(deepcopy(self.docs[i]), retrieval_score=score) for i, score in ranked
        ], hit

    def search(self, query, limit):
        return self.lookup(query, limit)[0]
