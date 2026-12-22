"""Which networks this PC is on, as Windows knows them (8.44): the phone view answers only on the one the player chose
as home, and only while Windows calls it private.

Windows gives every network it joins an ID of its own (from the router, so another Wi-Fi with the same name or the
same addresses has another ID) and a category: public (a café, a hotel) or private (home or work). Both are asked of
Windows' Network List Manager, and each connection's address is read from its adapter's settings in the registry.
Only reads; nothing is sent."""
import ctypes
import logging
import os
import uuid

log = logging.getLogger("tracker")
CLSID_MANAGER = uuid.UUID("DCB00C01-570F-4A9B-8D69-199FDBA5723B")
IID_MANAGER = uuid.UUID("DCB00000-570F-4A9B-8D69-199FDBA5723B")
CONNECTED = 1                   # NLM_ENUM_NETWORK_CONNECTED
PUBLIC = 0                      # NLM_NETWORK_CATEGORY: 0 public, 1 private, 2 a work domain
# places in each object's method table: 0-2 are IUnknown's, 3-6 IDispatch's, then its own in Windows' order (netlistmgr.h)
RELEASE = 2
MANAGER_NETWORKS = 7            # INetworkListManager.GetNetworks
ENUM_NEXT = 8                   # IEnum...Next (7 is its _NewEnum)
NET_NAME, NET_ID, NET_CONNECTIONS, NET_CATEGORY = 7, 11, 13, 18
CONNECTION_ADAPTER = 12         # INetworkConnection.GetAdapterId
MOST = 32                       # networks, or connections in one, ever looked at
INTERFACES = r"SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\Interfaces"


def _call(obj, place, *args):
    """Call one method of a COM object by its place in its table; the HRESULT."""
    table = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    kinds = [type(a) if not hasattr(a, "_obj") else ctypes.c_void_p for a in args]
    return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *kinds)(table[place])(obj, *args)


def _ok(hr, what):
    if hr < 0:
        raise OSError("%s: 0x%08X" % (what, hr & 0xFFFFFFFF))


def _all(enum):
    """Every object an IEnum... gives, released by the caller."""
    out = []
    while len(out) < MOST:
        item, got = ctypes.c_void_p(), ctypes.c_ulong()
        hr = _call(enum, ENUM_NEXT, ctypes.c_ulong(1), ctypes.byref(item), ctypes.byref(got))
        if hr != 0 or not got.value or not item:
            break
        out.append(item)
    return out


def _guid(obj, place, what):
    raw = (ctypes.c_ubyte * 16)()
    _ok(_call(obj, place, ctypes.byref(raw)), what)
    return str(uuid.UUID(bytes_le=bytes(raw)))


def _addresses(adapter):
    """An adapter's own IPv4 addresses now, set by hand or given by the router."""
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, INTERFACES + "\\{%s}" % adapter) as k:
            def value(name, default):
                try:
                    return winreg.QueryValueEx(k, name)[0]
                except OSError:
                    return default
            got = [value("DhcpIPAddress", "")] if value("EnableDHCP", 0) else list(value("IPAddress", []))
    except OSError:
        return []
    return [a for a in got if isinstance(a, str) and a and a != "0.0.0.0"]


def connected():
    """[{"id", "name", "private", "addresses"}] for each network this PC is on now. Raises OSError if Windows can't say."""
    if os.name != "nt":
        raise OSError("only Windows can say")
    ole, aut = ctypes.OleDLL("ole32"), ctypes.WinDLL("oleaut32")
    aut.SysFreeString.argtypes = [ctypes.c_void_p]
    try:
        ole.CoInitializeEx(None, 0)
        started = True
    except OSError:      # this thread already uses COM the other way: that does as well
        started = False
    held = []
    try:
        clsid, iid = (ctypes.c_ubyte * 16)(*CLSID_MANAGER.bytes_le), (ctypes.c_ubyte * 16)(*IID_MANAGER.bytes_le)
        manager = ctypes.c_void_p()
        ole.CoCreateInstance(ctypes.byref(clsid), None, 23, ctypes.byref(iid), ctypes.byref(manager))
        held.append(manager)
        enum = ctypes.c_void_p()
        _ok(_call(manager, MANAGER_NETWORKS, ctypes.c_long(CONNECTED), ctypes.byref(enum)), "GetNetworks")
        held.append(enum)
        out = []
        nets = _all(enum)
        held += nets
        for net in nets:
            text, category, conns = ctypes.c_void_p(), ctypes.c_long(), ctypes.c_void_p()
            _ok(_call(net, NET_NAME, ctypes.byref(text)), "GetName")
            name = ctypes.wstring_at(text) if text else ""
            aut.SysFreeString(text)
            _ok(_call(net, NET_CATEGORY, ctypes.byref(category)), "GetCategory")
            _ok(_call(net, NET_CONNECTIONS, ctypes.byref(conns)), "GetNetworkConnections")
            held.append(conns)
            links = _all(conns)
            held += links
            found = []
            for link in links:
                found += [a for a in _addresses(_guid(link, CONNECTION_ADAPTER, "GetAdapterId")) if a not in found]
            out.append({"id": _guid(net, NET_ID, "GetNetworkId"), "name": name, "private": category.value != PUBLIC, "addresses": found})
        return out
    finally:
        for obj in reversed(held):
            if obj:
                _call(obj, RELEASE)
        if started:
            ole.CoUninitialize()
