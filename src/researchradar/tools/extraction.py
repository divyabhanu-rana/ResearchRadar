"""Parse PDFs only in the supervised worker; keep bounded page text, never actions."""
from io import BytesIO
from researchradar.safety.policy import ToolError, PolicyError
from researchradar.safety.budgets import BudgetExceeded
from researchradar.safety.content import text_rejection
from researchradar.tools.verification import normalise

MAX_PAGES = 40
MAX_PAGE_CHARS = 20000
MAX_TOTAL_CHARS = 250000


def extract_pages(raw, budget, secrets=()):
    from pypdf import PdfReader
    pages, total = {}, 0
    try:
        budget.check()
        reader = PdfReader(BytesIO(raw), strict=True)
        if reader.is_encrypted or not 1 <= len(reader.pages) <= MAX_PAGES:
            raise ToolError('PDF_ENCRYPTED_OR_PAGE_LIMIT')
        for index, page in enumerate(reader.pages, 1):
            budget.check()
            text = normalise(page.extract_text() or '')
            if len(text) > MAX_PAGE_CHARS or total + len(text) > MAX_TOTAL_CHARS:
                raise ToolError('PDF_TEXT_LIMIT')
            if text_rejection(text, secrets):
                raise PolicyError('PDF_UNTRUSTED_CONTENT')
            total += len(text)
            if text:
                pages[index] = text
        budget.check()
    except (BudgetExceeded, ToolError, PolicyError):
        raise
    except Exception:
        raise ToolError('PDF_PARSE_FAILED') from None
    if not pages:
        raise ToolError('PDF_NO_TEXT')
    return pages
