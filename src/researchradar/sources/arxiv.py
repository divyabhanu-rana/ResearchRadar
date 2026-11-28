"""arXiv Atom search with canonical identifiers and a per-adapter pacing gate."""
from datetime import datetime, timedelta, timezone
import re
import time
from urllib.parse import urlsplit
from uuid import NAMESPACE_URL, uuid5
from xml.etree import ElementTree as ET

from researchradar.models import ResearchPaper
from researchradar.safety.policy import ARXIV_ENDPOINT, ToolError, request_bytes
from researchradar.safety.sanitisation import clean_text, safe_query

NS = {'a': 'http://www.w3.org/2005/Atom'}
ID_PATTERN = r'(?:\d{4}\.\d{4,5}|[a-zA-Z][a-zA-Z.\-]*/\d{7})(?:v\d+)?'


def arxiv_id(url: str) -> str | None:
    try:
        p = urlsplit(url)
        if (p.scheme not in ('http', 'https') or p.hostname not in ('arxiv.org', 'www.arxiv.org', 'export.arxiv.org')
            or p.username is not None or p.password is not None or p.port not in (None, 80, 443)):
            return None
        match = re.fullmatch(r'/(?:abs|pdf|html)/(' + ID_PATTERN + r')(?:\.pdf)?', p.path)
        return match.group(1) if match else None
    except (ValueError, TypeError):
        return None


def parse_atom(raw: bytes, limit: int) -> list[ResearchPaper]:
    if b'\x00' in raw or re.search(br'<!\s*(DOCTYPE|ENTITY)', raw, re.I):
        raise ToolError('UNSAFE_XML')
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        raise ToolError('ARXIV_INVALID_XML') from None
    if root.tag != '{http://www.w3.org/2005/Atom}feed':
        raise ToolError('ARXIV_INVALID_FEED')
    papers = []
    seen = set()
    for entry in root.findall('a:entry', NS)[:limit]:
        ident = arxiv_id(entry.findtext('a:id', '', NS))
        title = ' '.join(clean_text(entry.findtext('a:title', '', NS), 1000).split())
        if not ident or not title:
            continue
        version_match = re.search(r'v(\d+)$', ident)
        base = re.sub(r'v\d+$', '', ident)
        version = version_match.group(1) if version_match else None
        canonical = (base, version)
        if canonical in seen:
            continue
        seen.add(canonical)
        try:
            paper = ResearchPaper(
                id=str(uuid5(NAMESPACE_URL, 'live:arxiv:' + ident)), mode='live', source='arxiv',
                source_id=base, version=version, title=title,
                authors=[clean_text(a.text or '', 200) for a in entry.findall('a:author/a:name', NS)[:100] if a.text and a.text.strip()],
                abstract=clean_text(entry.findtext('a:summary', '', NS)) or None,
                source_url='https://arxiv.org/abs/' + ident,
                published_at=entry.findtext('a:published', None, NS), retrieved_at=datetime.now(timezone.utc))
        except ValueError:
            continue
        papers.append(paper)
    return papers


class ArxivSource:
    def __init__(self, settings, budget, *, transport=None, clock=time.monotonic, sleep=time.sleep):
        self.settings, self.budget, self.transport = settings, budget, transport
        self.clock, self.sleep, self.last_request = clock, sleep, None

    def _request(self, params, limit):
        if self.settings.radar_mode != 'live':
            raise ToolError('LIVE_SOURCE_DISABLED')
        if self.last_request is not None:
            delay = max(0, 3.1 - (self.clock() - self.last_request))
            if delay >= self.budget.deadline - self.budget.clock():
                raise ToolError('ARXIV_PACING_DEADLINE')
            if delay:
                self.sleep(delay)
        self.budget.reserve('search')
        self.last_request = self.clock()
        raw = request_bytes('GET', ARXIV_ENDPOINT, params=params,
                            headers={'User-Agent': 'ResearchRadar/0.1 (academic research prototype)'},
                            timeout=self.budget.timeout(), max_bytes=2_000_000,
                            transport=self.transport, deadline_check=self.budget.check)
        return parse_atom(raw, limit)

    def search(self, query: str, limit: int = 5, *, recent: bool = True):
        limit = min(limit, self.settings.radar_max_candidates, 50)
        if limit < 1:
            raise ValueError('INVALID_LIMIT')
        secrets = [self.settings.llm_api_key.get_secret_value(), self.settings.keenable_api_key.get_secret_value()]
        words = re.findall(r'[\w-]+', safe_query(query, secrets))[:12]
        if not words:
            raise ValueError('EMPTY_QUERY')
        expression = '(' + ' AND '.join(f'all:"{w}"' for w in words) + ')'
        if recent:
            now = datetime.now(timezone.utc)
            start = now - timedelta(days=self.settings.radar_lookback_days)
            expression += f' AND submittedDate:[{start:%Y%m%d%H%M} TO {now:%Y%m%d%H%M}]'
        return self._request({'search_query': expression, 'start': 0, 'max_results': limit,
                              'sortBy': 'submittedDate' if recent else 'relevance', 'sortOrder': 'descending'}, limit)

    def lookup(self, ids: list[str]):
        if not ids or len(ids) > min(50, self.settings.radar_max_candidates) or any(not re.fullmatch(ID_PATTERN, x) for x in ids):
            raise ValueError('INVALID_ARXIV_IDS')
        papers = self._request({'id_list': ','.join(ids), 'max_results': len(ids)}, len(ids))
        requested = set(ids)
        return [p for p in papers if p.source_id in requested or
                (p.version and f'{p.source_id}v{p.version}' in requested)]
