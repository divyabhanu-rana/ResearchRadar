"""Bounded, version-pinned arXiv PDF retrieval; no source-supplied URLs."""
import re
import httpx
from researchradar.safety.policy import PolicyError, ToolError


def pdf_url(paper):
    if (paper.mode != 'live' or paper.source != 'arxiv' or
        not re.fullmatch(r'(?:[0-9]{4}\.[0-9]{4,5}|[a-zA-Z][a-zA-Z.\-]*/[0-9]{7})', paper.source_id) or
        not paper.version or not re.fullmatch(r'[1-9][0-9]{0,5}', paper.version)):
        raise PolicyError('PDF_ID_NOT_PINNED')
    return f'https://arxiv.org/pdf/{paper.source_id}v{paper.version}'


class PdfSource:
    def __init__(self, settings, budget, *, transport=None):
        self.settings, self.budget, self.transport = settings, budget, transport
        self.attempts = 0

    def fetch(self, paper):
        if self.settings.radar_mode != 'live':
            raise PolicyError('LIVE_SOURCE_DISABLED')
        url = pdf_url(paper)
        limit = min(self.settings.radar_max_pdf_bytes, 10 * 1024 * 1024)
        if self.attempts >= self.settings.radar_max_papers or self.budget.usage.downloaded_bytes >= limit:
            raise PolicyError('PDF_DOWNLOAD_LIMIT')
        self.attempts += 1
        self.budget.check()
        data = bytearray()
        try:
            with httpx.Client(timeout=self.budget.timeout(), follow_redirects=False,
                              trust_env=False, transport=self.transport) as client:
                with client.stream('GET', url, headers={'Accept':'application/pdf',
                       'Accept-Encoding':'identity', 'User-Agent':'ResearchRadar/0.1 (academic prototype)'}) as response:
                    if response.status_code != 200:
                        raise ToolError('PDF_HTTP_ERROR')
                    if response.headers.get('Content-Encoding','identity').lower() != 'identity':
                        raise PolicyError('PDF_COMPRESSED_HTTP')
                    content_type = response.headers.get('Content-Type','').split(';')[0].strip().lower()
                    if content_type not in ('application/pdf','application/octet-stream'):
                        raise ToolError('PDF_CONTENT_TYPE')
                    remaining = limit - self.budget.usage.downloaded_bytes
                    declared = response.headers.get('Content-Length')
                    if declared is not None and (not declared.isdecimal() or int(declared) > remaining):
                        raise PolicyError('PDF_DOWNLOAD_LIMIT')
                    for chunk in response.iter_bytes(chunk_size=8192):
                        self.budget.check()
                        remaining = limit - self.budget.usage.downloaded_bytes
                        # Charge received chunks, including an over-limit chunk, but never buffer it.
                        self.budget.usage.downloaded_bytes += len(chunk)
                        if len(chunk) > remaining:
                            raise PolicyError('PDF_DOWNLOAD_LIMIT')
                        data.extend(chunk)
            self.budget.check()
        except httpx.HTTPError:
            raise ToolError('PDF_TRANSPORT_ERROR') from None
        if not data.startswith(b'%PDF-'):
            raise ToolError('PDF_INVALID_SIGNATURE')
        return bytes(data)
