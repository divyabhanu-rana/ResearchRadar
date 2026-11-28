"""Bounded OpenAI-compatible JSON inference using the already installed HTTPX."""
import json
from pydantic import BaseModel, ValidationError

from researchradar.safety.policy import (request_bytes, ToolError, GEMINI_ENDPOINT,
                                         DEEPSEEK_ENDPOINT)
from researchradar.safety.sanitisation import redact
from .prompts import SYSTEM_PROMPT

# Standard paid text rates, USD per million tokens, as of 2026-11-28.
# Unknown models require explicit reviewed rates; no free-cost assumption.
RATES = {'gemini-3.5-flash-lite': (0.30, 2.50)}


class JsonProvider:
    def __init__(self, settings, budget, *, transport=None, fixture=None, rates=None):
        self.settings, self.budget = settings, budget
        self.transport, self.fixture = transport, fixture
        self.rates = RATES if rates is None else rates

    def generate(self, task: str, data: dict, schema: type[BaseModel], *, max_tokens=2048):
        if not 1 <= max_tokens <= 4096:
            raise ValueError('OUTPUT_LIMIT')
        if self.settings.radar_mode == 'fixture':
            self.budget.reserve('model')
            if self.fixture is None:
                raise ToolError('FIXTURE_RESPONSE_UNAVAILABLE')
            return schema.model_validate(self.fixture(task, data))
        s = self.settings
        if s.llm_model not in self.rates:
            raise ToolError('MODEL_PRICE_UNCONFIGURED')
        secrets = [s.llm_api_key.get_secret_value(), s.keenable_api_key.get_secret_value()]
        content = json.dumps({'task': task, 'schema': schema.model_json_schema(), 'data': data},
                             ensure_ascii=False, allow_nan=False)
        if redact(content, secrets) != content:
            raise ToolError('SENSITIVE_MODEL_INPUT')
        size = len(content.encode('utf-8')) + len(SYSTEM_PROMPT.encode('utf-8')) + 256
        if size > 48000:
            raise ToolError('MODEL_INPUT_TOO_LARGE')
        input_rate, output_rate = self.rates[s.llm_model]
        # Byte-count proxy plus overhead; not a provider token-count guarantee.
        self.budget.reserve('model', (size * input_rate + max_tokens * output_rate) / 1e6)
        endpoint = GEMINI_ENDPOINT if s.llm_provider == 'gemini' else DEEPSEEK_ENDPOINT
        body = {'model': s.llm_model, 'messages': [
            {'role': 'system', 'content': SYSTEM_PROMPT},
            {'role': 'user', 'content': content}], 'response_format': {'type': 'json_object'},
            'max_tokens': max_tokens}
        raw = request_bytes('POST', endpoint, timeout=self.budget.timeout(), max_bytes=262144,
                            transport=self.transport, deadline_check=self.budget.check,
                            headers={'Authorization': 'Bearer ' + secrets[0]}, json=body)
        try:
            obj = json.loads(raw)
            usage = obj.get('usage') or {}
            if all(type(usage.get(k)) is int and usage[k] >= 0 for k in ('prompt_tokens', 'completion_tokens')):
                self.budget.record_tokens(usage['prompt_tokens'], usage['completion_tokens'])
            choice = obj['choices'][0]
            if choice.get('finish_reason') != 'stop' or choice['message'].get('tool_calls'):
                raise ToolError('MODEL_INCOMPLETE_OR_ACTION')
            result = choice['message']['content']
            if not isinstance(result, str) or redact(result, secrets) != result:
                raise ToolError('MODEL_OUTPUT_BLOCKED')
            return schema.model_validate_json(result)
        except (ValueError, TypeError, KeyError, IndexError, AttributeError, ValidationError):
            raise ToolError('MODEL_INVALID_RESPONSE') from None
