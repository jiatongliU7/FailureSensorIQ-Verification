"""Independent tool dispatch and durable run events; no external harness runtime."""
from datetime import datetime, timezone
import time
from .core import digest


class ToolRegistry:
    """Explicit server-owned callables. Documents/models cannot register arbitrary tools."""
    def __init__(self):
        self._tools = {}

    def register(self, name, function):
        if name in self._tools:
            raise ValueError('Tool already registered: ' + name)
        if not callable(function):
            raise ValueError('Tool must be callable')
        self._tools[name] = function

    def call(self, run, name, *args, **kwargs):
        if name not in self._tools:
            raise ValueError('Unknown tool: ' + name)
        run.emit('tool_started', tool=name)
        start = time.perf_counter()
        try:
            result = self._tools[name](*args, **kwargs)
        except Exception as exc:
            run.emit('tool_failed', tool=name, error=type(exc).__name__, seconds=time.perf_counter()-start)
            raise
        run.emit('tool_finished', tool=name, seconds=time.perf_counter()-start)
        return result


class RunContext:
    def __init__(self, store, run_id, claim, settings):
        self.store, self.run_id = store, run_id
        self.state = {'run_id': run_id, 'status': 'running', 'round': 0,
                      'created_at': datetime.now(timezone.utc).isoformat(),
                      'claim_sha256': digest(claim), 'model_calls': 0,
                      'max_model_calls': settings.max_model_calls,
                      'max_search_rounds': settings.max_search_rounds,
                      'max_total_queries': settings.max_total_queries}
        self.emit('run_started')

    def emit(self, event, **data):
        item = {'type': event, 'time': datetime.now(timezone.utc).isoformat(), **data}
        self.store.append_event(self.run_id, item)
        self.store.put('run', self.run_id, self.state)

    def model_call(self):
        if self.state['model_calls'] >= self.state['max_model_calls']:
            raise RuntimeError('Global model call budget exhausted')
        self.state['model_calls'] += 1
        self.emit('model_call_reserved', number=self.state['model_calls'])

    def finish(self, status, reason):
        self.state.update(status=status, stop_reason=reason)
        self.emit('run_finished', status=status, stop_reason=reason)
