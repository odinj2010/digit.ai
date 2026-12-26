"""Notices music that the computer plays, and finds its beat. Windows only.

The user was promised: this listens only to what the computer plays, never to the microphone,
and only for the beat. Windows hands over the sound that all programs play together, without
Digit's own voice and noises. beat.py turns it into a few numbers right away. No sound is
kept, saved, logged or sent. Keep it that way.

Digit doesn't listen all the time. It first asks Windows whether any program makes sound at all.
It also listens during calls, as the user chose, so the voices of other people can be in that
sound. They are treated the same: only the beat is used, and nothing is kept.
"""
import os
import sys
import threading
import time
from dataclasses import dataclass

import numpy as np

import beat

IS_WINDOWS = sys.platform == "win32"


@dataclass(frozen=True)
class Music:
    """What Digit knows about the music right now. Times are time.perf_counter() values."""
    period: float # Seconds per beat
    beat_at: float # When a beat was, or will be
    sureness: float # 0 to 1: whether there really is a beat
    energy: float # 0 calm to 1 wild
    at: float # When this was worked out


if IS_WINDOWS:
    import ctypes
    from ctypes import POINTER, byref, c_float, c_int, c_int64, c_long, c_ubyte, c_uint32, c_uint64, c_ulong, c_ushort, c_void_p, c_wchar_p

    ole32 = ctypes.OleDLL("ole32")

    class Guid(ctypes.Structure):
        _fields_ = [("a", c_ulong), ("b", c_ushort), ("c", c_ushort), ("d", c_ubyte * 8)]

        def __init__(self, text=None):
            super().__init__()
            if text: ole32.CLSIDFromString(c_wchar_p("{" + text + "}"), byref(self))

    class WaveFormat(ctypes.Structure):
        _pack_ = 1
        _fields_ = [("tag", c_ushort), ("channels", c_ushort), ("rate", c_uint32), ("bytes_per_second", c_uint32),
                    ("block", c_ushort), ("bits", c_ushort), ("extra", c_ushort)]

    class LoopbackParams(ctypes.Structure): # AUDIOCLIENT_ACTIVATION_PARAMS
        _fields_ = [("kind", c_int), ("process", c_ulong), ("mode", c_int)]

    class Blob(ctypes.Structure): # A PROPVARIANT that holds a VT_BLOB
        _fields_ = [("type", c_ushort), ("reserved", c_ushort * 3), ("size", c_ulong), ("data", c_void_p)]

    DEVICE_ENUMERATOR = Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")
    I_DEVICE_ENUMERATOR = Guid("A95664D2-9614-4F35-A746-DE8DB63617E6")
    I_SESSION_MANAGER = Guid("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F")
    I_SESSION_CONTROL = Guid("BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D")
    I_METER = Guid("C02216F6-8C67-4B5B-9D00-D008E73E0064")
    I_AUDIO_CLIENT = Guid("1CB9AD4C-DBFA-4C32-B178-C2F568A703B2")
    I_CAPTURE_CLIENT = Guid("C8ADBD64-E71E-48A0-A4DE-185C395CD317")
    I_UNKNOWN = Guid("00000000-0000-0000-C000-000000000046")
    I_AGILE = Guid("94EA2B94-E9CC-49E0-C0FF-EE64CA8F5B90")
    I_HANDLER = Guid("41D949AB-9862-444A-80F6-C261334DA5EB")
    EVERYTHING = 23 # CLSCTX_ALL
    PLAYING, RECORDING = 0, 1

    class Com:
        """A pointer to a Windows object. call() uses one of its functions by number, and release() lets go of it."""
        def __init__(self, pointer):
            self.pointer = pointer

        def call(self, number, *types_and_values):
            """Each argument is (ctypes type, value). Raises OSError if it fails."""
            kinds = [kind for kind, _ in types_and_values]
            table = ctypes.cast(self.pointer, POINTER(POINTER(c_void_p)))[0]
            function = ctypes.WINFUNCTYPE(c_long, c_void_p, *kinds)(table[number])
            result = function(self.pointer, *(value for _, value in types_and_values))
            if result < 0: raise OSError(f"audio call {number} failed: 0x{result & 0xFFFFFFFF:08X}")
            return result

        def get(self, number, *types_and_values):
            """Like call(), for functions whose last argument receives another object."""
            found = c_void_p()
            self.call(number, *types_and_values, (c_void_p, ctypes.addressof(found)))
            return Com(found.value) if found.value else None

        def number(self, number, kind):
            value = kind()
            self.call(number, (c_void_p, ctypes.addressof(value)))
            return value.value

        def ask(self, interface):
            return self.get(0, (c_void_p, ctypes.addressof(interface)))

        def release(self):
            if self.pointer:
                table = ctypes.cast(self.pointer, POINTER(POINTER(c_void_p)))[0]
                ctypes.WINFUNCTYPE(c_ulong, c_void_p)(table[2])(self.pointer)
                self.pointer = None

        def __enter__(self): return self
        def __exit__(self, *_): self.release()

    def sessions(direction):
        """Yields (process, meter) for each program that plays or records on a device in use. Digit is left out."""
        found = c_void_p()
        ole32.CoCreateInstance(byref(DEVICE_ENUMERATOR), None, EVERYTHING, byref(I_DEVICE_ENUMERATOR), byref(found))
        with Com(found.value) as enumerator, enumerator.get(3, (c_int, direction), (c_ulong, 1)) as devices:
            for i in range(devices.number(3, c_uint32)):
                with (devices.get(4, (c_uint32, i)) as device,
                      device.get(3, (c_void_p, ctypes.addressof(I_SESSION_MANAGER)), (c_ulong, EVERYTHING), (c_void_p, None)) as manager,
                      manager.get(5) as programs):
                    for j in range(programs.number(3, c_int)):
                        with programs.get(4, (c_int, j)) as session:
                            if session.number(3, c_int) != 1: continue # Not active
                            with session.ask(I_SESSION_CONTROL) as control:
                                process = control.number(14, c_ulong)
                            if process == os.getpid(): continue
                            with session.ask(I_METER) as meter:
                                yield process, meter.number(3, c_float)

    def is_playing():
        """Whether another program can be heard."""
        return any(level > 0.002 for _, level in sessions(PLAYING))

    def is_recording():
        """Whether another program uses the microphone, as in a call. Asks only that, not for any sound."""
        return any(process for process, _ in sessions(RECORDING))

    class Handler:
        """Windows calls this when the sound is ready. It is a small Windows object, made by hand."""
        def __init__(self):
            self.done = threading.Event()
            call = ctypes.WINFUNCTYPE
            self.functions = (call(c_long, c_void_p, c_void_p, c_void_p)(self.ask), call(c_ulong, c_void_p)(lambda me: 2),
                              call(c_ulong, c_void_p)(lambda me: 1), call(c_long, c_void_p, c_void_p)(self.completed))
            self.table = (c_void_p * 4)(*(ctypes.cast(function, c_void_p).value for function in self.functions))
            self.object = c_void_p(ctypes.addressof(self.table))
            self.pointer = ctypes.addressof(self.object)

        def ask(self, me, interface, answer):
            wanted = ctypes.string_at(interface, 16)
            known = any(wanted == bytes(each) for each in (I_UNKNOWN, I_AGILE, I_HANDLER))
            ctypes.cast(answer, POINTER(c_void_p))[0] = me if known else None
            return 0 if known else -2147467262 # E_NOINTERFACE

        def completed(self, me, operation):
            self.done.set()
            return 0

    class Loopback:
        """The sound of all programs except Digit, as numbers from -1 to 1 at beat.RATE."""
        FORMATS = [(beat.RATE, 1), (beat.RATE * 2, 2), (beat.RATE * 4, 2)]

        def __init__(self):
            self.client = self.capture = None
            errors = []
            for rate, channels in self.FORMATS:
                try:
                    self.open(rate, channels)
                    return
                except OSError as e:
                    errors.append(str(e))
                    self.close()
            raise OSError("; ".join(errors))

        def open(self, rate, channels):
            self.rate, self.channels = rate, channels
            self.left = np.zeros(0, np.float32)
            # Process loopback, "everything except this program and what it started"
            params = LoopbackParams(1, os.getpid(), 1)
            blob = Blob(type=65, size=ctypes.sizeof(params), data=ctypes.addressof(params))
            handler, operation = Handler(), c_void_p()
            ctypes.OleDLL("mmdevapi").ActivateAudioInterfaceAsync(c_wchar_p("VAD\\Process_Loopback"), byref(I_AUDIO_CLIENT), byref(blob),
                                                                  c_void_p(handler.pointer), byref(operation))
            self.handler = handler # Windows may still hold it for a moment
            with Com(operation.value) as operation:
                if not handler.done.wait(5): raise OSError("Windows didn't answer")
                result, client = c_long(), c_void_p()
                operation.call(3, (c_void_p, ctypes.addressof(result)), (c_void_p, ctypes.addressof(client)))
            if result.value < 0 or not client.value: raise OSError(f"no loopback: 0x{result.value & 0xFFFFFFFF:08X}")
            self.client = Com(client.value)
            form = WaveFormat(1, channels, rate, rate * channels * 2, channels * 2, 16, 0)
            flags = 0x00020000 | 0x80000000 | 0x08000000 # Loopback, and let Windows convert it
            self.client.call(3, (c_int, 0), (c_ulong, flags), (c_int64, 10_000_000), (c_int64, 0), (c_void_p, ctypes.addressof(form)), (c_void_p, None))
            self.capture = self.client.get(14, (c_void_p, ctypes.addressof(I_CAPTURE_CLIENT)))
            self.client.call(10)

        def read(self):
            """Everything since the last call."""
            pieces = [self.left]
            while self.capture.number(5, c_uint32):
                data, frames, flags, place, clock = c_void_p(), c_uint32(), c_ulong(), c_uint64(), c_uint64()
                self.capture.call(3, *((c_void_p, ctypes.addressof(each)) for each in (data, frames, flags, place, clock)))
                count = frames.value * self.channels
                if flags.value & 2 or not data.value: # Silence
                    pieces.append(np.zeros(count, np.float32))
                else:
                    pieces.append(np.frombuffer(ctypes.string_at(data.value, count * 2), np.int16).astype(np.float32) / 32768)
                self.capture.call(4, (c_uint32, frames.value))
            sound = np.concatenate(pieces)
            size = self.channels * (self.rate // beat.RATE)
            whole = len(sound) // size * size
            self.left = sound[whole:].copy()
            return sound[:whole].reshape(-1, size).mean(axis=1)

        def close(self):
            if self.client and self.capture:
                try: self.client.call(11)
                except OSError: pass # The device is gone
            for each in (self.capture, self.client):
                if each: each.release()
            self.client = self.capture = None


class Listener(threading.Thread):
    LOOK = 1.5 # Seconds between two questions whether something plays
    READ = 0.01 # Windows keeps only about 30 ms of this sound, whatever buffer it is asked for, so read often
    STEP = 0.1 # Seconds between two times that the beat finder gets what was read
    QUIET_ENDS = 4 # Seconds of silence after which Digit stops listening
    RETRY = 60 # Seconds after an error

    def __init__(self):
        super().__init__(daemon=True, name="music-sense")
        self.resting = False # Set this while Digit sleeps, for example
        self.music = None # Music, or None without a beat
        self.listens = False
        self.ending = threading.Event()
        self.told = set()

    def stop(self):
        self.ending.set()
        if self.is_alive(): self.join(2)

    def run(self):
        if IS_WINDOWS: ole32.CoInitializeEx(None, 0)
        while not self.ending.wait(self.LOOK):
            try:
                if not self.resting and is_playing(): self.listen()
            except Exception as e:
                if str(e) not in self.told: # Once is enough
                    self.told.add(str(e))
                    print(f"Music Sense Error: {type(e).__name__}: {e}")
                self.ending.wait(self.RETRY)
            finally:
                self.music, self.listens = None, False

    def listen(self):
        """Finds the beat until it is quiet or Digit has something else to do."""
        sound, finder = Loopback(), beat.BeatFinder()
        try:
            self.listens = True
            heard_at = fed_at = time.perf_counter()
            pieces = []
            while not self.ending.wait(self.READ) and not self.resting:
                pieces.append(sound.read())
                now = time.perf_counter()
                if now - fed_at < self.STEP: continue
                piece = np.concatenate(pieces)
                missing = round((now - fed_at) * beat.RATE) - len(piece)
                if missing > 0.04 * beat.RATE: # The computer was busy and some was lost. The beat must not move because of that
                    piece = np.concatenate([np.zeros(missing, np.float32), piece])
                pieces, fed_at = [], now
                if len(piece) and float(np.abs(piece).max()) > 0.001: heard_at = now
                if now - heard_at > self.QUIET_ENDS: return
                if finder.feed(piece, now) and finder.period:
                    self.music = Music(finder.period, finder.beat_at, finder.sureness, finder.energy, now)
        finally:
            sound.close()
