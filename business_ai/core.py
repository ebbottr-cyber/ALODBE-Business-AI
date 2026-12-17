from decimal import Decimal
import psutil

RAM_LIMIT = 8 * 1024**3


def can_start(project_bytes: int, requested_bytes: int, available_bytes: int) -> bool:
    if min(project_bytes, requested_bytes, available_bytes) < 0:
        raise ValueError('negative memory')
    return (project_bytes < RAM_LIMIT * 0.85
            and project_bytes + requested_bytes <= RAM_LIMIT
            and available_bytes - requested_bytes >= 1024**3)


def memory_status():
    process = psutil.Process()
    processes = [process, *process.children(recursive=True)]
    used = sum(p.memory_info().rss for p in processes if p.is_running())
    available = psutil.virtual_memory().available
    return {'process_tree_rss': used, 'available_bytes': available,
            'limit_bytes': RAM_LIMIT, 'can_start_small_task': can_start(used, 128*1024**2, available),
            'hard_limit_enforced': False}


def contribution(revenue: Decimal, costs: list[Decimal]) -> Decimal:
    if not revenue.is_finite() or revenue < 0 or any(not c.is_finite() or c < 0 for c in costs):
        raise ValueError('invalid amount')
    return revenue - sum(costs, Decimal(0))
