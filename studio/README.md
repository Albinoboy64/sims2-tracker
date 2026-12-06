# Sims 2 Tracker Studio

Studio is being built here, on `main` but hidden from releases (stage 1 of the Studio plan). It has five parts:
Faces, Babies, Scene, Create a Sim and Create. Faces and Babies open in the side drawer; Scene (and later the two
Create parts) fill the window.

## Trying it

- **Test build:** `py studio\test_build.py --seed-from "<your tracker's data folder>"` makes
  `Desktop\Claude\Sims 2 Tracker Studio (test)`. Double-click **Start Studio (test).bat** in it. It has its own
  data folder (a copy of yours, made once; automatic neighbourhood backups switched off there, because they'd only
  repeat yours), its own port (8850) and no update check. A new build keeps its data folder.
- **Scratch tracker:** `py tools\scratch_server.py <scratch folder> --copy-saves --studio --port 8811`.
- Studio is on only when this folder is present and the tracker is started with `--studio` (or `S2T_STUDIO=1`).
  The released zip never contains this folder (`tools\build_portable.py` copies only `APP_FILES`).

## What's new

- **0.5**: floor shadows (G16) made the game's way (its settings simShadows, shadowSize, shadowCameraDistance,
  shadowBlurRadius, shadowResolution at Code.c:585639-585760; the game's files hold no values and no Sim shadow
  texture, so the sizes and darkness are ours): each Sim or piece drawn from above into a 128-pixel picture,
  blurred, laid on the floor, made again only when it changes; a tick box turns them off. Any life stage (G5) and
  Through the ages (G1): `face3d.Planner.sim_face(..., other_age=True)`, a new option off everywhere else, keeps a
  Sim's current clothes from being borrowed for an age they had none saved for (the game's clothes and hair for
  that age instead). Checked: 42 face3d outputs (Sims at their own age plain, head to toe, posed and formal, and 18
  babies from three couples) were identical before and after, hash for hash, and the face and genetics tests pass.
- **0.4** (step 4, first part): faster drawing (G11): Scene's view poses the meshes on the graphics card (each part's
  96 bone matrices as uniforms, the processor path kept where a card hasn't room; a frame drawn both ways was
  identical pixel for pixel); one Sim or piece added, taken away or changed without making the rest again
  (S3View addStage / dropStage). Group layouts: in a row, two rows, a half circle, a family portrait (tallest at the
  back, shortest in front, from the middle out); Everyone looks at the camera. Not yet: ready-made group poses with
  their own body poses, through the ages (needs G5), legacy line-up, ghosts, pets, a measured group cap.
- **0.3** (step 3, natural posing): joint limits (ours, from human range-of-motion figures, measured from the body
  pose's start; elbows and knees bend 0-150 degrees only) with "Allow beyond a body's range"; a Joints set of handles
  with sliders for the chosen joint; Left to right / Right to left mirroring; copy one Sim's pose to the others
  selected; a balance note; saved poses (`<data>\studio\poses.json`, offered for Sims with the same bones);
  outfits per Sim (Other outfits, Their own); lighting presets (ours) besides the game's portrait lights; face
  sliders on the game's own blend shapes; look at the camera or another Sim (ours until the game's
  cIKStrategyLookAt is traced). Research notes: `side-session-notes\...\studio-step3-note.md`.
- **0.2**: Backgrounds: your own picture (read in the page, drawn again as a JPEG of at most 2048 pixels and kept
  in `<data>\studio\pictures`), a lot's picture from the map, and the colour of Nightlife's photo booth backdrop
  (read from the game's own material, `photoboothbackdrop_backdrop_txmt`: the game's panel has no picture, only
  that colour; offered only when the game has it). Framing guides (square, 4:5, 16:9, 9:16) with a rule-of-thirds
  grid; Photo keeps what's inside the frame. Posing from the keyboard: Tab to a round handle, then the arrow keys
  (Shift for bigger steps), one Undo step for each run of presses. Scene draws with its own WebGL 2 view
  (`web/s3view.js`, drawn as the tracker's `f3dView` draws a photo studio); without WebGL 2 it says so.
- **0.1**: Studio in the side bar (D), with Faces (F) and Babies (B). Babies is the Baby planner with the children
  in 3D in the same panel. Scene fills the window: Sims and furniture listed on the left (hide, lock, remove), the
  selected Sim, pair, piece or the scene's background on the right, tools (Select and move, Pose, Look round), view
  buttons, Photo, saved scenes, an autosave every few seconds, Undo and Redo (Ctrl+Y). "Pose in Studio" on a Sim's
  page and a household page.

## How it fits together

- `studio_server.py`: routes under `/studio/` (its page files, a fixed list) and `/api/studio/` (scenes, autosave,
  info). Scenes are JSON in `<data>\studio\scenes`, checked against a fixed layout (`check_scene`) on the way in and
  out; deleting moves a file to `<data>\studio\removed` (Undo puts it back). Requests up to 4 MB (a scene of 64 posed
  Sims is about 1.5 MB).
- `server.py` touch points: the optional import, two lines that hand `/studio/` and `/api/studio/` over, the larger
  body limit for those routes, `studio` in `/api/status`, and the `--studio` switch.
- `index.html` touch point: `studioBoot` loads `web/shell.js` when `/api/status` says Studio is on.
- `web/shell.js` (always loaded in Studio builds): changes the side bar, keys F/B/D, wraps `renderFacesPanel`,
  `renderBabyPanel`, `renderSimPanel` and `renderFamilyPanel` to add the part tabs and buttons (their own code is
  unchanged), and points tour steps at Studio.
- `web/scene.js`, `web/s3math.js` and `web/s3view.js`: loaded the first time Scene opens. Scene draws with its own
  WebGL 2 view and the same server routes as the Photo studio. One scene object holds everything; Undo and Redo keep
  only the parts a change touched (one Sim with their pose, the furniture list, the background), 200 steps.
- Tests: `tests\test_studio.py` (layout, files, routes, hostile requests) and `tests\test_studio_page.py` (its own
  page-test part, `studio\tests\page_checks_studio.js`). Both are skipped where this folder isn't present.

## Known issues

- Faces and Babies still draw each face in its own 3D view (plan R3, one shared view, is waiting for the owner:
  it changes the 3D faces code the plan says stays as it is in stage 1).
- Look-at is ours: the game's own (cIKStrategyLookAt, Code.c:1922709) isn't traced yet.

## For the owner

- Try the test build: Faces, Babies, Scene, saving a scene, Photo. Screenshots of 0.1 are in the session notes.
- Decide R3 (above) and whether the side bar's Relationships should be called Couples, as the plan's list says.
