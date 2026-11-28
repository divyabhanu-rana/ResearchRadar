"""Fixed, read-only API targets. No arbitrary document-directed network calls."""
from urllib.parse import urlsplit

import httpx

ARXIV_ENDPOINT = 'https://export.arxiv.org/api/query'
KEENABLE_ENDPOINT = 'https://api.keenable.ai/v1/search'
GEMINI_ENDPOINT = 'https://generativelanguage.googleapis.com/v1beta/openai/chat/completions'
DEEPSEEK_ENDPOINT = 'https://api.deepseek.com/chat/completions'
ALLOWED = {('GET', ARXIV_ENDPOINT), ('POST', KEENABLE_ENDPOINT),
           ('POST', GEMINI_ENDPOINT), ('POST', DEEPSEEK_ENDPOINT)}


class PolicyError(RuntimeError):
    pass


class ToolError(RuntimeError):
    """Only fixed, safe error codes are emitted, never provider response bodies."""
    def __init__(self, code: str, retryable: bool = False):
        super().__init__(code)
        self.code = code
        self.retryable = retryable


def validate_target(method: str, url: str) -> None:
    if (method, url) not in ALLOWED:
        raise PolicyError('NETWORK_TARGET_BLOCKED')


def safe_source_url(value: str) -> bool:
    """Display-only academic link check, NOT authority to fetch a URL."""
    try:
        p = urlsplit(value)
        return (len(value) <= 2048 and p.scheme == 'https' and
                p.hostname in {'arxiv.org', 'www.arxiv.org', 'doi.org',
                               'pubmed.ncbi.nlm.nih.gov', 'pmc.ncbi.nlm.nih.gov',
                               'europepmc.org', 'www.biorxiv.org', 'www.medrxiv.org'}
                and p.username is None and p.password is None and p.port in (None, 443)
                and not any(ord(c) < 33 or c == '\\' for c in value))
    except (ValueError, TypeError):
        return False


def request_bytes(method: str, url: str, *, timeout: float, max_bytes: int,
                  transport=None, deadline_check=lambda: None, **kwargs) -> bytes:
    validate_target(method, url)
    deadline_check()
    try:
        with httpx.Client(timeout=timeout, follow_redirects=False, trust_env=False,
                          transport=transport) as client:
            with client.stream(method, url, **kwargs) as response:
                if not 200 <= response.status_code < 300:
                    n = response.status_code
                    raise ToolError(f'HTTP_{n}', n in (408, 429) or 500 <= n < 600)
                data = bytearray()
                for chunk in response.iter_bytes(chunk_size=16384):
                    deadline_check()
                    if len(data) + len(chunk) > max_bytes:
                        raise ToolError('RESPONSE_TOO_LARGE')
                    data.extend(chunk)
                deadline_check()
                return bytes(data)
    except httpx.TimeoutException:
        raise ToolError('HTTP_TIMEOUT', True) from None
    except httpx.HTTPError:
        raise ToolError('HTTP_TRANSPORT_ERROR', True) from None
