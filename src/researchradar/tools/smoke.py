"""Manual diagnostic, not the scheduled agent. Writes only to a temporary database."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from researchradar.models import ProfileUpdate, SafeError
from researchradar.storage.database import Database
from researchradar.workflow import prepare_run


def main():
    from researchradar.config import Settings, get_settings
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true', help='Make bounded real provider calls (may incur charges).')
    args=parser.parse_args()
    current=get_settings()
    settings=Settings(radar_mode='live' if args.live else 'fixture')
    # Read the existing profile without modifying it. Fall back to a demo profile.
    if current.database_path.is_file():
        profile=Database(current.database_path).get_profile()
        update=ProfileUpdate.model_validate(profile.model_dump(include={'domains','interests','problem'}))
    else:
        update=ProfileUpdate(domains=[],interests=[],problem=None)
    if not update.problem:
        update=ProfileUpdate(domains=[{'domain':'Biology','level':'expert'},{'domain':'Physics','level':'beginner'}],
            interests=['Antibiotic resistance'],problem={'statement':'How can the spread of antibiotic resistance be modelled?',
            'objectives':['Identify interdisciplinary research methods'],'constraints':['Use public literature']})
    with TemporaryDirectory(prefix='researchradar-smoke-') as directory:
        db=Database(Path(directory)/'test.db'); db.initialise(); db.update_profile(update)
        run=db.start_run(db.create_run(settings.radar_mode,'manual',settings_snapshot={
            'max_papers':settings.radar_max_papers,'max_discoveries':settings.radar_max_discoveries,
            'max_lenses':settings.radar_max_lenses}).id)
        def observe(**event):
            db.append_event(run_id=run.id,**event)
            print(event['type'],event['phase'],event.get('tool') or '',event['outcome'],flush=True)
        try:
            result=prepare_run(settings,run,observer=observe)
            db.update_run(run.id,phase='verify',counters=result.counters,
                          estimated_cost_usd=result.usage.estimated_cost_usd)
            if result.briefing:
                final=db.publish(run.id,papers=result.papers,discoveries=result.discoveries,
                    lenses=result.lenses,briefing=result.briefing,partial=result.partial,full_text_verifier=result.verify_full_text)
            else:
                final=db.finish_without_publication(run.id,'partial' if result.partial else 'no_updates')
            print(json.dumps({'mode':run.mode,'status':final.status,'counts':db.counts(run.mode),
                'budget':result.usage.model_dump(mode='json'),
                'papers':[{'title':p.title,'url':p.source_url,'evidence_types':sorted({e.evidence_type for e in p.evidence})} for p in result.papers],
                'discoveries':[{'title':d.title,'domain':d.domain,'novelty_basis':d.novelty_basis} for d in result.discoveries],
                'lenses':[{'title':l.title,'disciplines':l.disciplines,'score':l.score,'has_pathway':bool(l.pathway)} for l in result.lenses]},indent=2))
        except Exception as exc:
            # Keep provider response bodies, credentials and untrusted text out of error output.
            db.finish_without_publication(run.id,'failed',error=SafeError(code='DIAGNOSTIC_FAILED',message='Diagnostic did not complete.'))
            print('Diagnostic failed:',type(exc).__name__)
            return 1
    return 0


if __name__=='__main__':
    raise SystemExit(main())
