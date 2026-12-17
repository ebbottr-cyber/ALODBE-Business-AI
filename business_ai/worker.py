"""Single worker loop; operator must supply a dedicated local model."""
import asyncio
import json
import uuid
from .core import memory_status
from .office import Task

async def run_worker(queue, office, stop):
    owner = uuid.uuid4().hex
    while not stop.is_set():
        if memory_status()['can_start_small_task']:
            job = await asyncio.to_thread(queue.claim, owner)
            if job:
                try:
                    result = await office.run(Task(job[1],job[2]))
                except Exception as exc:
                    await asyncio.to_thread(queue.finish,job[0],owner,type(exc).__name__,False)
                else:
                    await asyncio.to_thread(queue.finish,job[0],owner,json.dumps(result,ensure_ascii=False))
        try:
            await asyncio.wait_for(stop.wait(),timeout=5)
        except TimeoutError:
            pass
