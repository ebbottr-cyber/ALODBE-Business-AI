"""Single polling worker with explicit admission check and durable results."""
import asyncio
import json
import uuid
from .office import Task

async def run_worker(queue, office, stop, admit, interval=5):
    owner = uuid.uuid4().hex
    while not stop.is_set():
        if await asyncio.to_thread(admit):
            job = await asyncio.to_thread(queue.claim, owner)
            if job:
                try:
                    result = await office.run(Task(job[1],job[2],job[3]))
                except Exception as exc:
                    # Timeout/network failures cannot prove that model work stopped.
                    # Block subsequent dispatch until operator review.
                    await asyncio.to_thread(queue.review,job[0],owner,type(exc).__name__)
                else:
                    await asyncio.to_thread(queue.finish,job[0],owner,json.dumps(result,ensure_ascii=False))
        try:
            await asyncio.wait_for(stop.wait(),timeout=interval)
        except TimeoutError:
            pass
