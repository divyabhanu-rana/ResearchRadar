"""Spawned research worker. No publication or control-plane writes."""
import os
import multiprocessing as mp
from threading import Thread
from time import sleep
from researchradar.storage.database import Database
from researchradar.workflow import prepare_run
from researchradar.safety.budgets import RunBudget


def _watch_parent():
    parent = mp.parent_process()
    if parent is None:
        return
    while parent.is_alive():
        sleep(.2)
    # Never continue provider work indefinitely if the supervisor disappears.
    os._exit(2)


class ObservedBudget(RunBudget):
    def __init__(self, settings, observer):
        super().__init__(settings)
        self.observer = observer

    def reserve(self, kind, estimated_cost=0):
        super().reserve(kind, estimated_cost)
        self.observer(type='budget_update', outcome='info', message='Resources reserved before external call.',
                      phase=None, tool=None, estimated_cost_usd=self.snapshot().estimated_cost_usd)


def run_worker(settings, db_path, run, sender):
    Thread(target=_watch_parent, daemon=True).start()
    try:
        db = Database(db_path)
        def observe(**event):
            sender.send(('event', event))
        # Bound historical context to the most recent 100 records.
        previous = db.list_records('discoveries', run.mode, limit=100, offset=0)['items']
        previous = [d for d in previous if db.get_run(d.run_id).profile_revision == run.profile_revision]
        result = prepare_run(settings, run, known_paper=lambda p: bool(db.find_paper(p.mode,p.source,p.source_id,p.version)),
                             previous_discoveries=previous, observer=observe,
                             budget=ObservedBudget(settings, observe))
        sender.send(('result', result))
    except Exception:
        # Raw provider exceptions may contain credentials or hostile content.
        sender.send(('error', None))
    finally:
        sender.close()
