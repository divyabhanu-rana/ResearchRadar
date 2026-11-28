"""Researcher profile access, with revision checks handled by Database."""
from researchradar.models import ProfileUpdate, ResearcherProfile
from researchradar.storage.database import Database


def get_profile(db: Database) -> ResearcherProfile:
    return db.get_profile()


def update_profile(db: Database, update: ProfileUpdate) -> ResearcherProfile:
    return db.update_profile(update)