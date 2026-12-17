from decimal import Decimal
import psutil
from .windows_job import verified_job

RAM_LIMIT = 8 * 1024**3
MODEL_RESERVATION = 4 * 1024**3


def can_start(project_bytes: int, requested_bytes: int, available_bytes: int) -> bool:
    if min(project_bytes, requested_bytes, available_bytes) < 0:
        raise ValueError('negative memory')
    return (project_bytes < RAM_LIMIT * 0.85
            and project_bytes + requested_bytes <= RAM_LIMIT * 0.85
            and available_bytes - requested_bytes >= 1024**3)


def _process_tree(process):
    return {p.pid: p for p in [process, *process.children(recursive=True)]}


def memory_status(model_pid=None):
    available = psutil.virtual_memory().available
    used = None
    model_verified = False
    model_bytes = None
    try:
        tree = _process_tree(psutil.Process())
        used = sum(p.memory_info().rss for p in tree.values())
        if model_pid is not None:
            model = psutil.Process(model_pid)
            # Fail closed unless the specified Ollama process owns the dedicated listener.
            if model.name().lower() in {'ollama', 'ollama.exe'} and any(
                c.status == psutil.CONN_LISTEN and c.laddr
                and c.laddr.ip == '127.0.0.1' and c.laddr.port == 11435
                for c in model.net_connections(kind='tcp')
            ):
                mtree = _process_tree(model)
                model_bytes = sum(p.memory_info().rss for pid, p in mtree.items() if pid not in tree)
                used += model_bytes
                model_verified = True
    except (psutil.Error, OSError):
        used = None
        model_verified = False
    cap_verified = verified_job(model_pid)
    return {'process_tree_rss': used, 'available_bytes': available,
            'model_tree_rss': model_bytes, 'model_listener_verified': model_verified,
            'limit_bytes': RAM_LIMIT,
            'can_start_small_task': used is not None and can_start(used, 128*1024**2, available),
            'can_start_model_task': cap_verified and model_verified and used is not None
                 and can_start(used, MODEL_RESERVATION, available),
            'hard_limit_enforced': cap_verified, 'limit_kind': 'WINDOWS_JOB_COMMIT' if cap_verified else 'ADMISSION_ONLY'}


def contribution(revenue: Decimal, costs: list[Decimal]) -> Decimal:
    if not revenue.is_finite() or revenue < 0 or any(not c.is_finite() or c < 0 for c in costs):
        raise ValueError('invalid amount')
    return revenue - sum(costs, Decimal(0))
