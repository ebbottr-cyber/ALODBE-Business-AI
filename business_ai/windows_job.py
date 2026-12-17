"""A private Windows Job Object: commit limit plus kill-on-last-handle-close.

The supervisor itself joins the job before launching anything. Descendants inherit
membership; no breakaway flags are enabled. Never attaches an existing external process.
"""
import ctypes as C
import os
import sys
from ctypes import wintypes as W

LIMIT_JOB_MEMORY = 0x200
LIMIT_KILL_ON_JOB_CLOSE = 0x2000
EXTENDED_LIMIT_INFORMATION = 9
JOB_QUERY = 0x0004
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
ERROR_ALREADY_EXISTS = 183
RAM_LIMIT = 8*1024**3


class BasicLimits(C.Structure):
    _fields_ = [('PerProcessUserTimeLimit',C.c_int64),('PerJobUserTimeLimit',C.c_int64),
                ('LimitFlags',W.DWORD),('MinimumWorkingSetSize',C.c_size_t),
                ('MaximumWorkingSetSize',C.c_size_t),('ActiveProcessLimit',W.DWORD),
                ('Affinity',C.c_size_t),('PriorityClass',W.DWORD),('SchedulingClass',W.DWORD)]


class IoCounters(C.Structure):
    _fields_ = [(n,C.c_uint64) for n in ('ReadOperationCount','WriteOperationCount','OtherOperationCount',
                'ReadTransferCount','WriteTransferCount','OtherTransferCount')]


class ExtendedLimits(C.Structure):
    _fields_ = [('BasicLimitInformation',BasicLimits),('IoInfo',IoCounters),
                ('ProcessMemoryLimit',C.c_size_t),('JobMemoryLimit',C.c_size_t),
                ('PeakProcessMemoryUsed',C.c_size_t),('PeakJobMemoryUsed',C.c_size_t)]


def _kernel():
    if sys.platform != 'win32':
        raise RuntimeError('Windows Job Object requires Windows')
    k=C.WinDLL('kernel32',use_last_error=True)
    signatures={
        'CreateJobObjectW':([C.c_void_p,W.LPCWSTR],W.HANDLE),
        'OpenJobObjectW':([W.DWORD,W.BOOL,W.LPCWSTR],W.HANDLE),
        'SetInformationJobObject':([W.HANDLE,C.c_int,C.c_void_p,W.DWORD],W.BOOL),
        'QueryInformationJobObject':([W.HANDLE,C.c_int,C.c_void_p,W.DWORD,C.c_void_p],W.BOOL),
        'AssignProcessToJobObject':([W.HANDLE,W.HANDLE],W.BOOL),
        'IsProcessInJob':([W.HANDLE,W.HANDLE,C.POINTER(W.BOOL)],W.BOOL),
        'GetCurrentProcess':([],W.HANDLE),
        'OpenProcess':([W.DWORD,W.BOOL,W.DWORD],W.HANDLE),
        'CloseHandle':([W.HANDLE],W.BOOL),
    }
    for name,(args,result) in signatures.items():
        f=getattr(k,name);f.argtypes=args;f.restype=result
    return k


def configured_limits():
    info=ExtendedLimits()
    info.BasicLimitInformation.LimitFlags=LIMIT_JOB_MEMORY|LIMIT_KILL_ON_JOB_CLOSE
    info.JobMemoryLimit=RAM_LIMIT
    return info


def enter_private_job(name):
    """Return a handle kept open until supervisor exit. Fail before launching children."""
    k=_kernel()
    C.set_last_error(0)
    handle=k.CreateJobObjectW(None,name)
    if not handle: raise C.WinError(C.get_last_error())
    try:
        if C.get_last_error()==ERROR_ALREADY_EXISTS:
            raise RuntimeError('job name collision')
        info=configured_limits()
        if not k.SetInformationJobObject(handle,EXTENDED_LIMIT_INFORMATION,C.byref(info),C.sizeof(info)):
            raise C.WinError(C.get_last_error())
        if not k.AssignProcessToJobObject(handle,k.GetCurrentProcess()):
            raise C.WinError(C.get_last_error())
        return handle
    except BaseException:
        k.CloseHandle(handle)
        raise


def verified_job(model_pid=None):
    """Check configured cap and actual membership; never trust an env flag alone."""
    name=os.environ.get('ALODBE_BUSINESS_JOB_NAME')
    if sys.platform!='win32' or not name:
        return False
    try:
        k=_kernel()
        job=k.OpenJobObjectW(JOB_QUERY,False,name)
        if not job:return False
        proc=None
        try:
            info=ExtendedLimits()
            if not k.QueryInformationJobObject(job,EXTENDED_LIMIT_INFORMATION,C.byref(info),C.sizeof(info),None):
                return False
            flags=info.BasicLimitInformation.LimitFlags
            if flags != (LIMIT_JOB_MEMORY|LIMIT_KILL_ON_JOB_CLOSE) or info.JobMemoryLimit != RAM_LIMIT:
                return False
            member=W.BOOL()
            if not k.IsProcessInJob(k.GetCurrentProcess(),job,C.byref(member)) or not member.value:
                return False
            if model_pid is not None:
                proc=k.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION,False,model_pid)
                if not proc or not k.IsProcessInJob(proc,job,C.byref(member)) or not member.value:
                    return False
            return True
        finally:
            if proc: k.CloseHandle(proc)
            k.CloseHandle(job)
    except (OSError,RuntimeError,ValueError):
        return False
