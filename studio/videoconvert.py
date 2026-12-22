"""Sims 2 Tracker Studio (8.47, OUTSTANDING 37): a video this window can't play, made into one it can.

The window reads H.264 always, and HEVC, VP9 and AV1 only where the PC's graphics card does; and only MP4 files, not MOV, AVI, WMV or MKV.
Windows has a converter of its own (Windows.Media.Transcoding.MediaTranscoder, on every Windows 10 and 11 PC, nothing to download), which
reads whatever Windows' own player can and writes H.264 with AAC sound in an MP4 at the video's own size (up to 1,920 a side). It's asked through Windows
PowerShell, as planread.py asks Windows to read text. Everything stays on the PC, in the tracker's own folder."""
import os
import re
import subprocess
import threading

import discovery

MOST_BYTES = 4_000_000_000     # the largest file taken
KINDS = ("mp4", "mov", "m4v", "avi", "wmv", "mkv", "3gp", "mpg", "mpeg", "ts", "m2ts", "webm")

# (the two paths come in through the environment, so the script itself is always the same text)
SCRIPT = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Media.Transcoding.MediaTranscoder, Windows.Media.Transcoding, ContentType = WindowsRuntime]
$null = [Windows.Media.Transcoding.PrepareTranscodeResult, Windows.Media.Transcoding, ContentType = WindowsRuntime]
$null = [Windows.Media.MediaProperties.MediaEncodingProfile, Windows.Media.MediaProperties, ContentType = WindowsRuntime]
$all = [System.WindowsRuntimeSystemExtensions].GetMethods() | ? { $_.Name -eq 'AsTask' }
$one = ($all | ? { $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
$two = ($all | ? { $_.GetParameters().Count -eq 2 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncActionWithProgress`1' -and $_.GetParameters()[1].ParameterType.Name -eq 'IProgress`1' })[0]
function Await($op, $type) { $t = $one.MakeGenericMethod($type).Invoke($null, @($op)); $t.Wait() | Out-Null; $t.Result }
$from = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($env:S2T_VIDEO_FROM)) ([Windows.Storage.StorageFile])
$folder = Await ([Windows.Storage.StorageFolder, Windows.Storage, ContentType = WindowsRuntime]::GetFolderFromPathAsync((Split-Path $env:S2T_VIDEO_TO))) ([Windows.Storage.StorageFolder])
$to = Await ($folder.CreateFileAsync((Split-Path $env:S2T_VIDEO_TO -Leaf), [Windows.Storage.CreationCollisionOption, Windows.Storage, ContentType = WindowsRuntime]::ReplaceExisting)) ([Windows.Storage.StorageFile])
$size = Await ($from.Properties.GetVideoPropertiesAsync()) ([Windows.Storage.FileProperties.VideoProperties, Windows.Storage, ContentType = WindowsRuntime])
if (-not $size.Width -or -not $size.Height) { 'CANT NoPicture'; exit 0 }
$as = [Windows.Media.MediaProperties.MediaEncodingProfile]::CreateMp4([Windows.Media.MediaProperties.VideoEncodingQuality]::HD1080p)
$k = [Math]::Min(1.0, 1920.0 / [Math]::Max($size.Width, $size.Height))   # (its own size, up to 1,920 a side: even numbers, as H.264 needs)
$as.Video.Width = [uint32](2 * [Math]::Round($size.Width * $k / 2)); $as.Video.Height = [uint32](2 * [Math]::Round($size.Height * $k / 2))
$prep = Await ([Windows.Media.Transcoding.MediaTranscoder]::new().PrepareFileTranscodeAsync($from, $to, $as)) ([Windows.Media.Transcoding.PrepareTranscodeResult])
if (-not $prep.CanTranscode) { "CANT $($prep.FailureReason)"; exit 0 }
$say = New-Object System.Progress[double]
Register-ObjectEvent $say ProgressChanged -SourceIdentifier s2t | Out-Null
$task = $two.MakeGenericMethod([double]).Invoke($null, [object[]]@($prep.TranscodeAsync(), $say.psobject.BaseObject))
while (-not $task.IsCompleted) {
  Start-Sleep -Milliseconds 250
  $e = @(Get-Event -SourceIdentifier s2t -ErrorAction SilentlyContinue)
  if ($e.Count) { "PCT $([int]$e[-1].SourceArgs[1])"; $e | Remove-Event }
}
if ($task.IsFaulted) { "FAIL $($task.Exception.InnerException.Message)"; exit 0 }
'DONE'
"""

WHY = {"CodecNotFound": "Windows has no reader for its kind of video. The Microsoft Store has free ones for some kinds, or save it as H.264",
       "InvalidProfile": "Windows can't make a video of its size"}


class Cant(ValueError):
    """Why a video couldn't be converted, as a plain phrase."""


class Job:
    """One conversion, run in the background: "pct" (0 to 100), "state" ("busy", "done", "failed" or "stopped") and "why"."""

    def __init__(self, source, target, start=subprocess.Popen):
        self.source, self.target, self.pct, self.state, self.why = source, target, 0, "busy", ""
        self._start, self._proc, self._stop = start, None, False
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self):
        said = ""
        try:
            env = dict(os.environ, S2T_VIDEO_FROM=os.path.abspath(self.source), S2T_VIDEO_TO=os.path.abspath(self.target))
            self._proc = self._start([discovery.POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", SCRIPT], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                     stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace", env=env, creationflags=0x08000000)
            if self._stop:
                self._proc.kill()
            for line in self._proc.stdout:
                m = re.fullmatch(r"PCT (\d{1,3})", line.strip())
                if m:
                    self.pct = min(100, int(m.group(1)))
                elif line.strip():
                    said = line.strip()
            self._proc.wait()
        except OSError:
            said = ""
        if self._stop:
            self._end("stopped")
        elif said == "DONE" and os.path.isfile(self.target) and os.path.getsize(self.target) > 1000:
            self.pct = 100
            self._end("done")
        else:
            reason = said[5:] if said.startswith("CANT ") else ""
            self._end("failed", WHY.get(reason) or "Windows couldn't read it: it may be damaged, or not a video")

    def _end(self, state, why=""):
        if state != "done":
            try:
                os.remove(self.target)
            except OSError:
                pass
        self.why, self.state = why, state

    def stop(self):
        self._stop = True
        if self._proc is not None:
            try:
                self._proc.kill()
            except OSError:
                pass

    def wait(self, seconds=None):
        self._thread.join(seconds)
        return self.state
