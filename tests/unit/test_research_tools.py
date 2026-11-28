import json
from types import SimpleNamespace

import httpx
import pytest
from pydantic import BaseModel, ConfigDict, SecretStr

from researchradar.safety.budgets import RunBudget, BudgetExceeded
from researchradar.safety.policy import (PolicyError, ToolError, validate_target,
                                         request_bytes, ARXIV_ENDPOINT, safe_source_url)
from researchradar.safety.sanitisation import redact, safe_query
from researchradar.sources.arxiv import ArxivSource, parse_atom, arxiv_id
from researchradar.sources.keenable import KeenableSource
from researchradar.sources.fixtures import fixture_papers
from researchradar.intelligence.provider import JsonProvider


class Result(BaseModel):
    model_config = ConfigDict(extra='forbid')
    answer: str


def settings(**kwargs):
    values = dict(radar_mode='live', radar_run_timeout_seconds=180,
                  radar_http_timeout_seconds=20, radar_max_search_calls=6,
                  radar_max_model_calls=12, radar_max_estimated_cost_usd=.25,
                  radar_max_candidates=10, radar_lookback_days=14,
                  llm_provider='gemini', llm_model='gemini-3.5-flash-lite',
                  llm_api_key=SecretStr('test-llm-secret'),
                  keenable_api_key=SecretStr('test-keenable-secret'))
    values.update(kwargs)
    return SimpleNamespace(**values)


ATOM = b'''<feed xmlns="http://www.w3.org/2005/Atom"><entry>
<id>http://arxiv.org/abs/2601.12345v2</id><title>Test paper</title>
<author><name>Test Author</name></author><summary>Example abstract.</summary>
<published>2026-01-01T00:00:00Z</published></entry></feed>'''


def test_budget_call_limit():
    b = RunBudget(settings(radar_max_search_calls=1))
    b.reserve('search')
    with pytest.raises(BudgetExceeded, match='CALL_LIMIT'):
        b.reserve('search')
    assert b.snapshot().search_calls == 1


def test_budget_cost_limit():
    b = RunBudget(settings(radar_max_estimated_cost_usd=.01))
    b.reserve('search', .006)
    with pytest.raises(BudgetExceeded, match='COST_LIMIT'):
        b.reserve('search', .006)
    assert b.snapshot().estimated_cost_usd == .006


def test_budget_deadline():
    t = [0]
    b = RunBudget(settings(), clock=lambda: t[0])
    t[0] = 180
    with pytest.raises(BudgetExceeded, match='RUN_TIMEOUT'):
        b.reserve('model')


@pytest.mark.parametrize('url', ['http://export.arxiv.org/api/query', 'https://127.0.0.1/api/query', 'https://export.arxiv.org/api/query?other=1'])
def test_network_block(url):
    with pytest.raises(PolicyError):
        validate_target('GET', url)


def test_redirect_block():
    transport = httpx.MockTransport(lambda r: httpx.Response(302, headers={'Location': 'http://127.0.0.1'}))
    with pytest.raises(ToolError, match='HTTP_302'):
        request_bytes('GET', ARXIV_ENDPOINT, timeout=1, max_bytes=100, transport=transport)


def test_response_bound():
    transport = httpx.MockTransport(lambda r: httpx.Response(200, content=b'x'*101))
    with pytest.raises(ToolError, match='RESPONSE_TOO_LARGE'):
        request_bytes('GET', ARXIV_ENDPOINT, timeout=1, max_bytes=100, transport=transport)


def test_secret_redaction():
    assert redact('Bearer abc test-secret', ['test-secret']) == 'Bearer [REDACTED] [REDACTED]'
    with pytest.raises(ValueError):
        safe_query('test-secret', ['test-secret'])


def test_arxiv_parse():
    paper = parse_atom(ATOM, 5)[0]
    assert paper.source_id == '2601.12345' and paper.version == '2'
    assert paper.source_url == 'https://arxiv.org/abs/2601.12345v2'
    assert paper.abstract == 'Example abstract.' and paper.evidence == []
    assert paper.id == parse_atom(ATOM, 5)[0].id


def test_xml_reject_entities():
    with pytest.raises(ToolError, match='UNSAFE_XML'):
        parse_atom(b'<!DOCTYPE foo [<!ENTITY x "bad">]><feed/>', 5)


def test_arxiv_search_and_lookup():
    s = settings()
    b = RunBudget(s)
    calls = []
    def handler(r):
        calls.append(r)
        return httpx.Response(200, content=ATOM)
    a = ArxivSource(s, b, transport=httpx.MockTransport(handler), sleep=lambda _: None)
    assert a.search('graph networks')[0].title == 'Test paper'
    assert 'submittedDate' in calls[0].url.params['search_query']
    assert a.lookup(['2601.12345v2'])[0].version == '2'
    assert calls[1].url.params['id_list'] == '2601.12345v2'
    assert b.usage.search_calls == 2
    with pytest.raises(ValueError):
        a.lookup(['https://evil.example/'])


def test_arxiv_link_validation():
    assert arxiv_id('https://arxiv.org/pdf/2601.12345v2.pdf') == '2601.12345v2'
    assert arxiv_id('https://arxiv.org.evil.example/abs/2601.12345') is None
    assert not safe_source_url('https://arxiv.org@127.0.0.1/x')


def test_keenable_leads():
    s = settings()
    b = RunBudget(s)
    def handler(r):
        assert r.headers['X-API-Key'] == 'test-keenable-secret'
        assert json.loads(r.content)['max_results'] == 3
        return httpx.Response(200, json={'results': [
            {'title':'Paper', 'url':'https://arxiv.org/abs/2601.12345', 'snippet':'test-keenable-secret'},
            {'title':'Bad', 'url':'https://127.0.0.1/private', 'snippet':'bad'}]})
    leads = KeenableSource(s,b,transport=httpx.MockTransport(handler)).search('graph networks',3)
    assert len(leads) == 1 and leads[0].arxiv_id == '2601.12345'
    assert leads[0].snippet == '[REDACTED]'
    assert b.usage.estimated_cost_usd == .004


def test_fixture_mode_no_live_search():
    s = settings(radar_mode='fixture')
    b = RunBudget(s)
    with pytest.raises(ToolError, match='LIVE_SOURCE_DISABLED'):
        ArxivSource(s,b).search('graph')
    with pytest.raises(ToolError, match='LIVE_SOURCE_DISABLED'):
        KeenableSource(s,b).search('graph')
    assert b.usage.search_calls == 0
    assert fixture_papers()[0].mode == 'fixture'
    assert JsonProvider(s,b,fixture=lambda t,d: {'answer':'fixture'}).generate('test',{},Result).answer == 'fixture'


def response(content, finish='stop'):
    return httpx.Response(200, json={'choices':[{'finish_reason':finish, 'message':{'content':content}}], 'usage':{'prompt_tokens':20,'completion_tokens':10}})


def test_provider_valid_json():
    s = settings()
    b = RunBudget(s)
    def handler(r):
        body = json.loads(r.content)
        assert body['response_format'] == {'type':'json_object'}
        assert body['max_tokens'] == 2048
        assert 'tools' not in body
        assert r.headers['Authorization'] == 'Bearer test-llm-secret'
        return response('{"answer":"valid"}')
    assert JsonProvider(s,b,transport=httpx.MockTransport(handler)).generate('test',{},Result).answer == 'valid'
    assert b.usage.model_calls == 1 and b.usage.prompt_tokens == 20


@pytest.mark.parametrize('content,finish', [('not JSON','stop'),('{"bad":"value"}','stop'),('{"answer":"valid"}','length')])
def test_provider_rejects_invalid(content, finish):
    s = settings()
    b = RunBudget(s)
    with pytest.raises(ToolError):
        JsonProvider(s,b,transport=httpx.MockTransport(lambda r: response(content,finish))).generate('test',{},Result)
    assert b.usage.model_calls == 1


def test_provider_unknown_price_and_secret_fail_closed():
    s = settings(llm_model='unknown')
    b = RunBudget(s)
    with pytest.raises(ToolError,match='MODEL_PRICE_UNCONFIGURED'):
        JsonProvider(s,b).generate('test',{},Result)
    s.llm_model = 'gemini-3.5-flash-lite'
    with pytest.raises(ToolError,match='SENSITIVE_MODEL_INPUT'):
        JsonProvider(s,b).generate('test',{'secret':'test-llm-secret'},Result)
    assert b.usage.model_calls == 0
