"""Server-owned configuration. API callers cannot supply model URLs or credentials."""
from dataclasses import asdict, dataclass, field
import json
import math
import os
from pathlib import Path


@dataclass
class Settings:
    data_dir: str = "runs/service"
    corpus_paths: list[str] = field(default_factory=list)
    requirements_path: str | None = None
    sources: list[str] = field(default_factory=lambda: ["local"])
    model_backend: str = "none"
    model: str = ""
    model_base_url: str = ""
    model_key_env: str = "LIT_MODEL_API_KEY"
    response_format: str = "json_schema"
    model_extra: dict = field(default_factory=dict)
    ollama_think: bool | None = None
    input_usd_per_million: float | None = None
    output_usd_per_million: float | None = None
    timeout: float = 60
    search_timeout: float = 20
    search_ttl_seconds: int = 86400
    model_cache: bool = True
    constrain_document_ids: bool = False
    max_search_rounds: int = 3
    max_total_queries: int = 8
    max_queries: int = 3
    per_source_limit: int = 5
    top_k: int = 5
    workers: int = 3
    max_batch: int = 100
    max_model_calls: int = 10
    max_context_chars: int = 30000
    chunk_chars: int = 7000
    chunks_per_document: int = 2
    fetch_fulltext: bool = False
    max_pdf_bytes: int = 15000000
    max_pdf_pages: int = 80
    api_host: str = "127.0.0.1"
    api_port: int = 8765
    api_key_env: str = "LIT_API_TOKEN"
    local_cache_size: int = 256
    batch_workers: int = 1
    max_search_concurrency: int = 8
    max_model_concurrency: int = 8

    @classmethod
    def load(cls, path=None):
        data = json.loads(Path(path).read_text(encoding="utf-8")) if path else {}
        if not isinstance(data, dict):
            raise ValueError("Config must be a JSON object")
        unknown = set(data) - set(cls.__dataclass_fields__)
        if unknown:
            raise ValueError("Unknown config fields: " + ", ".join(sorted(unknown)))
        cfg = cls(**data)
        base = Path(path).resolve().parent if path else Path.cwd()
        if not isinstance(cfg.data_dir, str) or not isinstance(cfg.corpus_paths, list) or any(not isinstance(x, str) for x in cfg.corpus_paths):
            raise ValueError("Invalid data_dir/corpus_paths")
        cfg.data_dir = str((base / cfg.data_dir).resolve())
        cfg.corpus_paths = [str((base / p).resolve()) for p in cfg.corpus_paths]
        if cfg.requirements_path is not None:
            if not isinstance(cfg.requirements_path, str) or not cfg.requirements_path.strip():
                raise ValueError('requirements_path must be a nonempty path or null')
            cfg.requirements_path = str((base / cfg.requirements_path).resolve())
        cfg.model = os.environ.get("LIT_MODEL", cfg.model)
        cfg.model_base_url = os.environ.get("LIT_MODEL_BASE_URL", cfg.model_base_url)
        cfg.model_backend = os.environ.get("LIT_MODEL_BACKEND", cfg.model_backend)
        cfg.validate()
        return cfg

    def validate(self):
        if self.requirements_path is not None and (not isinstance(self.requirements_path, str) or not self.requirements_path.strip()):
            raise ValueError('requirements_path must be a nonempty path or null')
        if self.model_backend not in {"none", "ollama", "openai_compatible"}:
            raise ValueError("model_backend must be none, ollama, or openai_compatible")
        if self.ollama_think is not None and (type(self.ollama_think) is not bool or self.model_backend != 'ollama'):
            raise ValueError('ollama_think must be boolean and requires the Ollama backend')
        if self.response_format not in {"json_schema", "json_object", "none"}:
            raise ValueError("Invalid response_format")
        if not isinstance(self.sources, list) or not self.sources or any(s not in {"local", "arxiv", "openalex", "semantic_scholar"} for s in self.sources):
            raise ValueError("Invalid literature sources")
        if len(self.sources) != len(set(self.sources)):
            raise ValueError("Duplicate source names")
        for key in ["model", "model_base_url", "model_key_env", "api_key_env", "api_host"]:
            if not isinstance(getattr(self, key), str):
                raise ValueError(f"{key} must be text")
        if not isinstance(self.model_extra, dict) or set(self.model_extra) - {"temperature", "max_tokens", "max_completion_tokens", "reasoning_effort", "seed", "num_predict", "num_ctx"}:
            raise ValueError("model_extra contains unsupported options")
        for key in ["model_cache", "fetch_fulltext", "constrain_document_ids"]:
            if type(getattr(self, key)) is not bool:
                raise ValueError(f"{key} must be boolean")
        for key in ["max_search_rounds", "max_total_queries", "max_queries", "per_source_limit", "top_k", "workers", "max_batch", "max_model_calls", "max_context_chars", "chunk_chars", "chunks_per_document", "max_pdf_bytes", "max_pdf_pages", "search_ttl_seconds", "api_port"]:
            if type(getattr(self, key)) is not int or getattr(self, key) < 1:
                raise ValueError(f"{key} must be a positive integer")
        if type(self.local_cache_size) is not int or not 0 <= self.local_cache_size <= 4096:
            raise ValueError('local_cache_size must be an integer between 0 and 4096')
        for key, maximum in [('batch_workers', 16), ('max_search_concurrency', 64), ('max_model_concurrency', 64)]:
            if type(getattr(self, key)) is not int or not 1 <= getattr(self, key) <= maximum:
                raise ValueError(f'{key} must be an integer between 1 and {maximum}')
        if self.max_search_rounds > 10 or self.max_total_queries > 50 or self.workers > 16 or self.max_queries > 10 or self.per_source_limit > 100 or self.api_port > 65535:
            raise ValueError("Configuration exceeds supported concurrency/search/port bounds")
        if self.chunk_chars + 5000 > self.max_context_chars:
            raise ValueError("max_context_chars must allow chunk_chars plus 5000 characters of prompt overhead")
        for key in ["timeout", "search_timeout"]:
            v = getattr(self, key)
            if type(v) not in (int, float) or not math.isfinite(v) or v <= 0:
                raise ValueError(f"{key} must be finite and positive")
        for key in ["input_usd_per_million", "output_usd_per_million"]:
            v = getattr(self, key)
            if v is not None and (type(v) not in (int, float) or not math.isfinite(v) or v < 0):
                raise ValueError(f"{key} must be nonnegative or null")

    def public(self):
        data = asdict(self)
        # Do not expose filesystem paths or private gateway URL via public reports.
        for key in ["model_key_env", "api_key_env", "model_base_url", "corpus_paths", "data_dir", "requirements_path"]:
            data.pop(key, None)
        return data
