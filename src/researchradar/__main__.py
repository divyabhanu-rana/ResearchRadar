"""Run the local ResearchRadar API with its single execution supervisor."""
import multiprocessing
import uvicorn
from researchradar.config import get_settings
from researchradar.storage.database import Database
from researchradar.supervisor import Supervisor
from researchradar.web.app import create_app


def main():
    settings = get_settings()
    db = Database(settings.database_path)
    uvicorn.run(create_app(settings, db, Supervisor(settings, db)), host=settings.radar_host,
                port=settings.radar_port, workers=1, proxy_headers=False)


if __name__ == '__main__':
    multiprocessing.freeze_support()
    main()
