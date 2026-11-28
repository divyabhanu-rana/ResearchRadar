"""Small defensive helpers. Untrusted text never authorises actions."""
import re
import unicodedata


def redact(text: str, secrets=()) -> str:
    for secret in secrets:
        if secret:
            text = text.replace(secret, '[REDACTED]')
    text = re.sub(r'(?i)\bBearer\s+[^\s,;]+', 'Bearer [REDACTED]', text)
    text = re.sub(r'\bAIza[\w-]{20,}\b|\bsk-[\w-]{12,}\b', '[REDACTED]', text)
    return text


def clean_text(text: str, limit: int = 12000, secrets=()) -> str:
    text = redact(text, secrets)
    text = ''.join(c for c in text if unicodedata.category(c) not in {'Cc', 'Cf'} or c in '\n\t')
    return text.strip()[:limit]


def safe_query(text: str, secrets=()) -> str:
    value = ' '.join(clean_text(text, 400, secrets).split())
    if not value or '[REDACTED]' in value:
        raise ValueError('EMPTY_OR_SENSITIVE_QUERY')
    return value
