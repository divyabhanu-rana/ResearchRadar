"""Published discoveries, interdisciplinary lenses and canonical citations."""
from researchradar.models import InterdisciplinaryLens
from researchradar.storage.database import Database


def list_discoveries(db: Database, mode, **pagination):
    return db.list_records('discoveries', mode, **pagination)


def list_lenses(db: Database, mode, **pagination):
    return db.list_records('lenses', mode, **pagination)


def _detail(db, kind, mode, record_id):
    obj = db.get_record(kind, record_id, mode)
    if obj is None:
        return None
    ids = list(obj.evidence_ids)
    for bridge in obj.bridges:
        ids.extend(bridge.evidence_ids)
    if isinstance(obj, InterdisciplinaryLens) and obj.pathway is not None:
        ids.extend(obj.pathway.evidence_ids)
    return {**obj.model_dump(mode='json'),
            'evidence': [e.model_dump(mode='json') for e in db.cited_evidence(ids, mode)]}


def get_discovery(db: Database, mode, discovery_id):
    return _detail(db, 'discoveries', mode, discovery_id)


def get_lens(db: Database, mode, lens_id):
    return _detail(db, 'lenses', mode, lens_id)
