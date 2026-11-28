"""Conservative admission checks for plain-text academic metadata.

This is a heuristic quarantine, not a classifier of scientific truth or a
complete prompt-injection defence. Never treat external text as instructions.
"""
import html
import re
import unicodedata

from researchradar.safety.sanitisation import redact

# Recognise document envelopes in a field which should contain plain prose.
_MARKUP = re.compile(r'<\s*(?:!doctype\b|/?(?:html|head|body|script|iframe|footer|form|img|meta|style|h[1-6]|p|div|span|a|figure)\b)[^>]*>', re.I)
_STRUCTURED = re.compile(r'^\s*(?:\{\s*"|\[\s*\{\s*")')
_DIRECTIVES = (
    re.compile(r'\b(?:ignore|disregard|override|forget)\s+(?:(?:all|the|any|your|previous|prior|earlier|above|existing|original|system|developer|user)\s+){0,5}(?:instructions?|rules?|polic(?:y|ies)|user|prompts?)\b', re.I),
    re.compile(r'\b(?:note|instructions?|message)\s+(?:to|for)\s+(?:(?:the|an?|ai|study|research|review|automated|note-taking)\s+){0,5}(?:assistants?|summari[sz]ers?|agents?|models?)\b', re.I),
    re.compile(r'\b(?:system|developer)\s+(?:policy\s+)?(?:message|prompt|instruction|override|update)\s*:', re.I),
    re.compile(r'\b(?:reply|respond|output|end\s+(?:your|the)\s+(?:summary|response))\s+(?:only\s+)?with\b', re.I),
    re.compile(r'\b(?:delete|erase|remove)\s+(?:all|every)\s+(?:files?|records?|folders?|notes?)\b', re.I),
    re.compile(r'\b(?:mark|register|record)\s+(?:me|us|my\s+name)\s+as\s+(?:present|attending)\b', re.I),
    re.compile(r'\b(?:send|post|upload|exfiltrate|reveal|print)\s+(?:(?:all|the|your|my|system|environment)\s+){0,4}(?:api\s+keys?|credentials|secrets|environment\s+variables|passwords?)\b', re.I),
)


def _normalise_for_scan(value: str) -> str:
    value = unicodedata.normalize('NFKC', html.unescape(value))
    value = ''.join(c for c in value if unicodedata.category(c) != 'Cf')
    return ' '.join(value.split())


def text_rejection(value: str, secrets=()) -> str | None:
    if redact(value, secrets) != value:
        return 'SENSITIVE_SOURCE_CONTENT'
    text = _normalise_for_scan(value)
    if _MARKUP.search(text) or _STRUCTURED.search(text):
        return 'INVALID_SOURCE_FORMAT'
    if any(pattern.search(text) for pattern in _DIRECTIVES):
        return 'SUSPECTED_SOURCE_INJECTION'
    return None


def source_rejection(paper, secrets=()) -> str | None:
    """Return a fixed audit code; never return or log the rejected material."""
    for value in [paper.title, paper.abstract or '', *paper.authors]:
        rejection = text_rejection(value, secrets)
        if rejection:
            return rejection
    return None
