"""SQLite persistence and atomic publication for the local supervisor.

Only the supervisor should call publish(). Workers prepare candidate records.
The process supervisor, PDF verifier and audit sanitiser are separate layers.
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Callable, Sequence

from researchradar.models import (
    AgentRun, AuditEvent, Briefing, CitedEvidence, Discovery, Evidence,
    InterdisciplinaryLens, Mode, ProfileUpdate, ResearcherProfile,
    ResearchPaper, RunCounters, SafeError, utc_now,
)

ACTIVE = ('queued', 'running')
TERMINAL = ('success', 'no_updates', 'partial', 'failed', 'cancelled')
TABLES = {'papers': ResearchPaper, 'discoveries': Discovery,
          'lenses': InterdisciplinaryLens, 'briefings': Briefing}


class StorageConflict(RuntimeError):
    """A safe state conflict; code is suitable for mapping to HTTP 409."""
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


class PublicationError(ValueError):
    """A candidate publication failed structural or evidence checks."""


SCHEMA = """
CREATE TABLE IF NOT EXISTS profile (
    singleton INTEGER PRIMARY KEY CHECK(singleton = 1), payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS control (
    singleton INTEGER PRIMARY KEY CHECK(singleton = 1),
    paused INTEGER NOT NULL CHECK(paused IN (0, 1)),
    stop_requested INTEGER NOT NULL CHECK(stop_requested IN (0, 1))
);
INSERT OR IGNORE INTO control VALUES (1, 0, 0);
CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY, mode TEXT NOT NULL CHECK(mode IN ('fixture','live')),
    status TEXT NOT NULL CHECK(status IN ('queued','running','success','no_updates','partial','failed','cancelled')),
    created_at TEXT NOT NULL, payload TEXT NOT NULL, settings_snapshot TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS one_active_run ON runs((1))
    WHERE status IN ('queued','running');
CREATE INDEX IF NOT EXISTS runs_order ON runs(mode, created_at DESC, id);
CREATE TABLE IF NOT EXISTS papers (
    id TEXT PRIMARY KEY, mode TEXT NOT NULL CHECK(mode IN ('fixture','live')),
    source TEXT NOT NULL, source_id TEXT NOT NULL, version TEXT NOT NULL,
    created_at TEXT NOT NULL, payload TEXT NOT NULL,
    UNIQUE(mode, source, source_id, version)
);
CREATE TABLE IF NOT EXISTS evidence (
    id TEXT PRIMARY KEY, paper_id TEXT NOT NULL REFERENCES papers(id), payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS discoveries (
    id TEXT PRIMARY KEY, mode TEXT NOT NULL, run_id TEXT NOT NULL REFERENCES runs(id),
    created_at TEXT NOT NULL, payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS lenses (
    id TEXT PRIMARY KEY, mode TEXT NOT NULL, run_id TEXT NOT NULL REFERENCES runs(id),
    created_at TEXT NOT NULL, score REAL NOT NULL, payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS briefings (
    id TEXT PRIMARY KEY, mode TEXT NOT NULL, run_id TEXT NOT NULL UNIQUE REFERENCES runs(id),
    created_at TEXT NOT NULL, payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT REFERENCES runs(id),
    sequence INTEGER, payload TEXT NOT NULL, UNIQUE(run_id, sequence)
);
CREATE INDEX IF NOT EXISTS audit_run ON audit(run_id, event_id);
CREATE INDEX IF NOT EXISTS papers_order ON papers(mode, created_at DESC, id);
CREATE INDEX IF NOT EXISTS discoveries_order ON discoveries(mode, created_at DESC, id);
CREATE INDEX IF NOT EXISTS lenses_order ON lenses(mode, created_at DESC, id);
CREATE INDEX IF NOT EXISTS briefings_order ON briefings(mode, created_at DESC, id);
"""


def _stamp(value=None):
    return (value or utc_now()).isoformat(timespec='microseconds')


def _load(row, model):
    return None if row is None else model.model_validate_json(row['payload'])


def _change(model, **fields):
    return type(model).model_validate({**model.model_dump(), **fields})


def _normalise(text: str) -> str:
    return ' '.join(text.split())


class Database:
    def __init__(self, path: Path | str):
        self.path = Path(path)

    @contextmanager
    def connection(self, *, write=False):
        conn = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute('PRAGMA foreign_keys=ON')
            conn.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
            yield conn
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialise(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.path, timeout=5)
        try:
            version = conn.execute('PRAGMA user_version').fetchone()[0]
            if version not in (0, 1):
                raise RuntimeError('Unsupported database schema version.')
            conn.execute('PRAGMA journal_mode=WAL')
            conn.execute('PRAGMA foreign_keys=ON')
            conn.executescript('BEGIN IMMEDIATE;\n' + SCHEMA + '\nPRAGMA user_version=1;\nCOMMIT;')
        finally:
            conn.close()
        with self.connection(write=True) as c:
            c.execute('INSERT OR IGNORE INTO profile VALUES (1, ?)',
                      (ResearcherProfile().model_dump_json(),))

    @staticmethod
    def _profile(c):
        return _load(c.execute('SELECT payload FROM profile WHERE singleton=1').fetchone(), ResearcherProfile)

    @staticmethod
    def _active(c):
        return _load(c.execute("SELECT payload FROM runs WHERE status IN ('queued','running')").fetchone(), AgentRun)

    @staticmethod
    def _run(c, run_id):
        return _load(c.execute('SELECT payload FROM runs WHERE id=?', (run_id,)).fetchone(), AgentRun)

    @staticmethod
    def _save_run(c, run):
        c.execute('UPDATE runs SET status=?, payload=? WHERE id=?',
                  (run.status, run.model_dump_json(), run.id))
        return run

    def get_profile(self):
        with self.connection() as c:
            return self._profile(c)

    def update_profile(self, update: ProfileUpdate):
        update = ProfileUpdate.model_validate(update.model_dump())
        with self.connection(write=True) as c:
            if self._active(c):
                raise StorageConflict('RUN_ACTIVE')
            previous = self._profile(c)
            profile = ResearcherProfile(**update.model_dump(), revision=previous.revision + 1)
            c.execute('UPDATE profile SET payload=? WHERE singleton=1', (profile.model_dump_json(),))
            return profile

    def get_control(self):
        with self.connection() as c:
            row = c.execute('SELECT paused, stop_requested FROM control WHERE singleton=1').fetchone()
            active = self._active(c)
            return {'paused': bool(row['paused']), 'stop_requested': bool(row['stop_requested']),
                    'active_run_id': active.id if active else None}

    def create_run(self, mode: Mode, trigger, *, settings_snapshot: dict | None = None):
        # Accept only non-secret, supervisor-owned monitoring fields. Never pass .env or model_dump() here.
        allowed = {'topic', 'keywords', 'interval_seconds', 'lookback_days', 'max_candidates', 'max_papers',
                   'llm_provider', 'llm_model', 'serendipity_enabled', 'configured_sources', 'mode',
                   'max_search_calls', 'max_model_calls', 'run_timeout_seconds', 'max_estimated_cost_usd',
                   'exploration_ratio', 'max_discoveries', 'max_lenses', 'max_pdf_bytes', 'max_retries', 'http_timeout_seconds'}
        snapshot = dict(settings_snapshot or {})
        if set(snapshot) - allowed or ('mode' in snapshot and snapshot['mode'] != mode):
            raise ValueError('Invalid settings snapshot fields.')
        snapshot['mode'] = mode
        with self.connection(write=True) as c:
            if self._active(c):
                raise StorageConflict('RUN_ACTIVE')
            if c.execute('SELECT paused FROM control WHERE singleton=1').fetchone()[0]:
                raise StorageConflict('SCHEDULER_PAUSED')
            profile = self._profile(c)
            run = AgentRun(mode=mode, trigger=trigger, profile_snapshot=profile, profile_revision=profile.revision)
            c.execute('INSERT INTO runs VALUES (?,?,?,?,?,?)',
                      (run.id, mode, run.status, _stamp(run.created_at), run.model_dump_json(),
                       json.dumps(snapshot, allow_nan=False)))
            return run

    def get_run(self, run_id):
        with self.connection() as c:
            return self._run(c, run_id)

    def get_run_settings(self, run_id):
        with self.connection() as c:
            row = c.execute('SELECT settings_snapshot FROM runs WHERE id=?', (run_id,)).fetchone()
            return json.loads(row[0]) if row else None

    def start_run(self, run_id):
        with self.connection(write=True) as c:
            run = self._run(c, run_id)
            if not run or run.status != 'queued':
                raise StorageConflict('RUN_NOT_QUEUED')
            if c.execute('SELECT paused FROM control WHERE singleton=1').fetchone()[0]:
                raise StorageConflict('SCHEDULER_PAUSED')
            run = self._save_run(c, _change(run, status='running', phase='start', started_at=utc_now()))
            self._event(c, run_id=run.id, type='run_started', outcome='ok', message='Run started.', phase='start')
            return run

    def update_run(self, run_id, *, phase=None, counters: RunCounters | None = None, estimated_cost_usd=None):
        with self.connection(write=True) as c:
            run = self._run(c, run_id)
            if not run or run.status != 'running':
                raise StorageConflict('RUN_NOT_RUNNING')
            if c.execute('SELECT stop_requested FROM control WHERE singleton=1').fetchone()[0]:
                raise StorageConflict('STOP_IN_PROGRESS')
            fields = {}
            if phase is not None: fields['phase'] = phase
            if counters is not None:
                if any(getattr(counters, n) for n in ('published_papers','published_discoveries','published_lenses')):
                    raise ValueError('Publication counters are assigned by storage.')
                fields['counters'] = counters
            if estimated_cost_usd is not None: fields['estimated_cost_usd'] = estimated_cost_usd
            return self._save_run(c, _change(run, **fields))

    def request_stop(self, *, reason_code="STOP_REQUESTED"):
        """Persist the stop gate; caller must then interrupt/reap its worker."""
        if reason_code not in ("STOP_REQUESTED", "HTTP_STOP", "SERVER_SHUTDOWN"):
            raise ValueError("Invalid stop reason.")
        with self.connection(write=True) as c:
            active = self._active(c)
            state = c.execute('SELECT paused, stop_requested FROM control WHERE singleton=1').fetchone()
            c.execute('UPDATE control SET paused=1, stop_requested=? WHERE singleton=1', (int(active is not None),))
            if not state['paused']:
                self._event(c, run_id=active.id if active else None, type='stop_requested', outcome='info', message='Stop gate enabled; scheduler paused.', reason_code=reason_code)
            return active.id if active else None

    def _finish(self, c, run, status, **fields):
        now = utc_now()
        duration = None if run.started_at is None else max(0, int((now-run.started_at).total_seconds()*1000))
        result = self._save_run(c, _change(run, status=status, phase=None, finished_at=now, duration_ms=duration, **fields))
        self._event(c, run_id=run.id, type='run_finished', outcome='cancelled' if status=='cancelled' else 'error' if status=='failed' else 'ok', message=f'Run finished: {status}.')
        return result

    def confirm_stopped(self, run_id):
        """Call only after the supervisor confirms no worker remains."""
        with self.connection(write=True) as c:
            run = self._run(c, run_id)
            if not run:
                raise StorageConflict('RUN_NOT_FOUND')
            if run.status == 'cancelled': return run
            if run.status not in ACTIVE or not c.execute('SELECT stop_requested FROM control WHERE singleton=1').fetchone()[0]:
                raise StorageConflict('STOP_NOT_REQUESTED')
            self._event(c, run_id=run_id, type='worker_stopped', outcome='cancelled', message='Supervisor confirmed worker stopped.')
            result = self._finish(c, run, 'cancelled')
            c.execute('UPDATE control SET stop_requested=0 WHERE singleton=1')
            return result

    def resume(self):
        with self.connection(write=True) as c:
            state = c.execute('SELECT paused,stop_requested FROM control WHERE singleton=1').fetchone()
            if state['stop_requested']:
                raise StorageConflict('STOP_IN_PROGRESS')
            if state['paused']:
                c.execute('UPDATE control SET paused=0 WHERE singleton=1')
                self._event(c, type='scheduler_changed', outcome='info', message='Scheduler explicitly resumed.')

    def finish_without_publication(self, run_id, status, *, error: SafeError | None = None):
        if status not in ('failed','partial','no_updates'):
            raise ValueError('Invalid non-publication terminal state.')
        with self.connection(write=True) as c:
            run = self._run(c, run_id)
            if not run or run.status not in ACTIVE: raise StorageConflict('RUN_NOT_ACTIVE')
            if c.execute('SELECT stop_requested FROM control WHERE singleton=1').fetchone()[0]:
                raise StorageConflict('STOP_IN_PROGRESS')
            return self._finish(c, run, status, error=error)

    def recover_interrupted(self):
        """Only on exclusive supervisor startup, after ruling out orphan workers."""
        with self.connection(write=True) as c:
            run = self._active(c)
            if run is None: return None
            state = c.execute('SELECT stop_requested FROM control WHERE singleton=1').fetchone()
            c.execute('UPDATE control SET paused=1, stop_requested=0 WHERE singleton=1')
            return self._finish(c, run, 'cancelled' if state[0] else 'failed',
                                error=None if state[0] else SafeError(code='INTERRUPTED', message='Previous run interrupted.'))

    def _event(self, c, *, type, outcome, message, run_id=None, **fields):
        # Caller must pass sanitised summaries; never raw provider bodies or credentials.
        run = self._run(c, run_id) if run_id else None
        if run_id and not run: raise ValueError('Unknown audit run.')
        seq = None if run is None else c.execute('SELECT COALESCE(MAX(sequence),0)+1 FROM audit WHERE run_id=?', (run_id,)).fetchone()[0]
        cursor = c.execute('INSERT INTO audit(run_id,sequence,payload) VALUES (?,?,?)', (run_id,seq,'{}'))
        event = AuditEvent(event_id=cursor.lastrowid, run_id=run_id, sequence=seq, mode=run.mode if run else None,
                           type=type, outcome=outcome, message=message, **fields)
        c.execute('UPDATE audit SET payload=? WHERE event_id=?', (event.model_dump_json(), event.event_id))
        return event

    def append_event(self, **fields):
        with self.connection(write=True) as c: return self._event(c, **fields)

    @staticmethod
    def _page(c, table, model, where, params, order, limit, offset):
        if not 1 <= limit <= 100 or offset < 0: raise ValueError('Invalid pagination.')
        total = c.execute(f'SELECT COUNT(*) FROM {table} {where}', params).fetchone()[0]
        rows = c.execute(f'SELECT payload FROM {table} {where} ORDER BY {order} LIMIT ? OFFSET ?', (*params, limit, offset)).fetchall()
        return {'items': [_load(row, model) for row in rows], 'total': total, 'limit': limit, 'offset': offset}

    def list_runs(self, *, mode=None, limit=25, offset=0):
        with self.connection() as c:
            return self._page(c, 'runs', AgentRun, 'WHERE mode=?' if mode else '', (mode,) if mode else (), 'created_at DESC,id', limit, offset)

    def list_events(self, *, run_id=None, after_id=None, limit=25, offset=0):
        conditions, params = [], []
        if run_id is not None: conditions.append('run_id=?'); params.append(run_id)
        if after_id is not None: conditions.append('event_id>?'); params.append(after_id)
        with self.connection() as c:
            return self._page(c, 'audit', AuditEvent, 'WHERE ' + ' AND '.join(conditions) if conditions else '', tuple(params), 'event_id ASC' if after_id is not None else 'event_id DESC', limit, offset)

    def get_record(self, kind, record_id, mode):
        model = TABLES[kind]
        with self.connection() as c:
            return _load(c.execute(f'SELECT payload FROM {kind} WHERE id=? AND mode=?', (record_id, mode)).fetchone(), model)

    def list_records(self, kind, mode, *, run_id=None, limit=25, offset=0):
        model = TABLES[kind]
        if run_id is not None and kind == 'papers': raise ValueError('Paper run filter unsupported.')
        where = 'WHERE mode=?' + (' AND run_id=?' if run_id is not None else '')
        params = (mode, run_id) if run_id is not None else (mode,)
        order = 'score DESC,id' if kind == 'lenses' and run_id is not None else 'created_at DESC,id'
        with self.connection() as c: return self._page(c, kind, model, where, params, order, limit, offset)

    def counts(self, mode):
        with self.connection() as c:
            return {kind: c.execute(f'SELECT COUNT(*) FROM {kind} WHERE mode=?', (mode,)).fetchone()[0] for kind in TABLES}

    def find_paper(self, mode, source, source_id, version=None):
        with self.connection() as c:
            return _load(c.execute('SELECT payload FROM papers WHERE mode=? AND source=? AND source_id=? AND version=?', (mode,source,source_id,version or '')).fetchone(), ResearchPaper)

    @staticmethod
    def _cited(c, ids, mode):
        result = []
        for evidence_id in dict.fromkeys(ids):
            row = c.execute('SELECT e.payload, p.payload AS paper FROM evidence e JOIN papers p ON p.id=e.paper_id WHERE e.id=? AND p.mode=?', (evidence_id,mode)).fetchone()
            if not row: raise PublicationError('Unresolved or cross-mode evidence ID.')
            e = Evidence.model_validate_json(row['payload'])
            p = ResearchPaper.model_validate_json(row['paper'])
            result.append(CitedEvidence(**e.model_dump(), source_title=p.title, source_url=p.source_url))
        return result

    def cited_evidence(self, ids, mode):
        with self.connection() as c: return self._cited(c, ids, mode)

    def publish(self, run_id, *, papers: Sequence[ResearchPaper] = (), discoveries: Sequence[Discovery] = (),
                lenses: Sequence[InterdisciplinaryLens] = (), briefing: Briefing,
                full_text_verifier: Callable[[ResearchPaper, Evidence], bool] | None = None,
                partial=False):
        """Commit all records and terminal state in one transaction.

        Full-text evidence fails closed unless a trusted backend verifier confirms
        the actual downloaded PDF page. Verification runs outside the write lock.
        This validates excerpt fidelity, not scientific conclusions.
        """
        papers = [ResearchPaper.model_validate(p.model_dump()) for p in papers]
        discoveries = [Discovery.model_validate(d.model_dump()) for d in discoveries]
        lenses = [InterdisciplinaryLens.model_validate(l.model_dump()) for l in lenses]
        briefing = Briefing.model_validate(briefing.model_dump())
        for paper in papers:
            for evidence in paper.evidence:
                if evidence.evidence_type == 'abstract':
                    ok = bool(paper.abstract and _normalise(evidence.excerpt) in _normalise(paper.abstract))
                else:
                    ok = full_text_verifier is not None and full_text_verifier(paper, evidence) is True
                if not ok: raise PublicationError('Evidence excerpt verification failed.')
        with self.connection(write=True) as c:
            run = self._run(c, run_id)
            if not run or run.status != 'running': raise StorageConflict('RUN_NOT_RUNNING')
            if c.execute('SELECT paused OR stop_requested FROM control WHERE singleton=1').fetchone()[0]:
                raise StorageConflict('STOP_IN_PROGRESS')
            mode = run.mode
            if briefing.run_id != run_id or briefing.mode != mode:
                raise PublicationError('Briefing run or mode mismatch.')
            new_papers = 0
            settings = json.loads(c.execute('SELECT settings_snapshot FROM runs WHERE id=?', (run_id,)).fetchone()[0])
            if len(papers) > settings.get('max_papers', 20) or len(discoveries) > settings.get('max_discoveries', 10) or len(lenses) > settings.get('max_lenses', 10):
                raise PublicationError('Publication exceeds configured record limits.')
            discovery_keys = [(_normalise(d.domain).casefold(), _normalise(d.concept).casefold()) for d in discoveries]
            if len(set(discovery_keys)) != len(discovery_keys):
                raise PublicationError('Duplicate discovery concept in run.')
            for p in papers:
                if p.mode != mode: raise PublicationError('Paper mode mismatch.')
                old = _load(c.execute('SELECT payload FROM papers WHERE id=?', (p.id,)).fetchone(), ResearchPaper)
                if old:
                    if old != p: raise PublicationError('Published paper is immutable.')
                    continue
                if c.execute('SELECT 1 FROM papers WHERE mode=? AND source=? AND source_id=? AND version=?', (mode,p.source,p.source_id,p.version or '')).fetchone():
                    raise PublicationError('Duplicate paper; reuse its canonical record ID.')
                c.execute('INSERT INTO papers VALUES (?,?,?,?,?,?,?)', (p.id,mode,p.source,p.source_id,p.version or '',_stamp(),p.model_dump_json()))
                new_papers += 1
                for e in p.evidence: c.execute('INSERT INTO evidence VALUES (?,?,?)', (e.id,p.id,e.model_dump_json()))
            if lenses and not (run.profile_snapshot and run.profile_snapshot.problem):
                raise PublicationError('Research problem required for lenses.')
            if sum(l.pathway is not None for l in lenses) > 1:
                raise PublicationError('At most one initial detailed pathway.')
            anchors = {d.domain.casefold() for d in run.profile_snapshot.domains if d.level in ('intermediate','advanced','expert')} if run.profile_snapshot else set()
            for kind, records in (('discoveries',discoveries),('lenses',lenses)):
                for obj in records:
                    if obj.mode != mode or obj.run_id != run_id: raise PublicationError('Publication run or mode mismatch.')
                    ids = list(obj.evidence_ids)
                    for bridge in obj.bridges:
                        if bridge.familiar_domain.casefold() not in anchors: raise PublicationError('Bridge lacks a familiar profile anchor.')
                        ids.extend(bridge.evidence_ids)
                    if kind == 'lenses' and obj.pathway: ids.extend(obj.pathway.evidence_ids)
                    self._cited(c, ids, mode)
                    if kind == 'lenses':
                        c.execute('INSERT INTO lenses VALUES (?,?,?,?,?,?)', (obj.id,mode,run_id,_stamp(obj.created_at),obj.score,obj.model_dump_json()))
                    else:
                        for row in c.execute('SELECT d.payload, r.payload AS prior_run FROM discoveries d JOIN runs r ON r.id=d.run_id WHERE d.mode=?', (mode,)):
                            prior = Discovery.model_validate_json(row['payload'])
                            prior_run = AgentRun.model_validate_json(row['prior_run'])
                            if (prior_run.profile_revision == run.profile_revision and
                                (_normalise(prior.domain).casefold(), _normalise(prior.concept).casefold()) == (_normalise(obj.domain).casefold(), _normalise(obj.concept).casefold()) and
                                set(prior.evidence_ids) == set(obj.evidence_ids)):
                                raise PublicationError('Unchanged discovery for this profile revision.')
                        c.execute('INSERT INTO discoveries VALUES (?,?,?,?,?)', (obj.id,mode,run_id,_stamp(obj.created_at),obj.model_dump_json()))
            if set(briefing.discovery_ids) != {d.id for d in discoveries} or set(briefing.lens_ids) != {l.id for l in lenses}:
                raise PublicationError('Briefing must reference all and only this publication’s discoveries and lenses.')
            for pid in briefing.paper_ids:
                if not c.execute('SELECT 1 FROM papers WHERE id=? AND mode=?',(pid,mode)).fetchone(): raise PublicationError('Unresolved briefing paper.')
            if not {p.id for p in papers} <= set(briefing.paper_ids): raise PublicationError('New papers absent from briefing.')
            canonical = self._cited(c, [e.id for e in briefing.evidence], mode)
            if canonical != briefing.evidence: raise PublicationError('Briefing citation differs from stored evidence.')
            nested_ids = {eid for d in [*discoveries,*lenses] for eid in d.evidence_ids}
            for d in [*discoveries,*lenses]:
                for b in d.bridges: nested_ids.update(b.evidence_ids)
                if isinstance(d,InterdisciplinaryLens) and d.pathway: nested_ids.update(d.pathway.evidence_ids)
            if not nested_ids <= {e.id for e in canonical}: raise PublicationError('Briefing lacks interdisciplinary evidence.')
            if not (new_papers or discoveries or lenses): raise PublicationError('Use no_updates for empty publication.')
            c.execute('INSERT INTO briefings VALUES (?,?,?,?,?)', (briefing.id,mode,run_id,_stamp(briefing.created_at),briefing.model_dump_json()))
            counts = _change(run.counters, published_papers=new_papers, published_discoveries=len(discoveries), published_lenses=len(lenses))
            self._event(c,run_id=run_id,type='publication',outcome='ok',message='Research records and briefing committed.')
            return self._finish(c,run,'partial' if partial else 'success',counters=counts,briefing_id=briefing.id)
