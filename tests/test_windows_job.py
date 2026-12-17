import os
import subprocess
import sys

import pytest

from business_ai.windows_job import (configured_limits, verified_job, LIMIT_JOB_MEMORY,
                                     LIMIT_KILL_ON_JOB_CLOSE, RAM_LIMIT)


def test_limit_configuration():
    info=configured_limits()
    assert info.JobMemoryLimit == RAM_LIMIT == 8*1024**3
    assert info.BasicLimitInformation.LimitFlags == LIMIT_JOB_MEMORY|LIMIT_KILL_ON_JOB_CLOSE


def test_absent_job_fails_closed(monkeypatch):
    monkeypatch.delenv('ALODBE_BUSINESS_JOB_NAME',raising=False)
    assert not verified_job()


@pytest.mark.skipif(sys.platform!='win32',reason='Windows kernel integration required')
def test_windows_kernel_cap_and_child_membership():
    # Test in a fresh process; joining a job is permanent until process exit.
    code = """
import os, subprocess, sys, uuid
from business_ai.windows_job import enter_private_job,verified_job
name='Local\\\\ALODBE-Test-'+uuid.uuid4().hex
handle=enter_private_job(name)
os.environ['ALODBE_BUSINESS_JOB_NAME']=name
assert verified_job()
out=subprocess.run([sys.executable,'-c','from business_ai.windows_job import verified_job; assert verified_job()'],check=True)
assert handle
"""
    result=subprocess.run([sys.executable,'-c',code],capture_output=True,text=True,timeout=30)
    assert result.returncode==0,result.stderr
