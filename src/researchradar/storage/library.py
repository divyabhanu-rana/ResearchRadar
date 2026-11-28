"""Read-only views of published papers and briefings."""
from researchradar.storage.database import Database


def list_papers(db: Database, mode, **pagination):
    return db.list_records('papers', mode, **pagination)


def get_paper(db: Database, mode, paper_id):
    return db.get_record('papers', paper_id, mode)


def find_paper(db: Database, mode, source, source_id, version=None):
    return db.find_paper(mode, source, source_id, version)


def list_briefings(db: Database, mode, **pagination):
    return db.list_records('briefings', mode, **pagination)


def get_briefing(db: Database, mode, briefing_id):
    return db.get_record('briefings', briefing_id, mode)
