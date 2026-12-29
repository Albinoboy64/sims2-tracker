"""Build the portable Windows app:  py tools\\build_portable.py

Creates  dist\\Sims 2 Tracker\\  and  dist\\Sims 2 Tracker.zip  containing:

  Sims 2 Tracker.exe   launcher (opens the tracker in its own window)
  app\\                 the tracker
  runtime\\             a private, trimmed copy of this PC's Python (no install needed)
  Read me.txt

Nothing is downloaded: the runtime is copied from the Python already installed
here, and the launcher is compiled with the C# compiler built into Windows.
"""
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time
import zipfile
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "dist")
if "--out" in sys.argv:   # a clean build somewhere else, e.g. for a GitHub release
    DIST = os.path.abspath(sys.argv[sys.argv.index("--out") + 1])
OUT = os.path.join(DIST, "Sims 2 Tracker")
APP_FILES = ["LICENSE", "server.py", "pictures.py", "challenges.py", "phone.py", "ccdeps.py", "modchanges.py", "loadorder.py", "ccsources.py", "modarchive.py", "oldcopies.py", "rotimport.py", "rounds.py", "qr.py", "db.py", "sims2data.py", "dbpf.py", "face3d.py", "clothessets.py", "cc.py", "safefile.py", "hoodmap.py", "ccscan.py", "discovery.py", "health.py", "healthline.py", "knownmods.py", "xlsx.py", "build_tables.py", "updater.py", "savebackup.py", "storybook_pdf.py", "hoodversions.py",
             "gamemods.py", "stability.py", "objecterrors.py", "graves.py", "madefiles.py", "notices.py", "ccfolder.py", "gamechanges.py", "helpdetails.py", "report.py", "gamefocus.py", "modinstall.py", "texcore.py", "pkgwrite.py", "texshrink.py", "gamegate.py", "playcheck.py", "halves.py", "bridge.py", "live.py", "TS2Tracker.lua", "ts2gen/__init__.py", "ts2gen/genetics.py", "ts2gen/reference.py", "ts2gen/lxnr.py",
             "ts2gen/faceinfo.py", "ts2gen/rig.py",
             "index.html", "phone.html", "pagefiles.py", "homenet.py", "movedsaves.py", "firststart.py", "winwords.py", "signing.py", "sims2pack.py", "dataopen.py", "uiprefs.py", "upkeep.py"]   # careers.json / wants.json are built from the player's own game on first start
# (8.31) the page's parts, which index.html includes (pagefiles.py puts them together when the page is served)
APP_FILES += sorted("page/" + n for n in os.listdir(os.path.join(ROOT, "page")) if n.endswith((".css", ".js")))
# (7.83) Studio goes in too, switched on: everything in studio/ the player's copy uses (its code, page, models and
# their licences), not its tests, research notes, test-build scripts or developer notes.
STUDIO_SKIP_DIRS = {"tests", "research", "__pycache__"}
STUDIO_SKIP_FILES = {"STAGE_LEDGER.md", "README.md", "bench.js"}   # (bench.js: measuring only)
STUDIO_ON = "studio/switched-on.txt"   # studio_server.ON_FILE: switches Studio on in the released copy


def ignored_files(where="studio"):
    """Files under `where` that git ignores (measuring-only models, logs, half downloads), as paths like APP_FILES's.
    They never go in a release, so the zip matches the commit (audit Part 9). Empty when git can't say."""
    try:
        r = subprocess.run(["git", "ls-files", "-z", "--others", "--ignored", "--exclude-standard", "--", where],
                           cwd=ROOT, capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return set()
    return {n for n in r.stdout.decode("utf-8", "replace").split("\0") if n} if r.returncode == 0 else set()


def studio_files():
    """The studio files a released copy carries, as paths like APP_FILES's (none if the folder isn't here)."""
    out, top, ignored = [], os.path.join(ROOT, "studio"), ignored_files()
    for dirpath, dirnames, filenames in os.walk(top):
        dirnames[:] = sorted(d for d in dirnames if d not in STUDIO_SKIP_DIRS)
        for fn in sorted(filenames):
            rel = os.path.relpath(os.path.join(dirpath, fn), ROOT).replace(os.sep, "/")
            if fn not in STUDIO_SKIP_FILES and not fn.endswith(".pyc") and rel != STUDIO_ON and rel not in ignored:
                out.append(rel)
    return out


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
              "tcl90.dll", "tcl9tk90.dll", "libtommath.dll", "zlib1.dll",   # Tcl/Tk 9 and the two only it loads (Python 3.15)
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

static class Program
{
    static string Root = AppDomain.CurrentDomain.BaseDirectory;

    // SIMS2TRACKER_NO_WINDOW=1: tests\test_launcher.py runs the launcher without a window or a message box.
    static bool NoWindow = Environment.GetEnvironmentVariable("SIMS2TRACKER_NO_WINDOW") == "1";

    // What /api/ping said: the tracker's version and this run's token (so a launcher only ever closes its own).
    class Running { public string Version; public string Token; }

    // This folder's tracker, as /api/ping names it (server.home_id: SHA-256 of the data folder's full path in
    // lower case, no trailing backslash, first 16 hex digits). Ping only counts the tracker with this home, so a
    // test copy of the tracker (another data folder) that happens to have the port is never opened as ours.
    static string MyHome = HomeId(Path.Combine(Root, "data"));

    // data\launcher.log: what the launcher did when something went wrong, so a "won't open" can be worked out
    // from the player's folder (audit S8). Past 256 KB it becomes launcher.old.log and a new one starts.
    static string LogFile = Path.Combine(Root, "data", "launcher.log");

    static void Log(string msg)
    {
        try
        {
            var fi = new FileInfo(LogFile);
            if (fi.Exists && fi.Length > (256 << 10))
            {
                string old = Path.Combine(Root, "data", "launcher.old.log");
                File.Copy(LogFile, old, true);
                File.Delete(LogFile);
            }
            File.AppendAllText(LogFile, DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss") + "  " + msg + "\r\n", Encoding.UTF8);
        }
        catch { }
    }

    static string HomeId(string data)
    {
        using (var sha = System.Security.Cryptography.SHA256.Create())
        {
            byte[] h = sha.ComputeHash(Encoding.UTF8.GetBytes(Path.GetFullPath(data).TrimEnd('\\', '/').ToLowerInvariant()));
            return BitConverter.ToString(h, 0, 8).Replace("-", "").ToLowerInvariant();
        }
    }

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
        string portFile = Path.Combine(data, "port.txt"), profile = Path.Combine(data, "window");
        int port = 0;
        Process srv = null, win = null;
        string token = null;

        // One launcher at a time chooses the port, starts the tracker and rolls back (a double-click starts one tracker).
        using (var one = new Mutex(false, @"Local\Sims2Tracker:" + FolderHash()))
        {
            bool mine;
            try { mine = one.WaitOne(TimeSpan.FromSeconds(60)); } catch (AbandonedMutexException) { mine = true; }
            try
            {
                port = ReadPort(portFile);
                Running up = port > 0 ? Ping(port) : null;
                if (up != null && (Older(up.Version, AppVersion()) || File.Exists(Path.Combine(data, "update-pending.txt"))))
                {
                    // the tracker that was just updated is still closing: give it a moment, so the new one starts
                    for (int i = 0; i < 30 && up != null; i++) { Thread.Sleep(500); up = Ping(port); }
                    for (int i = 0; i < 20 && up == null && ProfileInUse(profile); i++) Thread.Sleep(500);
                }
                if (up != null || !mine)
                {
                    // already running (or another launcher is still starting it): just show it
                    if (up == null) port = ReadPort(portFile);
                    bool shown = OpenWindow(port, data, up == null) != null;
                    if (up == null)
                    {
                        // the other launcher's tracker is still starting: wait for it, then tell the starting page
                        // (opening it here wrote a fresh starting-port.js, without the other launcher's "ready")
                        for (int i = 0; i < 150 && Ping(port) == null; i++) Thread.Sleep(200);
                        if (shown) MarkReady(data, port); else OpenWindow(port, data, false);
                    }
                    return 0;
                }
                port = FreePort();
                try { File.WriteAllText(portFile, port.ToString()); } catch (Exception e) { Log("Couldn't write port.txt: " + e.Message); }
                win = OpenWindow(port, data, true);   // at once, on the "Starting Sims 2 Tracker..." page
                string problem = Start(py, server, ref port, data, out srv, out token, true);
                if (problem != null)
                {
                    if (win != null) try { if (!win.HasExited) win.CloseMainWindow(); } catch (Exception e) { Log("Couldn't close the window: " + e.Message); }
                    Fail(problem);
                    return 1;
                }
                MarkReady(data, port);   // the starting page moves on to the tracker
            }
            finally { if (mine) one.ReleaseMutex(); }
            if (win == null)
            {
                OpenWindow(port, data, false);   // no Edge or Chrome: the default browser, which closes the tracker by
                return 0;                        // itself once the page has been closed for a while
            }

            // Wait while a tracker window is open: Edge may hand the window to one already open (its process then ends
            // at once), so the window counts as open while its profile is locked. If the tracker closes because an
            // update was installed, start the new version in its place; the page reloads by itself.
            Thread.Sleep(3000);
            while (true)
            {
                bool open = (win != null && !win.HasExited) || ProfileInUse(profile);
                if (!open)
                {
                    Thread.Sleep(1500);   // Edge lets go of its lock file a moment after the last window closes
                    if (!ProfileInUse(profile)) break;
                }
                if (srv != null && srv.HasExited)
                {
                    if (!File.Exists(Path.Combine(data, "update-pending.txt")))
                    {
                        // closed from the page (exit code 0), or it stopped by itself (audit LN6)
                        int code = 0;
                        try { code = srv.ExitCode; } catch { }
                        if (code != 0)
                            Fail("The tracker stopped unexpectedly (exit code " + code + "). Details are in:\n" +
                                 Path.Combine(data, "tracker.log") + "\n\nOpen Sims 2 Tracker again to restart it.");
                        return 0;
                    }
                    bool got;
                    try { got = one.WaitOne(TimeSpan.FromSeconds(60)); } catch (AbandonedMutexException) { got = true; }
                    try
                    {
                        for (int i = 0; i < 20 && Ping(port) != null; i++) Thread.Sleep(250);
                        string problem = Start(py, server, ref port, data, out srv, out token, false);
                        if (problem != null) { Fail(problem); return 1; }
                    }
                    finally { if (got) one.ReleaseMutex(); }
                }
                Thread.Sleep(1000);
            }
        }
        Quit(port, token);
        return 0;
    }

    // Start the tracker; if a new version won't start after an update, put the previous one back (only when no
    // tracker answers) and start that. A port held by another program isn't the new version's fault: never a
    // rollback, but another port (when the window can follow it: canMove) or one more try. Returns null, or what
    // went wrong.
    static string Start(string py, string server, ref int port, string data, out Process srv, out string token, bool canMove)
    {
        bool busy;
        dataDamaged = inGameFolder = false;
        string problem = StartServer(py, server, port, data, out srv, out token, out busy);
        if (problem != null && busy)
        {
            Log("Port " + port + " is in use by another program; " + (canMove ? "trying another port" : "trying again"));
            if (canMove) port = FreePort(); else Thread.Sleep(3000);
            problem = StartServer(py, server, port, data, out srv, out token, out busy);
            if (problem != null && busy)
                return "Another program is using the tracker's port (" + port + "). Close it or restart the PC, then open Sims 2 Tracker again.";
            return problem;
        }
        if (problem != null) Log(problem.Replace("\n", " "));
        // damaged data is the same for the previous version, so it's never put back for that (audit of 8.47, item 18);
        // nor for a tracker kept inside a game folder (1330)
        if (problem != null && !dataDamaged && !inGameFolder && Ping(port) == null && RollBack(data))
            problem = StartServer(py, server, port, data, out srv, out token, out busy);
        return problem;
    }

    static string FolderHash()
    {
        using (var sha = System.Security.Cryptography.SHA1.Create())
        {
            byte[] h = sha.ComputeHash(Encoding.UTF8.GetBytes(Path.GetFullPath(Root).TrimEnd('\\').ToLowerInvariant()));
            return BitConverter.ToString(h, 0, 8).Replace("-", "");
        }
    }

    // The version in app\server.py (the one that starts next).
    static string AppVersion()
    {
        try
        {
            var m = System.Text.RegularExpressions.Regex.Match(File.ReadAllText(Path.Combine(Root, "app", "server.py")),
                                                               "^VERSION = \"([^\"]+)\"", System.Text.RegularExpressions.RegexOptions.Multiline);
            return m.Success ? m.Groups[1].Value : null;
        }
        catch { return null; }
    }

    static bool Older(string a, string b)
    {
        try { return a != null && b != null && new Version(a) < new Version(b); } catch { return false; }
    }

    static string Q(string s) { return "\"" + s + "\""; }

    static bool dataDamaged;   // the tracker said its data can't be opened and no daily copy can be used
    static bool inGameFolder;   // the tracker said its folder is inside the game's own (server.GAME_FOLDER_EXIT)

    // Start the tracker and wait until it answers. Returns null, or what went wrong.
    static string StartServer(string py, string server, int port, string data, out Process srv, out string token, out bool busy)
    {
        token = null;
        busy = false;
        // --launcher 2: this launcher starts the new version by itself after an update
        var psi = new ProcessStartInfo(py, Q(server) + " --no-browser --port " + port + " --data " + Q(data) + " --exit-when-idle 300 --launcher 2");
        psi.UseShellExecute = false;
        psi.CreateNoWindow = true;
        psi.WorkingDirectory = data;   // not the app folder, so an update can swap that folder
        try { srv = Process.Start(psi); }
        catch (Exception e) { srv = null; return "The tracker couldn't start:\n" + e.Message; }
        Running up = null;
        for (int i = 0; i < 150 && (up = Ping(port)) == null; i++)
        {
            if (srv.HasExited)
            {
                up = Ping(port);   // another copy started at the same moment and is already answering: use that one
                try { busy = up == null && srv.ExitCode == 3; dataDamaged = up == null && srv.ExitCode == 4; inGameFolder = up == null && srv.ExitCode == 5; Log("The tracker stopped while starting (exit code " + srv.ExitCode + ")"); }
                catch (Exception e) { Log("The tracker stopped while starting: " + e.Message); }   // 3 = server.PORT_BUSY_EXIT
                srv = null;   // 4 = dataopen.DAMAGED_EXIT
                if (dataDamaged) return "The tracker's data (tracker.db) is damaged and there's no daily copy to use instead. Your game and saves aren't affected, and nothing was deleted.\n\nTo start afresh, rename this file and open Sims 2 Tracker again:\n" + Path.Combine(data, "tracker.db");
                if (inGameFolder) return "The tracker can't be kept inside one of the game's own folders. Move the whole Sims 2 Tracker folder somewhere else, such as C:\\Sims 2 Tracker, and open it again.\n\nNothing in your game was changed.";
                if (up == null) return "The tracker stopped while starting. Details are in:\n" + Path.Combine(data, "tracker.log");
                break;
            }
            Thread.Sleep(200);
        }
        if (up == null)
        {
            try { srv.Kill(); } catch (Exception e) { Log("Couldn't stop the tracker that took too long: " + e.Message); }
            srv = null;
            return "The tracker is taking too long to start. Details are in:\n" + Path.Combine(data, "tracker.log");
        }
        token = up.Token;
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
            Log("The app folder is missing (an update was cut short)");
            if (Directory.Exists(nw) && File.Exists(Path.Combine(nw, "server.py"))) { Directory.Move(nw, app); Log("Finished the update: app.new is now app"); }
            else if (Directory.Exists(prev)) { Directory.Move(prev, app); Log("Put the previous version back: app.previous is now app"); }
            else Log("Neither app.new nor app.previous is there");
        }
        catch (Exception e) { Log("Couldn't put the app folder back: " + e.Message); }
    }

    // The new version didn't start after an update: put the previous version back. The page says so once
    // (data\rolled-back.txt holds the version that didn't start).
    static bool RollBack(string data)
    {
        string marker = Path.Combine(data, "update-pending.txt"), app = Path.Combine(Root, "app");
        string prev = Path.Combine(Root, "app.previous"), failed = Path.Combine(Root, "app.failed");
        if (!File.Exists(marker) || !Directory.Exists(prev)) return false;
        try
        {
            string version = "";
            try { version = File.ReadAllText(marker).Trim(); } catch (Exception e) { Log("Couldn't read update-pending.txt: " + e.Message); }
            Log("Version " + version + " didn't start: putting the previous version back");
            if (Directory.Exists(failed)) { Directory.Delete(failed, true); Log("Removed the old app.failed"); }
            Directory.Move(app, failed);
            Log("Moved app to app.failed");
            Directory.Move(prev, app);
            Log("Moved app.previous to app");
            File.Delete(marker);
            try { File.WriteAllText(Path.Combine(data, "rolled-back.txt"), version); } catch (Exception e) { Log("Couldn't write rolled-back.txt: " + e.Message); }
            Log("Rolled back");
            return true;
        }
        catch (Exception e) { Log("The rollback stopped part way: " + e.Message); return false; }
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
        if (!Directory.Exists(profile) || ProfileInUse(profile) || FolderSize(profile, 300L << 20) < (300L << 20)) return;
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

    // A folder's size, counting no further than `enough` (so a big profile isn't walked to the end).
    static long FolderSize(string dir, long enough)
    {
        long total = 0;
        try
        {
            foreach (var f in new DirectoryInfo(dir).EnumerateFiles("*", SearchOption.AllDirectories))
            {
                try { total += f.Length; } catch { }
                if (total >= enough) break;
            }
        }
        catch { }
        return total;
    }

    static void Fail(string msg)
    {
        Log("Told the player: " + msg.Replace("\n", " "));
        if (NoWindow) return;
        MessageBox.Show(msg, "Sims 2 Tracker", MessageBoxButtons.OK, MessageBoxIcon.Warning);
    }

    static int ReadPort(string file)
    {
        try { return int.Parse(File.ReadAllText(file).Trim()); } catch { return 0; }
    }

    static int FreePort()
    {
        int first = 8722, n;   // SIMS2TRACKER_FIRST_PORT: hand tests of a built copy keep clear of the owner's tracker
        if (int.TryParse(Environment.GetEnvironmentVariable("SIMS2TRACKER_FIRST_PORT"), out n) && n > 1024 && n < 65000) first = n;
        for (int p = first; p < first + 78; p++)
        {
            try { var l = new TcpListener(IPAddress.Loopback, p); l.ExclusiveAddressUse = true; l.Start(); l.Stop(); return p; }
            catch { }
        }
        var any = new TcpListener(IPAddress.Loopback, 0); any.Start(); int port = ((IPEndPoint)any.LocalEndpoint).Port; any.Stop();
        return port;
    }

    static Running Ping(int port)
    {
        try
        {
            var req = (HttpWebRequest)WebRequest.Create("http://127.0.0.1:" + port + "/api/ping");
            req.Timeout = 1000; req.Proxy = null;
            using (var resp = (HttpWebResponse)req.GetResponse())
            using (var rd = new StreamReader(resp.GetResponseStream()))
            {
                string text = rd.ReadToEnd();
                if (!text.Contains("sims2-tracker")) return null;
                // Another copy of the tracker (another data folder) counts as not running here, and so does anything
                // that doesn't say whose it is (audit of 8.47, item 11: only trackers from before 6.89 don't).
                var home = System.Text.RegularExpressions.Regex.Match(text, "\"home\":\\s*\"([0-9a-f]+)\"");
                if (!home.Success || home.Groups[1].Value != MyHome) return null;
                var v = System.Text.RegularExpressions.Regex.Match(text, "\"version\":\"([^\"]*)\"");
                var t = System.Text.RegularExpressions.Regex.Match(text, "\"instance\":\"([0-9a-f]+)\"");
                return new Running { Version = v.Success ? v.Groups[1].Value : null, Token = t.Success ? t.Groups[1].Value : null };
            }
        }
        catch { return null; }
    }

    // Close the tracker this launcher started: only with its token, so it can never close a newer one.
    static void Quit(int port, string token)
    {
        if (token == null) return;
        try
        {
            var req = (HttpWebRequest)WebRequest.Create("http://127.0.0.1:" + port + "/api/quit");
            req.Method = "POST"; req.ContentType = "application/json"; req.Timeout = 2000; req.Proxy = null;
            byte[] body = Encoding.UTF8.GetBytes("{\"instance\":\"" + token + "\",\"from\":\"launcher\"}");
            req.ContentLength = body.Length;
            using (var s = req.GetRequestStream()) s.Write(body, 0, body.Length);
            req.GetResponse().Close();
        }
        catch (Exception e) { Log("Couldn't close the tracker on port " + port + ": " + e.Message); }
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

    // A small page in the data folder that shows "Starting Sims 2 Tracker..." and moves on to the tracker as soon as
    // it's ready, so a window appears at once. It re-reads starting-port.js every moment: the address, and "ready",
    // which the launcher adds once its tracker answers (MarkReady). Edge 158 and later won't let a page on disk read
    // the tracker's answer (its Cross-Origin-Resource-Policy header), so the page can't find out by asking it
    // (it still tries, for older browsers); the window used to wait on "Starting..." for ever (2026-12-03).
    static string StartingPage(string data, int port)
    {
        string page = Path.Combine(data, "starting.html");
        try
        {
            WriteWhole(Path.Combine(data, "starting-port.js"), "window.TRACKER_PORT=" + port + ";");
            WriteWhole(page, STARTING_HTML);
            return new Uri(page).AbsoluteUri;
        }
        catch (Exception e) { Log("Couldn't write the starting page: " + e.Message); return null; }
    }

    // The starting page re-reads starting-port.js every moment: write a new copy beside it and swap it in, so the
    // page never reads half a file (audit LN3).
    static void WriteWhole(string path, string text)
    {
        string tmp = path + ".tmp";
        File.WriteAllText(tmp, text, Encoding.UTF8);
        for (int i = 0; ; i++)
        {
            try
            {
                if (File.Exists(path)) File.Replace(tmp, path, null);
                else File.Move(tmp, path);
                return;
            }
            catch (IOException)
            {
                // the browser has it open this moment: try again shortly, and in the end write it in place as before
                if (i < 10) { Thread.Sleep(50); continue; }
                File.WriteAllText(path, text, Encoding.UTF8);
                try { File.Delete(tmp); } catch { }
                return;
            }
        }
    }

    static void MarkReady(string data, int port)
    {
        try { WriteWhole(Path.Combine(data, "starting-port.js"), "window.TRACKER_PORT=" + port + ";window.TRACKER_READY=1;"); }
        catch (Exception e) { Log("Couldn't tell the starting page the tracker is ready: " + e.Message); }
    }

    const string STARTING_HTML = @"<!DOCTYPE html><html lang=""en-GB""><head><meta charset=""utf-8""><title>Sims 2 Tracker</title>
<style>html{color-scheme:light dark}body{font:16px 'Segoe UI Variable Text','Segoe UI',system-ui,sans-serif;display:grid;place-items:center;
height:100vh;margin:0;background:Canvas;color:CanvasText}p{margin:.4em;text-align:center}.hint{opacity:.7;font-size:14px}
.dot{display:inline-block;width:10px;height:10px;border-radius:50%;background:#3a9d5d;margin-right:8px;animation:p 1.2s infinite}
@keyframes p{50%{opacity:.3}}@media (prefers-reduced-motion:reduce){.dot{animation:none}}</style></head>
<body><div><p><span class=""dot""></span>Starting Sims 2 Tracker&hellip;</p><p class=""hint"" id=""hint""></p></div>
<script>
var t0 = Date.now();
function wait() {
  if (Date.now() - t0 > 60000) document.getElementById('hint').textContent =
    'This is taking longer than usual. If nothing happens, close this window and open Sims 2 Tracker again.';
  setTimeout(next, 400);
}
function next() {
  var s = document.createElement('script');
  s.src = 'starting-port.js?' + Date.now();
    s.onload = s.onerror = function () {
    s.remove();
    if (!window.TRACKER_PORT) { wait(); return; }
    var url = 'http://127.0.0.1:' + window.TRACKER_PORT + '/';
    if (window.TRACKER_READY) { location.replace(url); return; }
    fetch(url + 'api/ping', {mode: 'no-cors', cache: 'no-store'}).then(function () { location.replace(url); }, wait);
  };
  document.head.appendChild(s);
}
next();
</script></body></html>";

    static Process OpenWindow(int port, string data, bool starting)
    {
        if (NoWindow) return null;
        string url = "http://127.0.0.1:" + port + "/";
        string browser = FindBrowser("msedge.exe", new[] {
                @"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe", @"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe" })
            ?? FindBrowser("chrome.exe", new[] {
                @"%ProgramFiles%\Google\Chrome\Application\chrome.exe", @"%LocalAppData%\Google\Chrome\Application\chrome.exe" });
        if (starting)
        {
            if (browser == null) return null;   // the default browser is opened once the tracker answers
            url = StartingPage(data, port) ?? url;
        }
        if (browser != null)
        {
            string profile = Path.Combine(data, "window");
            TrimProfile(profile);
            string args = "--app=" + url + " --user-data-dir=" + Q(profile) + WindowSize() + " --no-first-run " +
                          "--no-default-browser-check --disable-background-timer-throttling --disable-renderer-backgrounding " +
                          "--disable-features=msEdgeStartupBoost,Translate --disable-sync --disable-component-update";
            try { return Process.Start(new ProcessStartInfo(browser, args) { UseShellExecute = false }); }
            catch (Exception e) { Log("Couldn't open " + browser + ": " + e.Message); }
        }
        try { Process.Start(new ProcessStartInfo(url) { UseShellExecute = true }); }
        catch (Exception e) { Log("Couldn't open the default browser: " + e.Message); }
        return null;  // default browser: the tracker closes itself once the page has been closed for a while
    }
}
'''

# (audit of 8.47, item 59) The launcher is built only when its own source changes, and kept in tools\\launcher: it used
# to carry the version number, so every release and every update brought a new unsigned program Windows had never seen.
LAUNCHER_KEPT = os.path.join(ROOT, "tools", "launcher", "Sims 2 Tracker.exe")
LAUNCHER_SOURCE = os.path.join(ROOT, "tools", "launcher", "source.txt")   # SHA-256 of the source the kept one was built from


def launcher_source():
    """What the kept launcher must have been built from: its code and the drawing of its icon."""
    import inspect
    return hashlib.sha256("\n".join([LAUNCHER_CS, inspect.getsource(_png), inspect.getsource(make_icon)]).encode("utf-8")).hexdigest()


def compile_launcher(exe, icon):
    cs = os.path.join(os.path.dirname(icon), "launcher.cs")
    with open(cs, "w", encoding="utf-8") as f:
        f.write(LAUNCHER_CS)
    res = subprocess.run([CSC, "/nologo", "/target:winexe", "/optimize+", f"/win32icon:{icon}", f"/out:{exe}",
                          "/r:System.Windows.Forms.dll", cs], capture_output=True, text=True)
    if res.returncode != 0:
        sys.exit("Launcher build failed:\n" + res.stdout + res.stderr)


def renew_launcher():
    """py tools\\build_portable.py --launcher: builds the kept launcher again after its source changed (then commit it)."""
    import tempfile
    with tempfile.TemporaryDirectory(prefix="s2t-launcher-") as tmp:
        icon = os.path.join(tmp, "plumbob.ico")
        make_icon(icon)
        os.makedirs(os.path.dirname(LAUNCHER_KEPT), exist_ok=True)
        compile_launcher(LAUNCHER_KEPT, icon)
    with open(LAUNCHER_SOURCE, "w", encoding="utf-8", newline="\n") as f:
        f.write(launcher_source() + "\n")
    print(f"launcher built: {LAUNCHER_KEPT}. Commit it with the change to its source.")


def kept_launcher():
    """The kept launcher's path; stops the build when it isn't from the source as it is now."""
    try:
        with open(LAUNCHER_SOURCE, encoding="utf-8") as f:
            same = f.read().strip() == launcher_source()
    except OSError:
        same = False
    if not same or not os.path.isfile(LAUNCHER_KEPT):
        sys.exit("The launcher's source changed: run py tools\\build_portable.py --launcher and commit tools\\launcher.")
    return LAUNCHER_KEPT


README = """Sims 2 Tracker
==============

Your Sims 2 neighbourhood tracking spreadsheet, but it fills itself in.

WHERE TO KEEP IT
  Any folder that OneDrive doesn't look after, such as C:\\Sims 2 Tracker.
  Windows often puts the Desktop and Documents inside OneDrive.

HOW TO START
  Double-click "Sims 2 Tracker.exe". The tracker opens in its own window.
  Keep it open while you play. Every time you SAVE in The Sims 2, it updates.

  Nothing needs installing. The tracker only LOOKS at your game, unless you
  ask it to change something: swapping neighbourhood folders, looking after
  your Downloads folder, installing TS2 Extender, or adding things you made in
  Studio. Each happens only when you click, with the game closed.

WHERE ARE MY SAVES?
  The tracker finds The Sims 2 on this PC by itself, including the Ultimate
  Collection, the Legacy Collection (Steam / EA app), older versions, backups
  and copies on other drives.
  If yours are somewhere unusual, open the neighbourhood switcher (top left) and choose
  "Add a game folder…".

YOUR DATA
  Your notes, details, history and Sim pictures are kept in the
  "data" folder inside this folder, with a backup made every day.
  To move the tracker to another PC (or a USB stick), copy this whole folder.

CLOSING
  Just close the tracker window. It stops by itself.

HELP
  Click the ? button (Help and tours) inside the tracker for a full guide.
  If something goes wrong, data\\tracker.log has the details.
  The project's page: https://github.com/Albinoboy64/sims2-tracker

REMOVING IT
  Close the tracker and delete this folder (your notes and pictures are in it),
  and any shortcuts to it on your desktop or Start menu.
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


def check_imports(files):
    """(audit of 8.47, item 53) Stops the build if anything the copy imports isn't in it: a module of the tracker's
    own, or a part of Python its trimmed runtime can't import (asked of that runtime itself)."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import shipped_imports
    missing, wanted = shipped_imports.check(files)
    missing += [f"the download's Python can't import {what}: {why}"
                for what, why in shipped_imports.runtime_missing(os.path.join(OUT, "runtime", "python.exe"), wanted)]
    if missing:
        sys.exit("The built copy can't import everything it uses:\n  " + "\n  ".join(missing)
                 + "\nAdd a missing file to APP_FILES, or take a part of Python out of SKIP_DIRS or SKIP_FILES.")
    print(f"imports checked: every module is in the copy, and its Python has all {len({m for m, _ in wanted})} parts it needs")


TEXT_FILES = (".py", ".html", ".js", ".md", ".json", ".bat", ".txt", ".lua")


def odd_characters(raw):
    """What a text file's bytes hold that no text should: [words], usually none. (test_docs asks it of the .md files too, for a push of only those: 1013.)"""
    bad = []
    ctrl = sorted(c for c in set(raw) if c < 32 and c not in (10, 13))
    if ctrl:
        bad.append(f"control characters {ctrl}")
    if raw.count(b"\r") != raw.count(b"\r\n"):   # a "\r" in a path ("tools\release.py") that became one
        bad.append("a carriage return that doesn't end a line")
    return bad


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
            bad += [f"{rel}: {what}" for what in odd_characters(raw)]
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


# Test groups take about 80 s each alone (15 Dec 2026). A group still running after SLOW_AFTER seconds is reported as
# slow, not failed: on a busy PC that is load, not a fault (owner, 15 Dec, "Heavy run lock.md"). TEST_LIMIT is only
# the guard against a run that is truly stuck, far above the normal time.
SLOW_AFTER = 300
TEST_LIMIT = 1800
RETRIED = []   # groups that stalled once and passed when tried again (the release report lists them)
# Each test file's time at the last build on this PC (release tooling (g)); a file that suddenly takes much longer is
# named, not failed.
TIMES_FILE = os.path.join(DIST, "test-times.json")


def compare_times(now, path=None):
    """Lines naming test files that took more than twice as long as at the last build and at least 20 s more; the
    new times are then kept for next time. Nothing is said on the first build."""
    path = path or TIMES_FILE
    try:
        with open(path, encoding="utf-8") as f:
            before = json.load(f)
    except (OSError, ValueError):
        before = {}
    out = [f"Slower than last build: {m} took {t:.0f} s (was {before[m]:.0f} s)."
           for m, t in sorted(now.items()) if isinstance(before.get(m), (int, float)) and t > 2 * before[m] and t - before[m] >= 20]
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(now, f, indent=0, sort_keys=True)
    except OSError:
        pass
    return out


def _kill_tree(proc):
    """Stop a test process and everything it started (Edge windows, servers), then wait for it."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
    proc.kill()
    try:
        proc.wait(10)
    except subprocess.TimeoutExpired:
        pass


PAGE_PARTS = 4   # (test_page.PageTests.PARTS)


def last_times(path=None):
    """{test file: seconds} from the last build on this PC (compare_times keeps them), or {} on a first build."""
    try:
        with open(path or TIMES_FILE, encoding="utf-8") as f:
            got = json.load(f)
    except (OSError, ValueError):
        return {}
    return {m: t for m, t in got.items() if isinstance(m, str) and isinstance(t, (int, float)) and t >= 0} \
        if isinstance(got, dict) else {}


def deal_tests(others, took, measured, groups=8, shuffle=None):
    """(faster builds, 16 Dec 2026) The test groups: the page test's parts each start a group of their own (each mostly
    waits on its invisible Edge window), then every other test file, slowest first, joins whichever group has least
    so far. A file's time is the last build's on this PC where there is one, else `took`, else half a second, so the
    groups stay even as files get slower without anyone editing the table."""
    def cost(m):
        return measured.get(m, took.get(m, 0.5))
    page = cost("test_page") / PAGE_PARTS if "test_page" in measured else 25.0
    out = [[f"test_page.PageTests.test_part_{k}"] for k in range(1, PAGE_PARTS + 1)] + [[] for _ in range(groups - PAGE_PARTS)]
    load = [page] * PAGE_PARTS + [0.0] * (groups - PAGE_PARTS)
    order = sorted(others, key=lambda m: (-cost(m), m))
    if shuffle:   # (the shuffled run: other neighbours in each group too)
        import random
        random.Random(shuffle).shuffle(order)
    for m in order:
        i = min(range(groups), key=lambda k: (load[k], k))
        out[i].append(m)
        load[i] += cost(m)
    return out


# (audit of 8.47, item 55) {why: how many} tests the last run skipped. The build used to say "OK" whatever was skipped, so
# all the page checks could be missing without a word. release.py stops on any reason not named here.
SKIPPED = {}
SKIPS_ALLOWED = ("set S2T_SIMS2PACK_SAMPLES", "set S2T_HAIR_MAKER", "needs TS2_REAL_BIRTH=1")   # (tried by hand, with real files the repo can't hold)
LUA_TESTS = ["test_live", "test_probe"]


def skip_allowed(why):
    return why.startswith(SKIPS_ALLOWED)


def lua_tests(env):
    """The bridge's Lua checks need lupa, which may be in another of this PC's Pythons: runs them there. A line saying
    so, or None when no Python has it. A failure stops the build."""
    for ver in ("3.15", "3.14", "3.13"):
        try:
            if subprocess.run(["py", f"-{ver}", "-c", "from lupa import lua51"], capture_output=True, timeout=60).returncode:
                continue
        except (OSError, subprocess.SubprocessError):
            return None
        r = subprocess.run(["py", f"-{ver}", "-B", "-m", "unittest", *LUA_TESTS], cwd=os.path.join(ROOT, "tests"), env=env,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
        if r.returncode:
            sys.exit(f"The Lua checks failed (Python {ver}), so nothing was built.\n{r.stderr[-4000:]}")
        return f"Lua checks: OK with Python {ver}, which has lupa"
    return None


def run_tests():
    """Every build runs the tests in tests\\ first; a failing test stops the build. They run in eight processes at
    once (deal_tests): the page test's four parts each start a group, and every other file, slowest first, joins the
    group with least so far, by the last build's times on this PC. A test that reads the PC's real game folders
    fails its group (tools/testgroup.py). S2T_SHUFFLE=<seed> is the shuffled run. No __pycache__ folders are left
    behind. (16 Dec 2026: 138 s before these changes and two slow tests fixed, 56 s after.)"""
    print("running tests...")
    tests = os.path.join(ROOT, "tests")
    others = sorted(f[:-3] for f in os.listdir(tests) if f.startswith("test_") and f.endswith(".py") and f != "test_page.py")
    # Seconds each file took in a full build (16 Dec 2026, eight groups at once), used only where this PC has no last
    # build's times (dist/test-times.json, as in a fresh clone). A file not listed counts as half a second.
    took = {"test_reader_fuzz": 35.4, "test_studio_page": 34.2, "test_studio": 24.5, "test_coverings": 16.5,
            "test_phone": 15.0, "test_texshrink": 12.6, "test_savedsim": 11.8, "test_safer": 8.8,
            "test_storybook_pdf": 7.9, "test_server": 6.8, "test_recovery": 5.8, "test_writer_prints": 5.5,
            "test_gate_server": 5.4, "test_tidy": 5.3, "test_modinstall": 2.7, "test_genetics": 2.4,
            "test_modchanges": 2.3, "test_ccsources": 2.2, "test_notices": 2.1, "test_bigfaces": 2.0,
            "test_sims2pack": 1.9, "test_release": 1.6, "test_ccscan": 1.5, "test_ccwriter": 1.5,
            "test_versions": 1.3, "test_halves": 1.2, "test_routes": 1.2, "test_measured": 1.1,
            "test_modarchive": 1.1, "test_past": 1.0, "test_stability": 1.0, "test_bigcc": 0.8, "test_map": 0.8,
            "test_a11y_check": 0.7, "test_gamemusic": 0.7, "test_lots": 0.7, "test_rotimport": 0.7,
            "test_games": 0.6, "test_likeness": 0.6, "test_share": 0.6, "test_updater": 0.6, "test_backups": 0.5,
            "test_cc_deep": 0.5, "test_fixer": 0.5, "test_photoshape": 0.5, "test_updatecheck": 0.5,
            "test_helpdetails": 0.4, "test_knownfixes": 0.4, "test_steam": 0.4, "test_building": 0.3,
            "test_dbpf": 0.3, "test_partial": 0.3, "test_report": 0.3, "test_challenges": 0.2,
            "test_customgames": 0.2, "test_discovery": 0.2, "test_face3d": 0.2, "test_gamechanges": 0.2,
            "test_health": 0.2, "test_heavylock": 0.2, "test_live": 0.2, "test_lotthings": 0.2, "test_online": 0.2,
            "test_pictures": 0.2, "test_roomsizes": 0.2, "test_rotation": 0.2, "test_timemods": 0.2,
            "test_anysave": 0.1, "test_build_tables": 0.1, "test_cc": 0.1, "test_ccdeps": 0.1, "test_furniture": 0.1,
            "test_gamegate": 0.1, "test_gamemods": 0.1, "test_goals": 0.1, "test_healthline": 0.1,
            "test_history": 0.1, "test_lots_above": 0.1, "test_madefiles": 0.1, "test_makeup": 0.1,
            "test_paint": 0.1, "test_photomatch": 0.1, "test_quiet": 0.1, "test_recolour": 0.1, "test_safety": 0.1,
            "test_skins": 0.1, "test_texcore": 0.1, "test_unplayed": 0.1, "test_visits": 0.1,
            "test_accessories": 0.1, "test_docs": 0.1, "test_export": 0.1, "test_gamefocus": 0.1,
            "test_hairstyles": 0.1, "test_loadorder": 0.1, "test_moredata": 0.1, "test_onlineonly": 0.1,
            "test_osm_outline": 0.1, "test_pets": 0.1, "test_playcheck": 0.1, "test_probe": 0.1, "test_qr": 0.1,
            "test_robust": 0.1, "test_roomscan": 0.1, "test_saveparts": 0.1, "test_savereader": 0.1,
            "test_shared_reads": 0.1, "test_words": 0.1}
    groups = deal_tests(others, took, last_times(), shuffle=os.environ.get("S2T_SHUFFLE"))
    import realgame   # (the real save folders and installs: no test may change them, or read them unasked)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8",   # matches the decoding below
               S2T_REAL_FOLDERS=os.pathsep.join(realgame.real_game_folders()))
    # A stuck test mustn't hold the build (and a release) for ever (audit X2): every group has TEST_LIMIT seconds
    # (S2T_TEST_LIMIT changes it). Shortly before that, a group prints where each of its threads is; at the limit it's
    # stopped with everything it started (the page test's invisible Edge windows too) and tried once more on its own
    # after the others (release tooling (c)); a second stall, or any real failure, fails the build. A group that only
    # takes longer than SLOW_AFTER is named at the end as slow, and doesn't fail the build.
    limit = float(os.environ.get("S2T_TEST_LIMIT") or TEST_LIMIT)
    runner = os.path.join(ROOT, "tools", "testgroup.py")
    # Each group writes to a file of its own, not a pipe (end plan, 13 Dec): the groups are waited for one at a time,
    # and a pipe nobody was reading yet held only a few KB on Windows, so a group that logged a lot stopped dead on a
    # write until the groups before it had finished. That was the "hung with almost no CPU" stall of 12-13 Dec.
    import tempfile

    # (Phase 7) Each group has a temp folder of its own, emptied when it ends. Tests that didn't tidy up had left
    # 10,570 folders (3 GB) in the PC's temp folder by 20 Dec; what a group leaves is named after the run.
    leftovers = []

    def start(mods):
        f = tempfile.TemporaryFile("w+", encoding="utf-8", errors="replace")
        times = tempfile.NamedTemporaryFile(suffix=".json", delete=False)
        times.close()
        own = tempfile.mkdtemp(prefix="s2t-group-")
        return mods, f, times.name, subprocess.Popen([sys.executable, "-B", runner, str(limit - 10), times.name, *mods],
                                                     cwd=tests, env=dict(env, TEMP=own, TMP=own), stdout=f,
                                                     stderr=subprocess.STDOUT), own

    def finish(run, began):
        """(output, return code, timed out, seconds, {file: seconds}) for a started group, waiting up to the limit."""
        mods, f, times, r, own = run
        stalled = False
        try:
            r.wait(timeout=max(1.0, began + limit - time.monotonic()))
        except subprocess.TimeoutExpired:
            _kill_tree(r)
            r.wait()
            stalled = True
        took_s = time.monotonic() - began
        f.seek(0)
        out = f.read()
        f.close()
        try:
            with open(times, encoding="utf-8") as tf:
                got = json.load(tf)
        except (OSError, ValueError):
            got = {}
        try:
            os.remove(times)
        except OSError:
            pass
        try:
            left = sorted(os.listdir(own))
        except OSError:
            left = []
        if left:
            leftovers.append((mods, left))
        shutil.rmtree(own, ignore_errors=True)
        lines = [line for line in out.strip().splitlines() if not line.startswith("Map: couldn't read")]
        return lines, (r.returncode or 1) if stalled else r.returncode, stalled, took_s, got

    def show(lines):
        enc = sys.stdout.encoding or "utf-8"   # a console in an older code page can't print every character
        print("\n".join(lines[-80:]).encode(enc, "backslashreplace").decode(enc))

    runs = [start(mods) for mods in groups if mods]
    ran, failed, began, slow, stalls, times = 0, False, time.monotonic(), [], [], {}
    SKIPPED.clear()

    def note_skips(lines):
        for line in lines:
            m = re.match(r"Skipped (\d+): (.*)$", line)
            if m:
                SKIPPED[m.group(2)] = SKIPPED.get(m.group(2), 0) + int(m.group(1))
    for run in runs:
        lines, code, stalled, took_s, got = finish(run, began)
        if stalled:   # (c) a likely stall: tried once more on its own after the rest, not failed straight away
            stalls.append((run[0], lines))
            continue
        if took_s > SLOW_AFTER:
            slow.append((run[0], took_s))
        note_skips(lines)
        ran += sum(int(line.split()[1]) for line in lines if line.startswith("Ran "))
        for m, t in got.items():
            times[m] = round(times.get(m, 0) + t, 1)
        if code:
            failed = True
            show(lines)
    for mods, first in stalls:
        print(f"Stalled: {', '.join(mods[:3])}{' and others' if len(mods) > 3 else ''} didn't finish in {limit:.0f} s "
              "(where its threads were is below). Trying it once more on its own.")
        show([line for line in first if not line.startswith(("Ran ", "OK"))][-40:])
        again = time.monotonic()
        lines, code, stalled, took_s, got = finish(start(mods), again)
        note_skips(lines)
        ran += sum(int(line.split()[1]) for line in lines if line.startswith("Ran "))
        for m, t in got.items():
            times[m] = round(times.get(m, 0) + t, 1)
        if code:
            failed = True
            show(lines + ([f"Stopped after {limit:.0f} seconds again: these tests didn't finish ({', '.join(mods)})."] if stalled else []))
        else:
            RETRIED.append(f"{', '.join(mods[:3])}{' and others' if len(mods) > 3 else ''} stalled once and passed on its "
                           f"second try ({took_s:.0f} s)")
    for mods, took_s in slow:
        print(f"Slow: {', '.join(mods[:3])}{' and others' if len(mods) > 3 else ''} finished after {took_s:.0f} s "
              f"(about 80 s alone; the PC was probably busy).")
    for mods, left in leftovers:
        print(f"Left in the temp folder: {len(left)} by {', '.join(mods[:3])}{' and others' if len(mods) > 3 else ''} "
              f"({', '.join(left[:3])}{' and more' if len(left) > 3 else ''}); removed.")
    lua = [w for w in SKIPPED if w.startswith("lupa isn't installed")]
    if lua and not failed:   # the Lua checks, with another Python on this PC that has lupa
        said = lua_tests(env)
        if said:
            print(said)
            for w in lua:
                del SKIPPED[w]
    if failed:
        sys.exit("Some tests failed, so nothing was built.")
    for line in RETRIED:
        print("Retried: " + line)
    for line in compare_times(times):
        print(line)
    for why, n in sorted(SKIPPED.items()):
        print(f"Skipped: {n} - {why}" + ("" if skip_allowed(why) else "  (a push or a release stops on this)"))
    print(f"tests: OK - {ran} tests, {sum(SKIPPED.values())} skipped")


PYTHON = (3, 15)   # (audit of 8.47, item 58) the Python the download carries: another one is a decision, not an accident


def skipped_wrongly():
    """What the last run skipped that isn't on the short list, as "how many - why". (318) A build with any still makes the app,
    for trying, but says so at its end and isn't noted as passed, so neither a push to main nor a release can follow it."""
    return [f"{n} - {why}" for why, n in sorted(SKIPPED.items()) if not skip_allowed(why)]


def use_hooks():
    """(item 61; 317: every build, not only a release) tools\\hooks\\pre-push in this clone: a push to main needs a build that passed."""
    git = lambda *a: subprocess.run(["git", "config", "--local", *a], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    try:
        if git("core.hooksPath") != "tools/hooks":
            git("core.hooksPath", "tools/hooks")
    except OSError:
        pass   # (no git here)


def tree_built(skip=False):
    """(item 61) dist\\last-good.json: the commit's tree this build passed for, which tools\\hooks\\pre-push asks before a
    push to main. Nothing is kept for a build with uncommitted changes or without its tests."""
    def git(*a):
        r = subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
        return r.stdout.strip() if r.returncode == 0 else None
    path = os.path.join(ROOT, "dist", "last-good.json")
    if skip or skipped_wrongly() or git("status", "--porcelain") != "":
        return None
    tree = git("rev-parse", "HEAD^{tree}")
    if tree:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"tree": tree, "built": time.strftime("%Y-%m-%d %H:%M")}, f)
    return tree


def main():
    if not newest_embed() and sys.version_info[:2] != PYTHON:
        sys.exit(f"The download carries Python {PYTHON[0]}.{PYTHON[1]}, and this is {sys.version.split()[0]}. Build with "
                 f"py -{PYTHON[0]}.{PYTHON[1]}, or change PYTHON (and updater.NEW_PYTHON) on purpose.")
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
    studio = studio_files()
    for f in APP_FILES + studio:
        os.makedirs(os.path.dirname(os.path.join(OUT, "app", f)), exist_ok=True)   # ts2gen/ and studio/ are folders of their own
        shutil.copy2(os.path.join(ROOT, f), os.path.join(OUT, "app", f))
    if studio:
        with open(os.path.join(OUT, "app", STUDIO_ON), "w", encoding="utf-8") as f:
            f.write("Studio is switched on in this copy of Sims 2 Tracker.\n")
    print("app copied" + (f" with Studio ({len(studio)} files)" if studio else ""))
    embed = newest_embed()
    if embed:
        size = copy_runtime_from_embed(embed, os.path.join(OUT, "runtime"))
        print(f"runtime from {os.path.basename(embed)} ({size / 1e6:.0f} MB)")
    else:
        size = copy_runtime(os.path.join(OUT, "runtime"))
        print(f"runtime copied from this PC's Python ({size / 1e6:.0f} MB)")
    check_imports(APP_FILES + studio)

    build = os.path.join(DIST, "_build")
    os.makedirs(build, exist_ok=True)
    icon = os.path.join(build, "plumbob.ico")
    make_icon(icon)
    shutil.copy2(icon, os.path.join(OUT, "app", "plumbob.ico"))
    with open(os.path.join(ROOT, "server.py"), encoding="utf-8") as f:
        app_version = re.search(r'^VERSION = "([^"]+)"', f.read(), re.M).group(1)
    shutil.copyfile(kept_launcher(), os.path.join(OUT, "Sims 2 Tracker.exe"))
    shutil.copy2(os.path.join(ROOT, "LICENSE"), os.path.join(OUT, "Licence.txt"))
    print("launcher copied")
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
    # (phase 5 step 8) the file list beside it: each program file's SHA-256 and place in the zip, released as its own
    # asset so an update downloads only the files that changed
    sys.path.insert(0, ROOT)
    import updater
    lpath = os.path.join(DIST, updater.LIST_NAME)
    with open(lpath, "w", encoding="utf-8") as f:
        json.dump(updater.file_list(zpath, app_version), f, indent=0)
    folder_size = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(OUT) for f in fs)
    shutil.rmtree(build, ignore_errors=True)   # the icon's working copy
    tree_built("--skip-tests" in sys.argv)
    print(f"done: {OUT} ({folder_size / 1e6:.0f} MB), zip {os.path.getsize(zpath) / 1e6:.0f} MB")
    if skipped_wrongly():
        print("Not everything was tested, so this build is only for trying here, not for pushing or releasing:\n  " + "\n  ".join(skipped_wrongly()))


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import heavylock
    if "--launcher" in sys.argv:
        renew_launcher()
    else:
        use_hooks()
        with heavylock.heavy_run("full build", "BUILD"):   # one heavy run at a time across the PC's projects
            if "--tests-only" in sys.argv:   # (item 58) every test with this Python, nothing built: py -3.14 for older copies
                run_tests()
            else:
                main()
