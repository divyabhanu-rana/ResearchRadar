"""Replay durable events; polling is intentionally independent of the worker."""
import asyncio
import time
from starlette.concurrency import run_in_threadpool

async def event_stream(db, request, after_id: int, *, poll_seconds=0.5, heartbeat_seconds=15):
    cursor = after_id
    latest = await run_in_threadpool(db.list_events, limit=1)
    high = latest['items'][0].event_id if latest['items'] else 0
    if cursor > high:
        yield 'event: reset_required\ndata: {}\n\n'
        return
    last_sent = time.monotonic()
    while not await request.is_disconnected():
        page = await run_in_threadpool(db.list_events, after_id=cursor, limit=100)
        for event in page['items']:
            if await request.is_disconnected():
                return
            cursor = event.event_id
            yield f'id: {cursor}\nevent: radar_event\ndata: {event.model_dump_json()}\n\n'
            last_sent = time.monotonic()
        if page['items']:
            continue
        if time.monotonic() - last_sent >= heartbeat_seconds:
            yield ': heartbeat\n\n'
            last_sent = time.monotonic()
        await asyncio.sleep(poll_seconds)
