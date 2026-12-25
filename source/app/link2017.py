# game_link_2017.py - talks to the running game (release 312) without any DLL.
# Once every frame the game asks Windows whether its window is minimised (IsIconic). That one pointer in the game's memory is
# led through a few bytes of our own, which run a waiting job and then go on to Windows. So our work is done by
# the game itself, between two frames, and never at the same time as the game's own work.
# Nothing is changed on disk; when the game is closed, everything here is gone.
import ctypes
import struct
import threading
import time
from ctypes import wintypes

TARGET = 'PXStudioRuntimeMMO_debug.exe'
FRAME_POINTER = 0x75040C                      # where the game keeps the address of IsIconic
# Functions of the game
FIND = 0x4DA520                               # find(path) -> actor          (ecx = 0; path, 0, 0, 0)
CREATE = 0x524620                             # create(type, 0, parent, name, 0) -> actor
DELETE = 0x4D96D0                             # delete()                      (ecx = actor)
START = 0x529C40                              # start(1)                      (ecx = actor)
MESSAGE = 0x0C                                # in every actor's table of functions: message(number, data, 0)
CHECK = {FIND: b'\x55\x8b\xec\x81\xec\x0c\x02\x00\x00', CREATE: b'\x55\x8b\xec\x8b\x0d\xa4\x60\x81\x00',
         DELETE: b'\x56\x8b\xf1\x57\x8b\x06\xff\x50\x5c', START: b'\x55\x8b\xec\x8b\x45\x08\x56\x8b\xf1'}
SIGN = b'JorvikEditor2017'                     # the world editor; each of these has its own place in the game
SIGNS = (SIGN, b'JorvikCheats2017', b'JorvikCheatWin17', b'JorvikBuildWin17')
SIZE, SAVED, STUB, JOB, SLOTS, DATA = 0x20000, 0x20, 0x40, 0x100, 0x8000, 0x9000
ACCESS = 0x0400 | 0x0010 | 0x0020 | 0x0008    # query, read, write, memory

k = ctypes.WinDLL('kernel32', use_last_error=True)
k.OpenProcess.restype = k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
k.VirtualAllocEx.restype = ctypes.c_void_p
k.VirtualAllocEx.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD, wintypes.DWORD]
k.ReadProcessMemory.argtypes = k.WriteProcessMemory.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p,
                                                                ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
k.VirtualProtectEx.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD,
                               ctypes.POINTER(wintypes.DWORD)]
k.CloseHandle.argtypes = [wintypes.HANDLE]
k.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]


class ProcessEntry(ctypes.Structure):
    _fields_ = [('size', wintypes.DWORD), ('usage', wintypes.DWORD), ('pid', wintypes.DWORD),
                ('heap', ctypes.c_size_t), ('module', wintypes.DWORD), ('threads', wintypes.DWORD),
                ('parent', wintypes.DWORD), ('priority', wintypes.LONG), ('flags', wintypes.DWORD),
                ('name', wintypes.WCHAR * 260)]


def find_game():
    """Process id of the running game, or 0."""
    snap = k.CreateToolhelp32Snapshot(2, 0)
    entry = ProcessEntry(size=ctypes.sizeof(ProcessEntry))
    try:
        more = k.Process32FirstW(wintypes.HANDLE(snap), ctypes.byref(entry))
        while more:
            if entry.name.casefold() == TARGET.casefold():
                return entry.pid
            more = k.Process32NextW(wintypes.HANDLE(snap), ctypes.byref(entry))
    finally:
        k.CloseHandle(snap)
    return 0


class GameGone(Exception):
    """The game was closed, or it does not answer."""


class Job:
    """A short list of calls to functions of the game. Results go into slots, which you read when it is done."""

    def __init__(self, link):
        self.link, self.code, self.data, self.slots, self.leave = link, b'', b'', 0, []

    def put(self, raw):
        """Data the calls can point to -> its address."""
        at = self.link.base + DATA + len(self.data)
        self.data += raw + b'\0' * (-len(raw) % 4)
        return at

    def text(self, t):
        return self.put(t.encode('latin-1', 'replace') + b'\0')

    def floats(self, *v):
        return self.put(struct.pack('<%df' % len(v), *v))

    def string(self, t):
        """A std::string like the game's own."""
        raw = t.encode('latin-1')
        if len(raw) < 16:
            return self.put(raw.ljust(16, b'\0') + struct.pack('<II', len(raw), 15))
        return self.put(struct.pack('<I12xII', self.put(raw + b'\0'), len(raw), len(raw)))

    def slot(self):
        self.slots += 1
        return ('slot', self.link.base + SLOTS + 4 * (self.slots - 1))

    def call(self, function, *args, this=None, keep=True):
        """Call a function (it takes its own arguments off the stack). An argument can be a slot -> slot with the result."""
        for a in reversed(args):
            self.code += (b'\xff\x35' + struct.pack('<I', a[1]) if isinstance(a, tuple)
                          else b'\x68' + struct.pack('<I', a & 0xFFFFFFFF))
        if isinstance(this, tuple):
            self.code += b'\x8b\x0d' + struct.pack('<I', this[1])
        else:
            self.code += b'\xb9' + struct.pack('<I', this or 0)
        if function is None:                                      # the actor's own message function
            self.code += b'\x8b\x01\xff\x50' + bytes([MESSAGE])
        else:
            self.code += b'\xb8' + struct.pack('<I', function) + b'\xff\xd0'
        if keep:
            out = self.slot()
            self.code += b'\xa3' + struct.pack('<I', out[1])
            return out

    def unless(self, slot, value=0, same=True):
        """End the job here when the slot holds (same) or does not hold (not same) the value."""
        self.code += b'\x81\x3d' + struct.pack('<II', slot[1], value) + (b'\x0f\x84' if same else b'\x0f\x85')
        self.leave.append(len(self.code))
        self.code += b'\0' * 4

    def find(self, path):
        return self.call(FIND, self.text(path), 0, 0, 0)

    def message(self, actor, number, data=0, keep=True):
        """Send a message to an actor (a slot or an address): its own function at slot 0x0C of its table does it."""
        return self.call(None, number, data, 0, this=actor, keep=keep)

    def run(self, wait=5.0):
        """Let the game do it -> the values of all slots."""
        code = bytearray(self.code)
        for at in self.leave:
            struct.pack_into('<i', code, at, len(code) - at - 4)
        code += b'\xc3'
        if len(code) > SLOTS - JOB or len(self.data) > SIZE - DATA or self.slots > (DATA - SLOTS) // 4:
            raise ValueError('This job is too long')
        return self.link.execute(bytes(code), self.data, self.slots, wait)


class Link:
    def __init__(self, pid, sign=None):
        self.sign = sign or SIGN
        self.pid, self.base, self.lock = pid, 0, threading.RLock()
        self.handle = k.OpenProcess(ACCESS | 0x100000, False, pid)
        if not self.handle:
            raise GameGone('Cannot open the game')
        for at, code in CHECK.items():
            if self.read(at, len(code)) != code:
                raise GameGone('This is not the 2017 game (release 312)')
        self.attach()

    def close(self):
        if self.handle:
            k.CloseHandle(self.handle)
            self.handle = None

    def alive(self):
        return bool(self.handle) and k.WaitForSingleObject(self.handle, 0) == 0x102

    def read(self, at, size):
        out, done = ctypes.create_string_buffer(size), ctypes.c_size_t()
        if not k.ReadProcessMemory(self.handle, at, out, size, ctypes.byref(done)) or done.value != size:
            return b''
        return out.raw

    def u32(self, at):
        raw = self.read(at, 4)
        return struct.unpack('<I', raw)[0] if raw else 0

    def floats(self, at, n):
        raw = self.read(at, 4 * n)
        return struct.unpack('<%df' % n, raw) if raw else None

    def write(self, at, raw):
        old, done = wintypes.DWORD(), ctypes.c_size_t()
        k.VirtualProtectEx(self.handle, at, len(raw), 0x40, ctypes.byref(old))
        ok = k.WriteProcessMemory(self.handle, at, raw, len(raw), ctypes.byref(done))
        if old.value:
            k.VirtualProtectEx(self.handle, at, len(raw), old.value, ctypes.byref(old))
        if not ok or done.value != len(raw):
            raise GameGone('The game was closed')

    def attach(self):
        """Find our place in the game, or make it. The editor and the cheat window each have one; they run in turn."""
        k.CreateMutexW.restype = ctypes.c_void_p
        turn = ctypes.c_void_p(k.CreateMutexW(None, False, 'SSO2017GameLink'))
        k.WaitForSingleObject(turn, 5000)
        try:
            first = at = self.u32(FRAME_POINTER)
            if not at:
                raise GameGone('The game is not ready')
            for _ in range(16):
                sign = self.read(at - STUB, 16)
                if sign == self.sign:                        # we were here before: use that place again
                    self.base = at - STUB
                    return
                if sign not in SIGNS:
                    break
                at = self.u32(at - STUB + SAVED)             # the one before it
            self.make(first)
        finally:
            k.ReleaseMutex(turn)
            k.CloseHandle(turn)

    def make(self, now):
        base = k.VirtualAllocEx(self.handle, None, SIZE, 0x3000, 0x40)
        if not base:
            raise GameGone('No memory in the game')
        flag = struct.pack('<I', base + 0x10)
        stub = (b'\x83\x3d' + flag + b'\x01' + b'\x75\x1d'                       # no job waiting: go on
                + b'\xc7\x05' + flag + b'\x02\0\0\0' + b'\x60\x9c'               # busy; save everything
                + b'\xe8' + struct.pack('<i', JOB - (STUB + 9 + 12 + 5))         # the job
                + b'\x9d\x61' + b'\xc7\x05' + flag + b'\0\0\0\0'                 # done
                + b'\xff\x25' + struct.pack('<I', base + SAVED))                 # the next one, in the end IsIconic
        self.write(base, self.sign + b'\0' * 16 + struct.pack('<I', now))
        self.write(base + STUB, stub)
        self.base = base
        self.write(FRAME_POINTER, struct.pack('<I', base + STUB))

    def job(self):
        return Job(self)

    def execute(self, code, data, slots, wait):
        with self.lock:
            flag, until = self.base + 0x10, time.time() + wait
            while self.u32(flag):                             # the job before this one
                if time.time() > until or not self.alive():
                    raise GameGone('The game does not answer')
                time.sleep(0.005)
            self.write(self.base + SLOTS, b'\0' * max(4, 4 * slots))
            if data:
                self.write(self.base + DATA, data)
            self.write(self.base + JOB, code)
            self.write(flag, b'\1\0\0\0')
            while self.u32(flag):
                if not self.alive():
                    raise GameGone('The game was closed')
                if time.time() > until:
                    old, done = b'\0\0\0\0', ctypes.c_size_t()
                    if self.u32(flag) == 1:                   # not begun (the game is loading): take it back
                        k.WriteProcessMemory(self.handle, flag, old, 4, ctypes.byref(done))
                    raise GameGone('The game does not answer')
                time.sleep(0.002)
            raw = self.read(self.base + SLOTS, 4 * slots) if slots else b''
            if len(raw) != 4 * slots:
                raise GameGone('The game was closed')
            return struct.unpack('<%dI' % slots, raw)
