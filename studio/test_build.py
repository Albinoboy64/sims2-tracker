"""Builds Sims 2 Tracker Studio (test), the owner's local copy for trying the Studio (stage 1).

    py studio\\test_build.py [--seed-from <your tracker's data folder>] [--out <folder>] [--skip-tests]

It's the tracker from this folder with the studio folder included, in a folder of its own (by default
Desktop\\Claude\\Sims 2 Tracker Studio (test)), started by "Start Studio (test).bat". It has its own data folder,
its own port (8850) and no update check (studio/run_test_build.py). The released zip is built by
tools/build_portable.py, which never includes the studio folder.

--seed-from fills the test build's data folder the first time only, from a copy of your tracker's data: the database
through SQLite's own backup (your copy is opened read-only, so a running tracker is never disturbed), the 3D faces'
indexes and the pictures. Backups, data copies and the window's settings are left behind. An existing test data folder
is never replaced.
"""
import os
import shutil
import sqlite3
import sys

STUDIO = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(STUDIO)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import build_portable as bp  # noqa: E402

NAME = "Sims 2 Tracker Studio (test)"
STUDIO_FILES = ["studio/__init__.py", "studio/studio_server.py", "studio/server_parts/lot_reading.py", "studio/server_parts/lot_checks.py", "studio/server_parts/lot_objects.py", "studio/server_parts/moves.py", "studio/server_parts/scenes.py", "studio/server_parts/photo_likeness.py", "studio/server_parts/photo_wear.py", "studio/server_parts/into_the_game.py", "studio/server_parts/make.py", "studio/server_parts/sharing.py", "studio/server_parts/lot_bin_furniture.py", "studio/server_parts/lot_maker.py", "studio/server_parts/routes.py", "studio/run_test_build.py", "studio/sound.py", "studio/video.py", "studio/musicvideo.py", "studio/helper.py", "studio/capture_helper/studio_export.py", "studio/capture_helper/studio_hands.py",
                "studio/vendor/libspeex-1.dll", "studio/vendor/LICENSE-speex.txt",
                "studio/vendor/mediapipe/vision_bundle.mjs", "studio/vendor/mediapipe/vision_wasm_internal.js",
                "studio/vendor/mediapipe/vision_wasm_internal.wasm", "studio/vendor/mediapipe/pose_landmarker_full.task",
                "studio/vendor/mediapipe/face_landmarker.task", "studio/vendor/mediapipe/hand_landmarker.task", "studio/vendor/mediapipe/pose_landmarker_heavy.task",
                "studio/vendor/mediapipe/selfie_multiclass_256x256.tflite",
                "studio/vendor/mp4box/mp4box.all.min.js", "studio/vendor/mp4box/LICENSE-mp4box.txt",
                "studio/vendor/mediapipe/LICENSE-mediapipe.txt",
                "studio/vendor/onnx/ort.wasm.min.mjs", "studio/vendor/onnx/ort-wasm-simd-threaded.mjs", "studio/vendor/onnx/ort-wasm-simd-threaded.wasm",
                "studio/vendor/onnx/face_recognition_sface_2021dec_int8.onnx", "studio/vendor/onnx/LICENSE-onnxruntime.txt", "studio/vendor/onnx/LICENSE-sface.txt",
                "studio/vendor/onnx/osnet_ain_x1_0.onnx", "studio/vendor/onnx/osnet_x1_0_market.onnx", "studio/vendor/onnx/LICENSE-osnet.txt",
                "studio/web/shell.js", "studio/web/scene.js", "studio/web/scene/controls.js", "studio/web/scene/copy_video.js", "studio/web/scene/game_style.js", "studio/web/scene/copy_box.js", "studio/web/scene/copy_preview.js", "studio/web/scene/moves.js", "studio/web/scene/online.js", "studio/web/scene/open_close.js", "studio/web/scene/photo_marks.js", "studio/web/scene/photo_sim.js", "studio/web/scene/picture.js", "studio/web/scene/posing.js", "studio/web/scene/saving.js", "studio/web/scene/sims.js", "studio/web/scene/smooth.js", "studio/web/scene/together_and_lots.js", "studio/web/s3math.js", "studio/web/s3view.js", "studio/web/studio.css", "studio/web/mpworker.js", "studio/web/musicvideo.js", "studio/web/gamedance.js"]
SEED_FILES = ["face3d_index.json", "face3d_packages.json", "face_rig.json", "genetics_catalog.json"]
BAT = '@echo off\r\nrem Sims 2 Tracker Studio (test): the tracker with the Studio, on its own data and port.\r\n' \
      'start "" "%~dp0runtime\\pythonw.exe" "%~dp0app\\studio\\run_test_build.py"\r\n'
README = """Sims 2 Tracker Studio (test)

A test copy of Sims 2 Tracker with the Studio switched on. Double-click "Start Studio (test).bat": the tracker
opens in your web browser at http://127.0.0.1:8850/.

- It has its own data folder (data), started from a copy of your tracker's data. Notes, ratings and scenes you
  make here stay here; your own tracker is never changed.
- It never updates itself. A new test build replaces the program and keeps this data folder. If it was open when a
  new test build arrived, close it (Settings, then Close the tracker) and start it again, or new parts such as
  videos and photos won't open.
- Like the tracker, it only reads your saves and game files.
- To stop it: Settings, then Close the tracker.
"""


def seed(src, data):
    """The test data folder's first contents, copied from the owner's data folder (read only)."""
    os.makedirs(data)
    db = os.path.join(src, "tracker.db")
    if os.path.isfile(db):
        with sqlite3.connect(f"file:{db}?mode=ro", uri=True) as a, sqlite3.connect(os.path.join(data, "tracker.db")) as b:
            a.backup(b)
        b.close()
        a.close()
        with sqlite3.connect(os.path.join(data, "tracker.db")) as b:   # its own backups would only repeat yours
            b.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('backup_auto', 'false')")
        b.close()
    for f in SEED_FILES:
        if os.path.isfile(os.path.join(src, f)):
            shutil.copy2(os.path.join(src, f), data)
    if os.path.isdir(os.path.join(src, "pictures")):
        shutil.copytree(os.path.join(src, "pictures"), os.path.join(data, "pictures"))
    print(f"data folder started from a copy of {src}")


def main():
    args = sys.argv[1:]
    out = os.path.abspath(args[args.index("--out") + 1]) if "--out" in args else os.path.join(os.path.dirname(ROOT), NAME)
    root = os.path.normcase(ROOT)
    if os.path.normcase(os.path.dirname(ROOT)) == os.path.normcase(out) or os.path.normcase(out) == root or os.path.normcase(out).startswith(root + os.sep):
        sys.exit("Choose another folder for the test build.")   # (never the source folder, inside it, or the folder holding it)
    bp.check_sources()
    if "--skip-tests" not in args:
        bp.run_tests()
    app, data = os.path.join(out, "app"), os.path.join(out, "data")
    if os.path.isdir(app):
        shutil.rmtree(app)
    for f in bp.APP_FILES + STUDIO_FILES:
        os.makedirs(os.path.dirname(os.path.join(app, f)), exist_ok=True)
        shutil.copy2(os.path.join(ROOT, f), os.path.join(app, f))
    print("app copied, with the Studio")
    if not os.path.isdir(os.path.join(out, "runtime")):
        embed = bp.newest_embed()
        size = bp.copy_runtime_from_embed(embed, os.path.join(out, "runtime")) if embed else bp.copy_runtime(os.path.join(out, "runtime"))
        print(f"runtime copied ({size / 1e6:.0f} MB)")
    with open(os.path.join(out, "Start Studio (test).bat"), "w", newline="") as f:
        f.write(BAT)
    with open(os.path.join(out, "Read me.txt"), "w", encoding="utf-8") as f:
        f.write(README)
    if not os.path.isdir(data) and "--seed-from" in args:
        seed(os.path.abspath(args[args.index("--seed-from") + 1]), data)
    print(f"done: {out}")


if __name__ == "__main__":
    main()
