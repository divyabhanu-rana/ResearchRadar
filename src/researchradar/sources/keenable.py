"""Keenable search produces leads, never verified publication evidence."""
from dataclasses import dataclass
import json
from researchradar.safety.policy import KEENABLE_ENDPOINT, ToolError, request_bytes, safe_source_url
from researchradar.safety.sanitisation import clean_text, safe_query
from .arxiv import arxiv_id


@dataclass(frozen=True)
class SearchLead:
    title: str
    url: str
    snippet: str
    arxiv_id: str | None = None


class KeenableSource:
    def __init__(self, settings, budget, *, transport=None):
        self.settings, self.budget, self.transport = settings, budget, transport

    def search(self, query: str, limit: int = 5, *, site: str | None = None):
        if self.settings.radar_mode != 'live':
            raise ToolError('LIVE_SOURCE_DISABLED')
        key = self.settings.keenable_api_key.get_secret_value()
        secrets = [key, self.settings.llm_api_key.get_secret_value()]
        if not key:
            raise ToolError('KEENABLE_KEY_MISSING')
        limit = min(limit, self.settings.radar_max_candidates, 50)
        if limit < 1 or site not in (None, 'arxiv.org', 'pubmed.ncbi.nlm.nih.gov', 'europepmc.org'):
            raise ValueError('INVALID_SEARCH_PARAMETERS')
        body = {'query': safe_query(query, secrets), 'mode': 'pro', 'max_results': limit,
                'snippet_max_length': 1000, 'disable_cards': True}
        if site:
            body['site'] = site
        self.budget.reserve('search', 0.004)
        raw = request_bytes('POST', KEENABLE_ENDPOINT, json=body, headers={'X-API-Key': key},
                            timeout=self.budget.timeout(), max_bytes=1_000_000,
                            transport=self.transport, deadline_check=self.budget.check)
        try:
            rows = json.loads(raw)['results']
            if not isinstance(rows, list):
                raise ValueError
        except (ValueError, TypeError, KeyError):
            raise ToolError('KEENABLE_INVALID_RESPONSE') from None
        leads = []
        seen = set()
        for item in rows[:limit]:
            if not isinstance(item, dict):
                continue
            url, title, snippet = (item.get(k) for k in ('url', 'title', 'snippet'))
            if not isinstance(url, str) or not safe_source_url(url) or url in seen or not isinstance(title, str):
                continue
            if any(secret and secret in url for secret in secrets):
                continue
            title = clean_text(title, 1000, secrets)
            if not title:
                continue
            seen.add(url)
            leads.append(SearchLead(title, url, clean_text(snippet if isinstance(snippet, str) else '', 1000, secrets), arxiv_id(url)))
        return leads
