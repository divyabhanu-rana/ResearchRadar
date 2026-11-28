"""Single local supervisor: scheduled spawn, hard cancellation and guarded publication."""
from datetime import timedelta
from pathlib import Path
from threading import Event, RLock, Thread
from time import monotonic
import multiprocessing as mp

from researchradar.models import SafeError, utc_now
from researchradar.storage.database import StorageConflict
from researchradar.storage.artefacts import export_briefing
from researchradar.safety.audit import append_worker_event
from researchradar.worker import run_worker


class Supervisor:
    def __init__(self, settings, db, *, worker_target=run_worker):
        self.settings, self.db = settings, db
        self.worker_target = worker_target
        self.ctx = mp.get_context('spawn')
        self.lock = RLock()
        self.closing = Event()
        self.thread = None
        self.process = None
        self.receiver = None
        self.run_id = None
        self.result = None
        self.worker_error = False
        self.deadline = None
        self.due = None
        self.timed_out = False
        self.lease = None

    def _acquire_lease(self):
        # One supervisor per local database, including across server processes.
        path = Path(str(self.db.path) + '.supervisor.lock')
        handle = path.open('a+b')
        try:
            if handle.seek(0, 2) == 0:
                handle.write(b'0'); handle.flush()
            handle.seek(0)
            if __import__('os').name == 'nt':
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            handle.close()
            raise RuntimeError('Another supervisor owns this database.') from None
        self.lease = handle

    def startup(self):
        with self.lock:
            if self.thread is not None:
                raise RuntimeError('Supervisor already started.')
            self._acquire_lease()
            try:
                # A previous worker cannot publish: only the owner process writes.
                # Its parent watchdog exits when the original parent disappears.
                self.db.recover_interrupted()
                if not self.db.get_control()['paused']:
                    self.due = monotonic() + self.settings.radar_first_run_delay_seconds
                self.closing.clear()
                self.thread = Thread(target=self._loop, name='radar-supervisor', daemon=True)
                self.thread.start()
            except BaseException:
                self.lease.close(); self.lease = None
                raise

    def _snapshot(self):
        s = self.settings
        return {name: getattr(s, attr) for name, attr in {
            'topic':'radar_topic', 'interval_seconds':'radar_interval_seconds',
            'lookback_days':'radar_lookback_days', 'max_candidates':'radar_max_candidates',
            'max_papers':'radar_max_papers', 'max_discoveries':'radar_max_discoveries',
            'max_lenses':'radar_max_lenses', 'max_search_calls':'radar_max_search_calls',
            'max_model_calls':'radar_max_model_calls', 'run_timeout_seconds':'radar_run_timeout_seconds',
            'max_estimated_cost_usd':'radar_max_estimated_cost_usd',
            'exploration_ratio':'radar_exploration_ratio', 'serendipity_enabled':'radar_enable_serendipity',
        }.items()}

    def _start(self, trigger):
        if self.closing.is_set() or self.thread is None:
            raise StorageConflict('SUPERVISOR_NOT_RUNNING')
        if self.process is not None:
            raise StorageConflict('RUN_ACTIVE')
        run = self.db.create_run(self.settings.radar_mode, trigger, settings_snapshot=self._snapshot())
        receiver = sender = proc = None
        try:
            run = self.db.start_run(run.id)
            receiver, sender = self.ctx.Pipe(duplex=False)
            proc = self.ctx.Process(target=self.worker_target,
                args=(self.settings, str(self.db.path.resolve()), run, sender), daemon=True)
            self.deadline = monotonic() + self.settings.radar_run_timeout_seconds
            proc.start()
            sender.close()
        except Exception:
            if sender is not None: sender.close()
            if receiver is not None: receiver.close()
            if proc is not None and proc.pid is not None:
                if proc.is_alive(): proc.kill()
                proc.join()
                proc.close()
            self.db.finish_without_publication(run.id,'failed',error=SafeError(code='WORKER_START_FAILED', message='Worker failed to start.'))
            self.due = monotonic() + self.settings.radar_interval_seconds
            raise StorageConflict('WORKER_START_FAILED') from None
        self.process, self.receiver, self.run_id = proc, receiver, run.id
        self.result, self.worker_error, self.timed_out = None, False, False
        self.due = None
        return {'run_id':run.id,'status':'running'}

    def start_manual(self):
        with self.lock:
            return self._start('manual')

    def stop(self, *, reason_code="STOP_REQUESTED"):
        with self.lock:
            self.db.request_stop(reason_code=reason_code)
            self.due = None
            if self.process is not None and self.process.is_alive():
                self.process.kill()
            # The monitor confirms cancellation only after join/reaping.

    def resume(self):
        with self.lock:
            if self.process is not None and self.db.get_control()['stop_requested']:
                raise StorageConflict('STOP_IN_PROGRESS')
            was_paused = self.db.get_control()['paused']
            self.db.resume()
            if was_paused and self.process is None:
                self.due = monotonic() + self.settings.radar_interval_seconds

    def status(self):
        with self.lock:
            c = self.db.get_control()
            latest = self.db.list_runs(limit=1)['items']
            return dict(mode=self.settings.radar_mode, scheduler_state='paused' if c['paused'] else 'enabled',
                        worker_state='stopping' if c['stop_requested'] else 'running' if c['active_run_id'] else 'idle',
                        active_run_id=c['active_run_id'], last_run_id=latest[0].id if latest else None,
                        next_run_at=utc_now()+timedelta(seconds=max(0,self.due-monotonic())) if self.due is not None and not c['paused'] else None,
                        updated_at=utc_now())

    def _drain(self):
        if self.receiver is None:
            return
        # Worker messages are trusted local IPC, not provider-controlled pickles.
        for _ in range(128):
            try:
                # Windows named pipes can raise ERROR_BROKEN_PIPE in poll()
                # itself after the sender exits, not just in recv().
                if not self.receiver.poll():
                    break
                kind, payload = self.receiver.recv()
            except (EOFError, OSError) as exc:
                normal_eof = (
                    isinstance(exc, (EOFError, BrokenPipeError))
                    or getattr(exc, 'winerror', None) in (109, 232, 233)
                )
                receiver, self.receiver = self.receiver, None
                receiver.close()
                if not normal_eof:
                    # Unexpected IPC faults must never permit publication.
                    self.worker_error = True
                    raise
                # Final status is determined only after the child is reaped:
                # a complete result and zero exit code are still required.
                break
            if kind == 'event':
                append_worker_event(self.db,self.run_id,payload)
            elif kind == 'result': self.result = payload
            elif kind == 'error': self.worker_error = True

    def _finish(self):
        self.process.join()
        exitcode = self.process.exitcode
        try:
            self._drain()
            control = self.db.get_control()
            if control['stop_requested']:
                self.db.confirm_stopped(self.run_id)
            elif self.timed_out:
                self.db.finish_without_publication(self.run_id,'failed',error=SafeError(code='RUN_TIMEOUT',message='Run deadline exceeded; worker stopped.'))
            elif exitcode != 0 or self.worker_error or self.result is None:
                self.db.finish_without_publication(self.run_id,'failed',error=SafeError(code='WORKER_FAILED',message='Worker exited without a complete result.'))
            else:
                r = self.result
                self.db.update_run(self.run_id,phase='verify',counters=r.counters,estimated_cost_usd=r.usage.estimated_cost_usd)
                if r.briefing is not None:
                    final = self.db.publish(self.run_id,papers=r.papers,discoveries=r.discoveries,lenses=r.lenses,briefing=r.briefing,partial=r.partial,full_text_verifier=r.verify_full_text)
                    try:
                        export_briefing(self.db,final,getattr(self.settings,'briefings_dir',self.db.path.parent/'briefings'))
                    except Exception:
                        # SQLite is authoritative; a failed derived file export is
                        # separately audited and can be retried from immutable data.
                        self.db.append_event(run_id=final.id,type='decision',outcome='error',message='Briefing file export failed; database publication remains intact.',reason_code='BRIEFING_EXPORT_FAILED')
                else:
                    self.db.finish_without_publication(self.run_id,'partial' if r.partial else 'no_updates')
        except Exception:
            if self.db.get_control()['stop_requested']:
                self.db.confirm_stopped(self.run_id)
            else:
                run = self.db.get_run(self.run_id)
                if run.status in ('queued','running'):
                    self.db.finish_without_publication(self.run_id,'failed',error=SafeError(code='PUBLICATION_FAILED',message='Prepared result was not published.'))
        finally:
            if self.receiver is not None: self.receiver.close()
            self.process.close()
            self.receiver = self.process = self.run_id = self.result = None
            self.deadline = None
            self.due = None if self.db.get_control()['paused'] else monotonic()+self.settings.radar_interval_seconds

    def _tick(self):
        with self.lock:
            if self.process is not None:
                if monotonic() >= self.deadline:
                    self.timed_out = True
                    if self.process.is_alive(): self.process.kill()
                self._drain()
                if not self.process.is_alive(): self._finish()
            elif self.due is not None and monotonic() >= self.due and not self.db.get_control()['paused']:
                try: self._start('scheduled')
                except StorageConflict:
                    self.due = monotonic()+self.settings.radar_interval_seconds

    def _loop(self):
        while not self.closing.wait(.05):
            try:
                self._tick()
            except Exception:
                # Fail closed on monitoring errors; never publish a result after an
                # unhandled monitor failure. Retry cleanup in subsequent ticks.
                with self.lock:
                    self.worker_error = True
                    if self.process is not None and self.process.is_alive(): self.process.kill()
                    if self.process is None: self.due = monotonic()+self.settings.radar_interval_seconds

    def shutdown(self):
        self.closing.set()
        if self.thread is not None: self.thread.join()
        with self.lock:
            try:
                if self.process is not None:
                    self.stop(reason_code="SERVER_SHUTDOWN")
                    self.process.join()
                    self._finish()
            finally:
                self.thread = None
                if self.lease is not None: self.lease.close(); self.lease = None
