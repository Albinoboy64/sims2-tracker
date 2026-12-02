"""Build the portable Windows app:  py tools\\build_portable.py

Creates  dist\\Sims 2 Tracker\\  and  dist\\Sims 2 Tracker.zip  containing:

  Sims 2 Tracker.exe   launcher (opens the tracker in its own window)
  app\\                 the tracker
  runtime\\             a private, trimmed copy of this PC's Python (no install needed)
  Read me.txt

Nothing is downloaded: the runtime is copied from the Python already installed
here, and the launcher is compiled with the C# compiler built into Windows.
"""
import json
import os
import shutil
import struct
import subprocess
import sys
import zipfile
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "dist")
if "--out" in sys.argv:   # a clean build somewhere else, e.g. for a GitHub release
    DIST = os.path.abspath(sys.argv[sys.argv.index("--out") + 1])
OUT = os.path.join(DIST, "Sims 2 Tracker")
APP_FILES = ["server.py", "challenges.py", "phone.py", "ccdeps.py", "modchanges.py", "ccsources.py", "modarchive.py", "oldcopies.py", "qr.py", "db.py", "sims2data.py", "dbpf.py", "face3d.py", "cc.py", "safefile.py", "hoodmap.py", "ccscan.py", "discovery.py", "health.py", "xlsx.py", "build_tables.py", "updater.py", "savebackup.py", "hoodversions.py",
             "gamemods.py", "modinstall.py", "bridge.py", "live.py", "TS2Tracker.lua", "ts2gen/__init__.py", "ts2gen/genetics.py", "ts2gen/reference.py", "ts2gen/lxnr.py",
             "ts2gen/faceinfo.py", "ts2gen/rig.py",
             "index.html", "phone.html"]   # careers.json / wants.json are built from the player's own game on first start
CSC = r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"

# Parts of Python the tracker never uses (keeps the download small). The tracker has no
# windows of its own (the page runs in Edge; the folder picker is Windows' own), so the
# Tk toolkit goes too, as do test, packaging, async and debugging modules. (concurrent and multiprocessing
# stay: the 3D faces read the game's files with helper processes the first time; see face3d.Install._build.)
SKIP_DIRS = {"test", "tests", "idlelib", "turtledemo", "ensurepip", "site-packages", "__pycache__", "lib2to3",
             "pydoc_data", "Doc", "Scripts", "include", "libs", "Tools", "demos", "tzdata", "tcl", "tkinter",
             "venv", "unittest", "asyncio", "_pyrepl", "xmlrpc", "wsgiref",
             "curses", "dbm", "zoneinfo", "tomllib", "sysconfigdata"}
SKIP_FILES = {"python_d.exe", "pythonw_d.exe", "NEWS.txt", "_tkinter.pyd", "tcl86t.dll", "tk86t.dll",
              "_asyncio.pyd", "_overlapped.pyd", "_zstd.pyd", "winsound.pyd", "_ctypes_test.pyd",
              # never loaded (checked with a full run of every feature, 2026-12-01)
              "_decimal.pyd", "_zoneinfo.pyd", "_remote_debugging.pyd", "_wmi.pyd", "_uuid.pyd",
              "turtle.py", "pydoc.py", "doctest.py", "_pydecimal.py", "pdb.py", "py.ico", "pyc.ico", "pyd.ico"}
SKIP_PREFIX = ("_test",)   # _testcapi.pyd and friends
SKIP_EXT = {".pdb", ".lib", ".pyc"}


# ---------------------------------------------------------------- icon
def _png(size):
    """A green plumbob on a transparent background, drawn pixel by pixel."""
    rows = []
    cx, half_w, top, bottom = size / 2, size * 0.30, size * 0.04, size * 0.96
    mid = (top + bottom) / 2
    for y in range(size):
        row = bytearray([0])
        for x in range(size):
            py_ = y + 0.5
            px = x + 0.5
            # diamond: |x-cx|/half_w + |y-mid|/half_h <= 1
            half_h = (bottom - top) / 2
            d = abs(px - cx) / half_w + abs(py_ - mid) / half_h
            if d <= 1.0:
                t = (py_ - top) / (bottom - top)            # 0 top .. 1 bottom
                left = px < cx
                base = (140, 233, 154) if t < 0.5 else (47, 158, 68)
                if t >= 0.5:
                    base = (27, 110, 44) if not left else (47, 158, 68)
                elif not left:
                    base = (81, 207, 102)
                edge = d > 1.0 - 2.2 / size * 2
                r, g, b = (20, 80, 32) if edge else base
                a = 255 if d <= 1.0 - 1.0 / size else 180
                row += bytes((r, g, b, a))
            else:
                row += b"\0\0\0\0"
        rows.append(bytes(row))
    raw = b"".join(rows)

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def make_icon(path):
    sizes = [16, 24, 32, 48, 64, 128, 256]
    images = [_png(s) for s in sizes]
    header = struct.pack("<HHH", 0, 1, len(sizes))
    offset = 6 + 16 * len(sizes)
    entries = b""
    for s, img in zip(sizes, images):
        entries += struct.pack("<BBBBHHII", s % 256, s % 256, 0, 0, 1, 32, len(img), offset)
        offset += len(img)
    with open(path, "wb") as f:
        f.write(header + entries + b"".join(images))


# ---------------------------------------------------------------- launcher
LAUNCHER_CS = r'''
using System;
using System.Diagnostics;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

[assembly: System.Reflection.AssemblyTitle("Sims 2 Tracker")]
[assembly: System.Reflection.AssemblyProduct("Sims 2 Tracker")]
[assembly: System.Reflection.AssemblyVersion("@VERSION@")]

static class Program
{
    static string Root = AppDomain.CurrentDomain.BaseDirectory;

    [STAThread]
    static int Main()
    {
        RecoverApp();
        string py = Path.Combine(Root, "runtime", "pythonw.exe");
        string server = Path.Combine(Root, "app", "server.py");
        if (!File.Exists(py) || !File.Exists(server))
        {
            Fail("Some of the tracker's files are missing.\n\nIf you opened it straight from the .zip file, please extract (unzip) the whole " +
                 "\"Sims 2 Tracker\" folder first, then open Sims 2 Tracker.exe from there.");
            return 1;
        }
        string data = Path.Combine(Root, "data");
        try { Directory.CreateDirectory(data); File.WriteAllText(Path.Combine(data, ".write-test"), "ok"); File.Delete(Path.Combine(data, ".write-test")); }
        catch
        {
            Fail("The tracker can't save its data in this folder:\n" + Root + "\n\nMove the Sims 2 Tracker folder somewhere you can write to, " +
                 "such as your Documents or Desktop, and open it from there.");
            return 1;
        }

        string portFile = Path.Combine(data, "port.txt");
        int port = ReadPort(portFile);
        if (port > 0 && Ping(port)) { OpenWindow(port, data); return 0; }   // already running: just show it

        port = FreePort();
        try { File.WriteAllText(portFile, port.ToString()); } catch { }
        string problem = StartServer(py, server, port, data);
        if (problem != null && RollBack(data))
        {
            problem = StartServer(py, server, port, data);
            if (problem == null)
                MessageBox.Show("The new version of the tracker didn't start, so the previous version was put back. " +
                                "Your notes and history are safe.", "Sims 2 Tracker", MessageBoxButtons.OK, MessageBoxIcon.Information);
        }
        if (problem != null) { Fail(problem); return 1; }

        Process win = OpenWindow(port, data);
        if (win != null)
        {
            win.WaitForExit();
            // Edge keeps a lock file in the window's profile while any tracker window is open. If it is
            // still locked, this window handed over to another one, so leave the tracker running.
            Thread.Sleep(1500);
            if (!ProfileInUse(Path.Combine(data, "window"))) Quit(port);
        }
        return 0;
    }

    static string Q(string s) { return "\"" + s + "\""; }

    // Start the tracker and wait until it answers. Returns null, or what went wrong.
    static string StartServer(string py, string server, int port, string data)
    {
        var psi = new ProcessStartInfo(py, Q(server) + " --no-browser --port " + port + " --data " + Q(data) + " --exit-when-idle 300");
        psi.UseShellExecute = false;
        psi.CreateNoWindow = true;
        psi.WorkingDirectory = data;   // not the app folder, so an update can swap that folder
        Process srv;
        try { srv = Process.Start(psi); }
        catch (Exception e) { return "The tracker couldn't start:\n" + e.Message; }
        for (int i = 0; i < 150 && !Ping(port); i++)
        {
            if (srv.HasExited)   // another copy started at the same moment and is already answering: use that one
                return Ping(port) ? null : "The tracker stopped while starting. Details are in:\n" + Path.Combine(data, "tracker.log");
            Thread.Sleep(200);
        }
        if (!Ping(port))
        {
            try { srv.Kill(); } catch { }
            return "The tracker is taking too long to start. Details are in:\n" + Path.Combine(data, "tracker.log");
        }
        return null;
    }

    // An update swaps the app folder for a new one (two renames). If the PC stopped between them,
    // finish the swap, or put the previous folder back.
    static void RecoverApp()
    {
        string app = Path.Combine(Root, "app"), nw = Path.Combine(Root, "app.new"), prev = Path.Combine(Root, "app.previous");
        try
        {
            if (Directory.Exists(app)) return;
            if (Directory.Exists(nw) && File.Exists(Path.Combine(nw, "server.py"))) Directory.Move(nw, app);
            else if (Directory.Exists(prev)) Directory.Move(prev, app);
        }
        catch { }
    }

    // The new version didn't start after an update: put the previous version back.
    static bool RollBack(string data)
    {
        string marker = Path.Combine(data, "update-pending.txt"), app = Path.Combine(Root, "app");
        string prev = Path.Combine(Root, "app.previous"), failed = Path.Combine(Root, "app.failed");
        if (!File.Exists(marker) || !Directory.Exists(prev)) return false;
        try
        {
            if (Directory.Exists(failed)) Directory.Delete(failed, true);
            Directory.Move(app, failed);
            Directory.Move(prev, app);
            File.Delete(marker);
            return true;
        }
        catch { return false; }
    }

    static bool ProfileInUse(string profile)
    {
        string lf = Path.Combine(profile, "lockfile");
        if (!File.Exists(lf)) return false;
        try { using (File.Open(lf, FileMode.Open, FileAccess.ReadWrite, FileShare.None)) { } return false; }
        catch (IOException) { return true; }
        catch { return false; }
    }

    // The tracker's window only shows the tracker, but Edge fills its folder with downloads it never
    // needs here (shopping, wallet and other add-ons, plus caches): hundreds of MB. They're cleared
    // while no tracker window is open, and --disable-component-update stops them coming back.
    static void TrimProfile(string profile)
    {
        if (!Directory.Exists(profile) || ProfileInUse(profile)) return;
        foreach (var d in new[] { "component_crx_cache", "extensions_crx_cache", "ProvenanceData", "ProvenanceDataTensors",
                                  "Edge Entity Extraction", "Edge Wallet", "Edge Shopping", "GPUPersistentCache", "ShaderCache",
                                  "GrShaderCache", "BrowserMetrics", @"Crashpad\reports", @"Default\Cache", @"Default\Code Cache",
                                  @"Default\GPUCache", @"Default\Service Worker\CacheStorage",
                                  // add-on data the tracker's window never uses (about 20 MB)
                                  "Subresource Filter", "EdgeLanguageDetectionModel", "Speech Recognition", "Edge Sidebar" })
        {
            try { string p = Path.Combine(profile, d); if (Directory.Exists(p)) Directory.Delete(p, true); } catch { }
        }
        try { File.Delete(Path.Combine(profile, "BrowserMetrics-spare.pma")); } catch { }
    }

    static void Fail(string msg)
    {
        MessageBox.Show(msg, "Sims 2 Tracker", MessageBoxButtons.OK, MessageBoxIcon.Warning);
    }

    static int ReadPort(string file)
    {
        try { return int.Parse(File.ReadAllText(file).Trim()); } catch { return 0; }
    }

    static int FreePort()
    {
        for (int p = 8722; p < 8800; p++)
        {
            try { var l = new TcpListener(IPAddress.Loopback, p); l.ExclusiveAddressUse = true; l.Start(); l.Stop(); return p; }
            catch { }
        }
        var any = new TcpListener(IPAddress.Loopback, 0); any.Start(); int port = ((IPEndPoint)any.LocalEndpoint).Port; any.Stop();
        return port;
    }

    static bool Ping(int port)
    {
        try
        {
            var req = (HttpWebRequest)WebRequest.Create("http://127.0.0.1:" + port + "/api/ping");
            req.Timeout = 1000; req.Proxy = null;
            using (var resp = (HttpWebResponse)req.GetResponse())
            using (var rd = new StreamReader(resp.GetResponseStream()))
                return rd.ReadToEnd().Contains("sims2-tracker");
        }
        catch { return false; }
    }

    static void Quit(int port)
    {
        try
        {
            var req = (HttpWebRequest)WebRequest.Create("http://127.0.0.1:" + port + "/api/quit");
            req.Method = "POST"; req.ContentType = "application/json"; req.Timeout = 2000; req.Proxy = null;
            byte[] body = Encoding.UTF8.GetBytes("{}");
            req.ContentLength = body.Length;
            using (var s = req.GetRequestStream()) s.Write(body, 0, body.Length);
            req.GetResponse().Close();
        }
        catch { }
    }

    static string FindBrowser(string exe, string[] fallbacks)
    {
        foreach (var hive in new[] { Registry.LocalMachine, Registry.CurrentUser })   // the machine-wide install first
        {
            try
            {
                using (var k = hive.OpenSubKey(@"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\" + exe))
                {
                    var v = k == null ? null : k.GetValue(null) as string;
                    if (!string.IsNullOrEmpty(v) && File.Exists(v.Trim('"'))) return v.Trim('"');
                }
            }
            catch { }
        }
        foreach (var f in fallbacks)
        {
            string p = Environment.ExpandEnvironmentVariables(f);
            if (File.Exists(p)) return p;
        }
        return null;
    }

    // Fit the window to the screen: Windows reports the usable area (minus the taskbar) in the
    // same scaled units the browser uses, so a 1080p laptop at 125% gives about 1536 x 824.
    // Small screens get a maximised window; bigger ones a comfortable size, centred.
    static string WindowSize()
    {
        try
        {
            var wa = Screen.PrimaryScreen.WorkingArea;
            if (wa.Width < 1500 || wa.Height < 940) return " --start-maximized";
            int w = Math.Min(Math.Max((int)(wa.Width * 0.82), 1400), 2200);
            int h = Math.Min(Math.Max((int)(wa.Height * 0.88), 900), 1400);
            return " --window-size=" + w + "," + h + " --window-position=" + (wa.Left + (wa.Width - w) / 2) + "," + (wa.Top + (wa.Height - h) / 2);
        }
        catch { return " --start-maximized"; }
    }

    static Process OpenWindow(int port, string data)
    {
        string url = "http://127.0.0.1:" + port + "/";
        string browser = FindBrowser("msedge.exe", new[] {
                @"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe", @"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe" })
            ?? FindBrowser("chrome.exe", new[] {
                @"%ProgramFiles%\Google\Chrome\Application\chrome.exe", @"%LocalAppData%\Google\Chrome\Application\chrome.exe" });
        if (browser != null)
        {
            string profile = Path.Combine(data, "window");
            TrimProfile(profile);
            string args = "--app=" + url + " --user-data-dir=" + Q(profile) + WindowSize() + " --no-first-run " +
                          "--no-default-browser-check --disable-background-timer-throttling --disable-renderer-backgrounding " +
                          "--disable-features=msEdgeStartupBoost,Translate --disable-sync --disable-component-update";
            try { return Process.Start(new ProcessStartInfo(browser, args) { UseShellExecute = false }); }
            catch { }
        }
        try { Process.Start(new ProcessStartInfo(url) { UseShellExecute = true }); } catch { }
        return null;  // default browser: the tracker closes itself once the page has been closed for a while
    }
}
'''

README = """Sims 2 Tracker
==============

Your Sims 2 neighborhood tracking spreadsheet, but it fills itself in.

HOW TO START
  Double-click "Sims 2 Tracker.exe". The tracker opens in its own window.
  Keep it open while you play. Every time you SAVE in The Sims 2, it updates.

  Nothing needs installing. The tracker only LOOKS at your game. The one
  exception is the "Versions & Backups" screen, which swaps neighborhood
  folders in and out of the game, only when you ask and with the game closed.

WHERE ARE MY SAVES?
  The tracker finds The Sims 2 on this PC by itself, including the Ultimate
  Collection, the Legacy Collection (Steam / EA app), older versions, backups
  and copies on other drives.
  If yours are somewhere unusual, use the game button (top left) and choose
  "Add a Sims 2 folder...".

YOUR DATA
  Your notes, details, custom LTWs, history and Sim pictures are kept in the
  "data" folder inside this folder, with a backup made every day.
  To move the tracker to another PC (or a USB stick), copy this whole folder.

CLOSING
  Just close the tracker window. It stops by itself.

HELP
  Click "? Help" inside the tracker for a full guide.
  If something goes wrong, data\\tracker.log has the details.
"""


# ---------------------------------------------------------------- build
def copy_runtime(dest):
    """A private, trimmed Python: the program and its DLLs as files, and the standard library
    pre-compiled into one zip (like Python's official "embeddable" edition). Smaller on disk
    and quicker to start, since nothing is compiled on the player's PC."""
    import py_compile
    import tempfile
    src = sys.base_prefix
    ver = f"{sys.version_info.major}{sys.version_info.minor}"
    total = 0
    os.makedirs(dest, exist_ok=True)

    def keep(name):
        return name not in SKIP_FILES and os.path.splitext(name)[1] not in SKIP_EXT and not name.startswith(SKIP_PREFIX)

    # 1) the program, its DLLs and compiled modules
    for f in os.listdir(src):
        full = os.path.join(src, f)
        if os.path.isfile(full) and keep(f) and f.lower().endswith((".exe", ".dll", ".txt")):
            shutil.copy2(full, os.path.join(dest, f))
            total += os.path.getsize(full)
    os.makedirs(os.path.join(dest, "DLLs"), exist_ok=True)
    for f in os.listdir(os.path.join(src, "DLLs")):
        if keep(f) and f.lower().endswith((".pyd", ".dll")):
            shutil.copy2(os.path.join(src, "DLLs", f), os.path.join(dest, "DLLs", f))
            total += os.path.getsize(os.path.join(src, "DLLs", f))

    # 2) the standard library, pre-compiled, in python3XX.zip
    lib = os.path.join(src, "Lib")
    zpath = os.path.join(dest, f"python{ver}.zip")
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for dirpath, dirnames, filenames in os.walk(lib):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            for f in filenames:
                if not f.endswith(".py") or not keep(f):
                    continue
                rel = os.path.relpath(os.path.join(dirpath, f), lib)
                pyc = os.path.join(tmp, rel + "c")
                os.makedirs(os.path.dirname(pyc), exist_ok=True)
                py_compile.compile(os.path.join(dirpath, f), cfile=pyc, dfile=rel, doraise=True,
                                   invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)
                z.write(pyc, rel.replace(os.sep, "/") + "c")
    total += os.path.getsize(zpath)
    # A ._pth file makes this Python ignore any other Python setup on the PC (PYTHONPATH, registry...).
    with open(os.path.join(dest, f"python{ver}._pth"), "w", encoding="ascii") as f:
        f.write(f"python{ver}.zip\nDLLs\n..\\app\n")
    return total


def newest_embed():
    """The newest official Windows "embeddable" Python zip in dist/_runtime (python-3.14.10-embed-amd64.zip,
    from python.org), if there is one. Building from it ships that exact Python, whatever is installed here."""
    import glob
    import re
    found = glob.glob(os.path.join(DIST, "_runtime", "python-*-embed-amd64.zip"))
    if not found and "--out" in sys.argv:
        found = glob.glob(os.path.join(ROOT, "dist", "_runtime", "python-*-embed-amd64.zip"))
    ver = lambda p: tuple(int(x) for x in re.findall(r"\d+", os.path.basename(p))[:3])
    return max(found, key=ver) if found else None


def copy_runtime_from_embed(zpath, dest):
    """The runtime from Python's own embeddable zip: its program, DLLs and compiled modules (the ones
    the tracker never uses left out), and its pre-compiled standard library trimmed the same way."""
    import io
    import re
    os.makedirs(os.path.join(dest, "DLLs"), exist_ok=True)
    total = 0

    def keep(name):
        return name not in SKIP_FILES and os.path.splitext(name)[1] not in SKIP_EXT and not name.startswith(SKIP_PREFIX)
    with zipfile.ZipFile(zpath) as src:
        lib_name = next(n for n in src.namelist() if re.fullmatch(r"python3\d+\.zip", n))
        ver = lib_name[6:-4]
        for info in src.infolist():
            base = info.filename
            if "/" in base or base in (lib_name, "python.cat") or base.endswith("._pth") or not keep(base):
                continue
            in_dlls = base.endswith(".pyd") or (base.endswith(".dll") and not base.startswith(("python", "vcruntime")))
            target = os.path.join(dest, "DLLs" if in_dlls else "", base)
            with open(target, "wb") as f:
                f.write(src.read(info))
            total += info.file_size
        with zipfile.ZipFile(io.BytesIO(src.read(lib_name))) as lib, \
                zipfile.ZipFile(os.path.join(dest, lib_name), "w", zipfile.ZIP_DEFLATED, compresslevel=9) as out:
            for info in lib.infolist():
                parts = info.filename.split("/")
                if parts[0] in SKIP_DIRS or any(p in SKIP_DIRS for p in parts[:-1]):
                    continue
                if info.filename.endswith(".pyc") and not keep(parts[-1][:-1]):
                    continue
                out.writestr(info, lib.read(info))
        total += os.path.getsize(os.path.join(dest, lib_name))
    with open(os.path.join(dest, f"python{ver}._pth"), "w", encoding="ascii") as f:
        f.write(f"python{ver}.zip\nDLLs\n..\\app\n")
    return total


TEXT_FILES = (".py", ".html", ".js", ".md", ".json", ".bat", ".txt", ".lua")


def check_sources():
    """Mistakes the tests can miss, found in a second: Python files that don't compile cleanly (a Windows path
    written with single backslashes, like "C:\\new", is a SyntaxWarning, made an error here), and text files with
    tabs, NUL or other control characters in them (a "\\t" in a path that turned into a real tab, say)."""
    import warnings
    bad = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in ("dist", ".git", "__pycache__")]
        for fn in filenames:
            if not fn.endswith(TEXT_FILES):
                continue
            path = os.path.join(dirpath, fn)
            rel = os.path.relpath(path, ROOT)
            with open(path, "rb") as f:
                raw = f.read()
            ctrl = sorted(c for c in set(raw) if c < 32 and c not in (10, 13))
            if ctrl:
                bad.append(f"{rel}: control characters {ctrl}")
            if raw.count(b"\r") != raw.count(b"\r\n"):   # a "\r" in a path ("tools\release.py") that became one
                bad.append(f"{rel}: a carriage return that doesn't end a line")
            if fn.endswith(".py"):
                with warnings.catch_warnings():
                    warnings.simplefilter("error", SyntaxWarning)
                    try:
                        compile(raw, rel, "exec")
                    except (SyntaxError, SyntaxWarning, ValueError) as e:
                        bad.append(f"{rel}: {e}")
    if bad:
        print("\n".join(bad))
        sys.exit("Some source files have mistakes, so nothing was built.")
    print("source files: ok")


def run_tests():
    """Every build runs the tests in tests\\ first; a failing test stops the build. They run in five processes at
    once: the page test's three parts (each mostly waiting on its own invisible Edge window) and the rest in two
    halves, the slowest files dealt out first. No __pycache__ folders are left behind."""
    print("running tests...")
    tests = os.path.join(ROOT, "tests")
    slow = ["test_phone", "test_server", "test_tidy", "test_ccscan", "test_map"]   # a second or more each
    others = sorted(f[:-3] for f in os.listdir(tests) if f.startswith("test_") and f.endswith(".py") and f != "test_page.py")
    others = [m for m in slow if m in others] + [m for m in others if m not in slow]
    groups = [[f"test_page.PageTests.test_part_{k}"] for k in (1, 2, 3)] + [others[0::2], others[1::2]]
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    runs = [subprocess.Popen([sys.executable, "-B", "-m", "unittest", *mods], cwd=tests, env=env, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
            for mods in groups if mods]
    ran, failed = 0, False
    for r in runs:
        out = r.communicate()[0]
        lines = [line for line in out.strip().splitlines() if not line.startswith("Map: couldn't read")]
        ran += sum(int(line.split()[1]) for line in lines if line.startswith("Ran "))
        if r.returncode:
            failed = True
            print("\n".join(lines[-40:]))
    if failed:
        sys.exit("Some tests failed, so nothing was built.")
    print(f"tests: OK - {ran} tests")


def main():
    check_sources()
    if "--skip-tests" not in sys.argv:
        run_tests()
    # The tracker must be closed: its window and database files are locked while it runs.
    port_file = os.path.join(OUT, "data", "port.txt")
    if os.path.exists(port_file):
        import urllib.request
        try:
            with open(port_file) as f:
                port = int(f.read().strip() or 0)
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/status", timeout=2) as r:
                running = json.loads(r.read()).get("data") or ""
            # Another copy of the tracker (e.g. one unzipped into Downloads) may answer on the same port: only
            # this build's own copy has to be closed.
            if os.path.normcase(os.path.dirname(os.path.abspath(running))) == os.path.normcase(os.path.abspath(os.path.join(OUT, "data"))):
                sys.exit("The Sims 2 Tracker app is running. Close it (Settings > Close the tracker), then build again.")
        except (OSError, ValueError):
            pass  # not running
    # A tracker window can outlive the tracker; Edge then holds files in data\window open.
    lock = os.path.join(OUT, "data", "window", "lockfile")
    if os.path.exists(lock):
        try:
            os.remove(lock)   # fails while a tracker window is open
        except OSError:
            sys.exit("A Sims 2 Tracker window is still open. Close it, then build again.")
    # Keep the user's data (notes, history, pictures) when rebuilding over a copy that's been used.
    kept = None
    if os.path.isdir(os.path.join(OUT, "data")):
        kept = os.path.join(DIST, "_kept_data")
        if os.path.exists(kept):
            sys.exit(f"A previous build left {kept} behind. Move it back to {OUT}\\data (or delete it) first.")
        shutil.move(os.path.join(OUT, "data"), kept)
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(os.path.join(OUT, "app"))
    if kept:
        shutil.move(kept, os.path.join(OUT, "data"))
        print("kept the existing data folder")
    for f in APP_FILES:
        os.makedirs(os.path.dirname(os.path.join(OUT, "app", f)), exist_ok=True)   # ts2gen/ is a folder of its own
        shutil.copy2(os.path.join(ROOT, f), os.path.join(OUT, "app", f))
    print("app copied")
    embed = newest_embed()
    if embed:
        size = copy_runtime_from_embed(embed, os.path.join(OUT, "runtime"))
        print(f"runtime from {os.path.basename(embed)} ({size / 1e6:.0f} MB)")
    else:
        size = copy_runtime(os.path.join(OUT, "runtime"))
        print(f"runtime copied from this PC's Python ({size / 1e6:.0f} MB)")

    build = os.path.join(DIST, "_build")
    os.makedirs(build, exist_ok=True)
    icon = os.path.join(build, "plumbob.ico")
    make_icon(icon)
    shutil.copy2(icon, os.path.join(OUT, "app", "plumbob.ico"))
    cs = os.path.join(build, "launcher.cs")
    import re as _re
    with open(os.path.join(ROOT, "server.py"), encoding="utf-8") as f:
        app_version = _re.search(r'^VERSION = "([^"]+)"', f.read(), _re.M).group(1)
    parts = (app_version.split(".") + ["0", "0", "0"])[:4]
    with open(cs, "w", encoding="utf-8") as f:   # the launcher carries the app's version number
        f.write(LAUNCHER_CS.replace("@VERSION@", ".".join(p if p.isdigit() else "0" for p in parts)))
    exe = os.path.join(OUT, "Sims 2 Tracker.exe")
    res = subprocess.run([CSC, "/nologo", "/target:winexe", "/optimize+", f"/win32icon:{icon}", f"/out:{exe}",
                          "/r:System.Windows.Forms.dll", cs], capture_output=True, text=True)
    if res.returncode != 0:
        sys.exit("Launcher build failed:\n" + res.stdout + res.stderr)
    print("launcher built")
    with open(os.path.join(OUT, "Read me.txt"), "w", encoding="utf-8") as f:
        f.write(README)

    zpath = os.path.join(DIST, "Sims 2 Tracker.zip")
    if os.path.exists(zpath):
        os.remove(zpath)
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for dirpath, dirnames, filenames in os.walk(OUT):
            if os.path.normcase(dirpath) == os.path.normcase(OUT):
                dirnames[:] = [d for d in dirnames if d != "data"]  # the zip never carries anyone's data
            for fn in filenames:
                full = os.path.join(dirpath, fn)
                z.write(full, os.path.relpath(full, DIST))
    folder_size = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(OUT) for f in fs)
    shutil.rmtree(build, ignore_errors=True)   # the launcher's source and icon, only needed while building
    print(f"done: {OUT} ({folder_size / 1e6:.0f} MB), zip {os.path.getsize(zpath) / 1e6:.0f} MB")


if __name__ == "__main__":
    main()
