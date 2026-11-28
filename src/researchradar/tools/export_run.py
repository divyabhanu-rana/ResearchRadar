"""Export real, durable events of a completed run for review or submission."""
import argparse
from pathlib import Path
from researchradar.storage.database import Database
from researchradar.storage.artefacts import export_trace, export_briefing


def main():
    from researchradar.config import get_settings
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-id',help='Run UUID; defaults to latest run of current mode.')
    args=parser.parse_args()
    settings=get_settings()
    db=Database(settings.database_path)
    if not db.path.is_file(): parser.error('No database exists.')
    if args.run_id: run=db.get_run(args.run_id)
    else:
        rows=db.list_runs(mode=settings.radar_mode,limit=1)['items']
        run=rows[0] if rows else None
    if run is None or run.status in ('queued','running'): parser.error('Select a completed run.')
    folder={'success':'successful_runs','no_updates':'successful_runs','partial':'failed_runs','failed':'failed_runs','cancelled':'cancelled_runs'}[run.status]
    path=export_trace(db,run,Path('traces')/folder)
    print('Trace:',path,'Mode:',run.mode,'Status:',run.status)
    if run.briefing_id: print('Briefing:',export_briefing(db,run,settings.briefings_dir))


if __name__=='__main__': main()
