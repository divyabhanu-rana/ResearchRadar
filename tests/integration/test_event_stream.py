import json
import pytest
from researchradar.storage.database import Database
from researchradar.web.events import event_stream

class Connected:
    async def is_disconnected(self):
        return False

@pytest.mark.asyncio
async def test_sse_replay_order_and_resume(tmp_path):
    db=Database(tmp_path/'radar.db'); db.initialise()
    events=[db.append_event(type='decision',outcome='info',message=f'Test {i}') for i in range(3)]
    stream=event_stream(db,Connected(),events[0].event_id)
    try:
        for e in events[1:]:
            chunk=await anext(stream)
            assert chunk.startswith(f'id: {e.event_id}\nevent: radar_event\n')
            assert json.loads(chunk.split('data: ',1)[1])['event_id']==e.event_id
    finally:
        await stream.aclose()

@pytest.mark.asyncio
async def test_sse_heartbeat_is_not_audit(tmp_path):
    db=Database(tmp_path/'radar.db'); db.initialise()
    stream=event_stream(db,Connected(),0,heartbeat_seconds=0)
    try:
        assert await anext(stream)==': heartbeat\n\n'
        assert db.list_events()['total']==0
    finally:
        await stream.aclose()
