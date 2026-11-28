"""Atomic file export of already committed, immutable database artefacts."""
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import UUID
import os


def safe_id(value):
    # Only server-issued UUIDs become file names.
    if str(UUID(value)) != value:
        raise ValueError('INVALID_ARTEFACT_ID')
    return value


def atomic_write(path, content):
    path = Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp = None
    try:
        with NamedTemporaryFile(mode='w', encoding='utf-8', newline='\n',dir=path.parent,delete=False) as f:
            tmp = Path(f.name)
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if tmp is not None: tmp.unlink(missing_ok=True)
    return path


def export_briefing(db, run, directory):
    if not run.briefing_id or run.status not in ('success','partial'):
        raise ValueError('NO_PUBLISHED_BRIEFING')
    briefing = db.get_record('briefings',run.briefing_id,run.mode)
    if briefing is None: raise ValueError('NO_PUBLISHED_BRIEFING')
    return atomic_write(Path(directory)/(safe_id(briefing.id)+'.json'),briefing.model_dump_json(indent=2)+'\n')


def export_trace(db, run, directory):
    if run.status in ('queued','running'): raise ValueError('RUN_NOT_TERMINAL')
    cursor=0
    lines=[]
    while True:
        batch=db.list_events(run_id=run.id,after_id=cursor,limit=100)['items']
        if not batch: break
        lines.extend(event.model_dump_json() for event in batch)
        cursor=batch[-1].event_id
    return atomic_write(Path(directory)/(safe_id(run.id)+'.jsonl'),'\n'.join(lines)+'\n')
