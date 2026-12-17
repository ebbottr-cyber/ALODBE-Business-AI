"""Foreground, project-only launcher. No tasks, services, firewall or downloads."""
import argparse
import os
from pathlib import Path
import secrets
import subprocess
import sys
import time
import uuid

import psutil
import httpx
from .core import RAM_LIMIT,MODEL_RESERVATION,can_start,memory_status
from .windows_job import enter_private_job,verified_job


def ports_free(ports):
    # Fail closed if OS cannot enumerate connections.
    listeners={c.laddr.port for c in psutil.net_connections(kind='tcp') if c.laddr and c.status==psutil.CONN_LISTEN}
    return not listeners.intersection(ports)


def wait_model(proc):
    deadline=time.monotonic()+30
    with httpx.Client(trust_env=False,follow_redirects=False,timeout=2) as client:
        while time.monotonic()<deadline:
            if proc.poll() is not None: raise RuntimeError('OLLAMA_EXITED')
            # Verify exact PID, local listener and common job membership before use.
            status=memory_status(proc.pid)
            if status['model_listener_verified'] and status['hard_limit_enforced']:
                try:
                    response=client.get('http://127.0.0.1:11435/api/tags')
                    if response.status_code==200:
                        tags=response.json().get('models',[])
                        if any(m.get('name')=='qwen3:4b' for m in tags):
                            return
                        raise RuntimeError('MODEL_NOT_INSTALLED_IN_DEDICATED_DIRECTORY')
                except httpx.HTTPError:
                    pass
            time.sleep(.5)
    raise RuntimeError('DEDICATED_MODEL_NOT_READY')


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--ollama-exe',type=Path,help='Optional exact path, requires existing dedicated qwen3:4b')
    args=parser.parse_args()
    if sys.platform!='win32':
        raise SystemExit('WINDOWS_ONLY')
    if not ports_free({9130,11435} if args.ollama_exe else {9130}):
        raise SystemExit('PORT_IN_USE')
    if args.ollama_exe and (not args.ollama_exe.is_absolute() or not args.ollama_exe.is_file()
                            or args.ollama_exe.name.lower()!='ollama.exe'):
        raise SystemExit('EXPLICIT_OLLAMA_EXE_REQUIRED')
    reservation=MODEL_RESERVATION if args.ollama_exe else 128*1024**2
    if not can_start(psutil.Process().memory_info().rss,reservation,psutil.virtual_memory().available):
        raise SystemExit('HOST_MEMORY_HOLD')
    root=Path(__file__).resolve().parent.parent
    # Installed package may live in site-packages; launcher supplies explicit project directory.
    root=Path(os.environ.get('ALODBE_BUSINESS_ROOT',str(root))).resolve()
    if not (root/'pyproject.toml').is_file(): raise SystemExit('PROJECT_ROOT_REQUIRED')
    var=root/'var';var.mkdir(exist_ok=True)
    name='Local\\ALODBE-Business-'+uuid.uuid4().hex
    handle=enter_private_job(name)  # Never close early: job includes supervisor.
    os.environ['ALODBE_BUSINESS_JOB_NAME']=name
    if not verified_job(): raise SystemExit('JOB_VERIFICATION_FAILED')
    env=os.environ.copy()
    env.update(ALODBE_BUSINESS_TOKEN=secrets.token_urlsafe(32),
               ALODBE_BUSINESS_DB=str(var/'jobs.sqlite3'),ALODBE_BUSINESS_ENABLE_WORKER='0')
    env.pop('ALODBE_BUSINESS_OLLAMA_PID',None)
    model=None
    web=None
    try:
        if args.ollama_exe:
            model_dir=var/'ollama-models';model_dir.mkdir(exist_ok=True)
            model_env=env.copy()
            for key in tuple(model_env):
                if key.startswith('ALODBE_TRENDYOL_') or key=='ALODBE_BUSINESS_TOKEN':
                    model_env.pop(key,None)
            # Dedicated environment, no shared/existing model process.
            model_env.update(OLLAMA_HOST='127.0.0.1:11435',OLLAMA_MODELS=str(model_dir),
                OLLAMA_NUM_PARALLEL='1',OLLAMA_MAX_LOADED_MODELS='1',OLLAMA_NO_CLOUD='1')
            model=subprocess.Popen([str(args.ollama_exe),'serve'],cwd=root,env=model_env)
            wait_model(model)
            env.update(ALODBE_BUSINESS_ENABLE_WORKER='1',ALODBE_BUSINESS_OLLAMA_PID=str(model.pid))
        if not ports_free({9130}): raise RuntimeError('PANEL_PORT_IN_USE')
        print('8 GiB Windows job commit cap verified; local panel only.',flush=True)
        print('http://127.0.0.1:9130',flush=True)
        print('Local access token: '+env['ALODBE_BUSINESS_TOKEN'],flush=True)
        web=subprocess.Popen([sys.executable,'-m','uvicorn','business_ai.panel:app','--host','127.0.0.1',
                   '--port','9130','--workers','1','--no-proxy-headers'],cwd=root,env=env)
        while web.poll() is None:
            if model and model.poll() is not None: raise RuntimeError('DEDICATED_MODEL_EXITED')
            time.sleep(.5)
        if web.returncode: raise RuntimeError('PANEL_EXITED')
    finally:
        # Only child processes created by this supervisor. Remaining descendants are killed
        # automatically when the OS closes its non-inheritable Job handle on process exit.
        for proc in (web,model):
            if proc and proc.poll() is None:
                proc.terminate()
                try: proc.wait(timeout=5)
                except subprocess.TimeoutExpired: proc.kill();proc.wait(timeout=5)
        # Keep handle live; OS releases at exit (kill-on-close).
        assert handle


if __name__=='__main__': main()
