"""Picks the graphics chip that draws the character on a Windows laptop with two."""
import ctypes
import os
import sys

SOFTWARE = 2 # Windows' own slow stand-in for a graphics chip


class _Description(ctypes.Structure):
    """DXGI_ADAPTER_DESC1"""
    _fields_ = [("name", ctypes.c_wchar * 128), ("ids", ctypes.c_uint32 * 4), ("video_memory", ctypes.c_size_t),
                ("system_memory", ctypes.c_size_t), ("shared_memory", ctypes.c_size_t),
                ("luid", ctypes.c_uint32 * 2), ("flags", ctypes.c_uint32)]


def _method(thing, index, *types):
    table = ctypes.cast(thing, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *types)(table[index])


def list_chips():
    """(index, name, video memory in bytes) for each real graphics chip, in Windows' order."""
    factory = ctypes.c_void_p()
    # IID_IDXGIFactory1
    wanted = (ctypes.c_ubyte * 16).from_buffer_copy(bytes.fromhex("78ae0a776ff2ba4da829253c83d1b387"))
    if ctypes.WinDLL("dxgi").CreateDXGIFactory1(wanted, ctypes.byref(factory)) != 0: return []
    chips, index = [], 0
    while True:
        adapter = ctypes.c_void_p()
        if _method(factory, 12, ctypes.c_uint32, ctypes.c_void_p)(factory, index, ctypes.byref(adapter)) != 0: break
        about = _Description()
        if _method(adapter, 10, ctypes.c_void_p)(adapter, ctypes.byref(about)) == 0 and not about.flags & SOFTWARE:
            chips.append((index, about.name, about.video_memory))
        _method(adapter, 2)(adapter) # Release
        index += 1
    _method(factory, 2)(factory)
    return chips


def choose(preference):
    """Has to run before the QApplication exists. "low-power" leaves the stronger chip to the AI model."""
    if sys.platform != "win32" or "QT_D3D_ADAPTER_INDEX" in os.environ: return
    try:
        chips = list_chips()
    except OSError as e:
        print(f"Graphics chips not listed, so Windows picks one: {e}")
        return
    if len(chips) < 2: return
    pick = min if preference == "low-power" else max
    index, name, _ = pick(chips, key=lambda chip: chip[2])
    os.environ["QT_D3D_ADAPTER_INDEX"] = str(index)
    print(f"Drawing with {name}")
