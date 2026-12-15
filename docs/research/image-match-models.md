# Which image-matching model to use (brief 6, 13 Dec 2026)

For Phase 4b group 2c: finding custom content online (hair, clothes, make-up, glasses) that looks like an item in a
player's photo. A model turns a picture into a list of numbers (an embedding). Two pictures that look alike get
lists that point the same way, so comparing them is one multiplication once both are made. The question is which
model ranks a small download-page preview of a Sim closest to a crop of a real photo, under a licence the tracker
can use, running in the page or on the processor.

## The short answer

**First choice: SigLIP 2 B/16 at 224 pixels (Google), its picture half only, with "centring" (below).** In the trial
it put a sensible match in the top five for 8 of 10 photo crops (8 was the most possible: two crops had no sensible
preview), against 4 by chance and 4 for the colour histogram. Its mean reciprocal rank (1 when the first sensible
match is first, 0.5 when it's second) was 0.68 on whole previews and 0.80 when previews are cut to the Sim's head,
the best of all. About 30% of its top five were sensible, three times chance. Apache 2.0.

**The colour histogram is no better than chance** on this job (4 of 10, 10% of its top five sensible, exactly what
a random order gives). Adding it to a model's score made most of them worse. Colour still matters, but it should come
from Studio's own reading of the hair or item, not from a histogram of the whole crop.

**It's worth doing, with care.** Even the best model is right about one time in three within its top five, so it
should order a list the player picks from, never choose on its own. And three things mattered as much as the
model: comparing like with like (cut the preview to the Sim's head or the item), centring, and filtering by category
first (hair only against hair).

The trial is small (10 crops, 20 previews, labelled by one person), so a difference of one or two hits between
methods means little. The other measures (rank of the first sensible match, share of the top five that's sensible,
and that agrees on length and colour) all point the same way.

## The shortlist, ranked

Licences were read from each model card and, where there is one, the project's own licence file. **No candidate's
training data has a clear licence**: Google's WebLI, Meta's LVD-142M and Nomic's data were never released, and the
cards give no data licence. That's normal for these models, but it's marked "unclear" below as the brief asks, and
it's the same for every open choice.

| Rank | Model | Licence (model / data) | Size | In the page (one thread) | Trial (whole previews, centred) |
|---|---|---|---|---|---|
| 1 | SigLIP 2 B/16 224 (Google) | Apache 2.0 / WebLI, unclear | 93 M parameters: 372 MB full, about 93 MB at 8 bits | about 0.9 s full, about 0.43 s at 8 bits (estimated, see Speed) | 8/10, MRR 0.68 |
| 2 | nomic-embed-vision v1.5 (Nomic) | Apache 2.0 / not named, unclear | 93 M: 374 MB full, 97 MB at 8 bits (Nomic's own ONNX files) | 0.98 s full, 0.43 s at 8 bits (measured) | 7/10, MRR 0.52 (8 bits: 8/10, 0.49) |
| 3 | DINOv2 ViT-S/14 (Meta) | Apache 2.0 / LVD-142M, unclear | 22 M: 87 MB full, about 22 MB at 8 bits | about 0.33 s full (estimated) | 6/10, MRR 0.32 |
| 4 | TinyCLIP ViT-8M/16 (Microsoft) | MIT / YFCC-15M (Flickr photos under mixed Creative Commons licences, some non-commercial) | 23 M with its text half; picture half about 8 M, about 32 MB | not tried; smallest of all | not tried |
| 5 | DINOv3 ViT-S/16 (Meta) | DINOv3 Licence (own terms) / LVD-1689M (Instagram posts), unclear | 21 M, 86 MB | not tried | not tried |

Below these, and not to be used:
- **OpenAI CLIP** (ViT-B/32): no licence on the model card, and the card says "Any deployed use case of the model -
  whether commercial or not - is currently out of scope".
- **LAION's OpenCLIP** (ViT-B/32, LAION-2B): MIT, but the card has the same "out of scope" wording and advises using
  its data for research only.
- **Apple MobileCLIP and MobileCLIP2:** Apple's research licence, "exclusively for Research Purposes", which rules out
  "use in any commercial product or service" and product development.
- **jina-clip-v2:** CC BY-NC 4.0 (non-commercial), and 1.7 GB.

### 1. SigLIP 2 B/16 224

- **Source:** Google's big_vision project, `https://storage.googleapis.com/big_vision/siglip2/siglip2_b16_224.npz`
  (also on Hugging Face as `google/siglip2-base-patch16-224`).
- **Licence:** the Hugging Face card says Apache 2.0. big_vision's SigLIP 2 page says its software is Apache 2.0 and
  "all other materials" are CC BY 4.0, which presumably covers the checkpoints. Either way, use is allowed with credit.
  Training data: WebLI, Google's own, not released (unclear).
- **Size:** the official file is 1.5 GB because it holds the text half too. The tracker needs only the picture half:
  93 M parameters, 372 MB at full precision, about 186 MB at half and about 93 MB at 8 bits. It has to be cut out
  and turned into ONNX (see "What the plan chat needs to decide").
- **Runs:** in the page on ONNX Runtime Web, which Studio already ships (`studio/vendor/onnx`, MIT), the same way as
  SFace and OSNet. No graphics card needed.
- **Why it suits:** it was trained to line pictures up with words, so it picks up what a picture shows (a bob, a
  ponytail, curls) more than how it was drawn. That helps across the gap between game renders and photos. It needs
  centring to stop a few previews coming out close to every photo.

### 2. nomic-embed-vision v1.5

- **Source:** `https://huggingface.co/nomic-ai/nomic-embed-vision-v1.5`, with ONNX files made by Nomic itself
  (`onnx/model.onnx` 374 MB, `onnx/model_quantized.onnx` 97 MB).
- **Licence:** Apache 2.0. Training data not named on the card (unclear).
- **Runs:** in the page as it comes: the trial ran both files on Studio's own ONNX Runtime Web with no changes.
- **Why second:** a close second on quality, and the easiest to adopt (official ONNX, an 8-bit file ready made). If
  making a SigLIP 2 ONNX file is a problem, this is the one to use. Its 8-bit file did about as well as the full one
  (a little behind on whole previews, ahead on head crops).

### 3. DINOv2 ViT-S/14

- **Source:** Meta, `https://dl.fbaipublicfiles.com/dinov2/dinov2_vits14/dinov2_vits14_pretrain.pth`. The project's
  README says "DINOv2 code and model weights are released under the Apache License 2.0".
- **Why third:** the smallest and quickest of the three (about a third of the time), but it judges pictures by how they
  look, not what they show, and game renders don't look like photos. Weakest of the three models in the trial.
  Worth keeping in mind for matching a preview against another game picture (Sim against Sim), where that gap isn't
  there.

### 4. TinyCLIP ViT-8M/16 and 5. DINOv3 ViT-S/16

Not tried. TinyCLIP (`wkcn/TinyCLIP-ViT-8M-16-Text-3M-YFCC15M`, MIT) is the smallest picture-and-words model with a
clean licence, but much smaller models of this kind usually lose most of what makes them useful here. Its training
photos carry mixed Creative Commons licences, some non-commercial. DINOv3 is Meta's newer DINO. Its licence lets the
model be used and passed on, but asks for "Built with DINOv3" to be shown in the product, a copy of the licence,
and indemnity for Meta, and it bars some uses (trade controls). It's gated behind an agreement on Hugging Face, and
it has the same photo-versus-render weakness as DINOv2.

## The trial

`tools/image_match_trial.py` (with `tools/image_match_trial_ort.mjs` for the ONNX model). The models and pictures
stayed in `Desktop\Claude\downloads\image-match-trial`, out of the repo.

**Previews:** the 20 newest Sims 2 hair downloads on Mod The Sims (all 19 on the first page of the Hair listing, and
the first on the second page), each page's cover picture as the listing shows it (about 225 × 225, some wider).
Taken as they came, not picked: some show two Sims, some a whole room with small Sims, one has text over it. Fetched
one every 31 seconds, as Mod The Sims' robots.txt asks; no search page was used.

**Photos:** 10 crops of the head and hair from openly licensed Wikimedia Commons photos (credits at the end):
long blonde, short red and black, a dark brown bob, long grey (black and white), a man's short light brown cut, long
brown from behind, a black ponytail, a dark bun (black and white), chin-length light brown, and a platinum pixie.

**What counts as a match:** each picture was labelled by hand with a length (short, medium, long, or tied: ponytail,
bun, pigtails) and its hair colours. A preview is a sensible match for a crop when the length is the same and a colour
is shared. The ponytail and the long grey hair had no sensible preview among the 20, so 8 of 10 is the most any
method can score.

**Measures:** top-5 hits (crops with a sensible match in the first five); mean reciprocal rank (1 if the first
sensible match is first, 0.5 if second, and so on); the share of the top five that's sensible, and separately that
has the right length or a shared colour; and a **fixed list**: the five previews a method ranks highest most often,
shown for every crop. A method that shows much the same five every time can score hits by luck; it has to beat its
own fixed list.

**Centring:** photos and game pictures sit in different parts of a model's space, so without help a few previews
come out close to every photo (plain nomic used only 11 of the 20 previews in all its top fives). Taking the average
photo embedding away from each photo, and the average preview embedding from each preview, before comparing is the
usual cure. In the app the two averages would be worked out once from a reference set and shipped as two lists of
numbers. In the trial they came from the trial's own pictures, which flatters the centred results a little.

### Results: whole previews

Chance: 3.96 hits expected; shares 0.10 sensible, 0.29 right length, 0.41 shared colour.

| Method | Top-5 hits | MRR | Sensible share | Length share | Colour share | Its fixed list |
|---|---|---|---|---|---|---|
| Colour histogram | 4 | 0.27 | 0.10 | 0.30 | 0.38 | 4 |
| DINOv2 | 5 | 0.29 | 0.14 | 0.32 | 0.46 | 4 |
| DINOv2, centred | 6 | 0.32 | 0.14 | 0.34 | 0.46 | 5 |
| SigLIP 2 | 6 | 0.46 | 0.20 | 0.36 | 0.48 | 4 |
| **SigLIP 2, centred** | **8** | **0.68** | **0.28** | **0.48** | **0.56** | 5 |
| nomic | 8 | 0.52 | 0.18 | 0.34 | 0.42 | 4 |
| nomic, centred | 7 | 0.52 | 0.20 | 0.34 | 0.58 | 4 |
| nomic 8-bit | 6 | 0.39 | 0.16 | 0.36 | 0.40 | 4 |
| nomic 8-bit, centred | 8 | 0.49 | 0.24 | 0.48 | 0.56 | 5 |

Each model plus the histogram (the two scores standardised and added) did worse than the model alone in six of
eight cases, and never better than the best centred model (for example SigLIP 2: 6 hits, MRR 0.41; nomic: 6, 0.34).
The exceptions were small: DINOv2 on whole previews (MRR 0.29 to 0.35) and nomic on head crops (0.29 to 0.30, with
fewer hits). The full figures are in the results files.

### Results: previews cut to the Sim's head

The same, with each preview cut by hand to the Sim's head and hair, standing in for an automatic head finder (Studio
already finds faces in pictures). The room scenes stay hard: the Sims in them are small.

| Method | Top-5 hits | MRR | Sensible share | Length share | Colour share | Its fixed list |
|---|---|---|---|---|---|---|
| Colour histogram | 3 | 0.15 | 0.10 | 0.30 | 0.42 | 3 |
| DINOv2, centred | 6 | 0.41 | 0.20 | 0.48 | 0.48 | 5 |
| **SigLIP 2, centred** | **8** | **0.80** | **0.30** | **0.52** | **0.54** | 4 |
| nomic, centred | 8 | 0.50 | 0.24 | 0.48 | 0.52 | 3 |
| nomic 8-bit, centred | 8 | 0.62 | 0.22 | 0.50 | 0.46 | 3 |

### Speed

Measured on the owner's PC (Ryzen 7 7800X3D). The page sets ONNX to one thread, so that's the figure that counts.
(Studio does run some models in workers of its own, `web/mpworker.js`, so several pictures at once may be possible.)

| Model | ONNX Runtime Web, 1 thread | Loading | Memory | PyTorch, 1 thread | PyTorch, 16 threads |
|---|---|---|---|---|---|
| nomic, full | 0.98 s a picture | 0.6 s | about 1.1 GB | | |
| nomic, 8-bit | 0.43 s | 0.3 s | about 300 MB | | |
| SigLIP 2 (picture half) | about 0.9 s full, 0.43 s at 8 bits (estimate) | | about 1.1 GB full, 300 MB at 8 bits (estimate) | 0.28 s | 0.05 s |
| DINOv2 ViT-S/14 | about 0.33 s full (estimate) | | | 0.10 s | 0.02 s |

SigLIP 2 and DINOv2 weren't run in ONNX Runtime Web: making their ONNX files needs the `onnx` Python package, which
isn't on this PC, and the brief allowed only model downloads. SigLIP 2's picture half is the same shape and size as
nomic's (a ViT-B/16 at 224), so its page time should match nomic's. DINOv2's estimate scales nomic's page time by
the two models' PyTorch times. The memory figures are the Node process's peak, so a little more than the page alone.

A comparison costs one embedding per photo crop. Preview embeddings are made once per download page and kept, and
comparing against hundreds of kept previews takes well under a millisecond. So a search costs about half a second
of the player's processor per crop at 8 bits, plus the download of the previews themselves.

## How Phase 4b group 2c could use it

1. **Filter by category first.** Hair against hair pages only (Mod The Sims' listings are already split by
   category), clothes against clothes.
2. **Compare like with like.** Cut the player's photo to the item (Studio's photo Sims already find the head and
   hair), and cut each preview to its Sim's head or the item. Head crops lifted SigLIP 2 from MRR 0.68 to 0.80.
3. **Embed with SigLIP 2's picture half, centred** with averages worked out once from a reference set of previews
   and photos, and kept beside the model.
4. **Bring colour in from Studio's own reading** of the hair or item, not a whole-picture histogram, either as a
   filter (blonde hair only) or as a second score. Untested here.
5. **Show the closest ten or so for the player to choose from**, never one picked for them, with the usual route for
   putting anything in (`modchanges.install`: on their click, the game closed, a record and Undo).

## What the plan chat needs to decide

- **The model file.** Either (a) make SigLIP 2's picture half into an ONNX file on a developer PC, which needs the
  `onnx` Python package (a download to ask the owner about) and a check that it gives the same numbers as the
  trial; or (b) use Nomic's ready-made official ONNX files, a close second, with nothing to make. Either way, the
  8-bit file is about 93-97 MB, and putting it into the tracker or downloading it on first use needs the owner's yes,
  like Studio's other models.
- **Full or 8-bit.** The 8-bit file is about a quarter of the size, half the time and a third of the memory, and lost
  nothing overall in the trial (nomic's). SigLIP 2's own 8-bit file wasn't measured, so measure it before choosing.
- **A bigger test before building on it:** 10 crops and 20 previews can't separate the top two reliably. A hundred
  or so labelled previews across hair, clothes and glasses would.

## Sources

Model files (in `Desktop\Claude\downloads\image-match-trial`, kept for the plan chat):

| File | From | Bytes | SHA-256 | Licence |
|---|---|---|---|---|
| `dinov2-vits14/dinov2_vits14_pretrain.pth` | https://dl.fbaipublicfiles.com/dinov2/dinov2_vits14/dinov2_vits14_pretrain.pth | 88,283,115 | `b938bf1bc15cd2ec0feacfe3a1bb553fe8ea9ca46a7e1d8d00217f29aef60cd9` | Apache 2.0 |
| `siglip2-b16-224/siglip2_b16_224.npz` | https://storage.googleapis.com/big_vision/siglip2/siglip2_b16_224.npz | 1,500,772,264 | `74abfd2488a01f78c1cce5a38861dc929ea42aeabe8f622eaaa60ddfffeaad4e` | Apache 2.0 (card); CC BY 4.0 for "other materials" (big_vision) |
| `nomic-embed-vision-v1.5/model.onnx` | https://huggingface.co/nomic-ai/nomic-embed-vision-v1.5 (`onnx/`) | 374,487,555 | `53b4287e459193019bed6e094014344d4f3c892bd22b7159bf398d71eb82d750` | Apache 2.0 |
| `nomic-embed-vision-v1.5/model_quantized.onnx` | the same | 96,745,606 | `ba9107df6e412828dae8c675096209aa39f6536de8ec8d9a872665b54dc750c3` | Apache 2.0 |
| `nomic-embed-vision-v1.5/preprocessor_config.json` | the same | 791 | `77436fccc0108364dd52185181d65cace7e830113e3b81b2bad8009a47f59b34` | Apache 2.0 |

Photos used (Wikimedia Commons; deleted after measuring, as the brief asks):
- "Portrait of young blonde woman standing near window", Nenad Stojkovic, CC BY 2.0
- "Red pixie cut", Zoe from New York, CC BY 2.0
- "Inverted bob haircut (side)", Thirteen Of Clubs, CC BY-SA 2.0
- "Bearded man with long hair-3052641", subhamshome28, CC0
- "Young men smiling with teeth, studio portrait", Dmitry Makeev, CC BY-SA 4.0
- "Woman with long brown hair, rear view (17 February 2016)", Alex Neman, CC BY-SA 4.0
- "Indian woman in ponytail", Sonisha2112, CC0
- "Hair in bun", Editor at Large, CC BY 2.5
- "Bob 2016 (cropped)", BrittReneePhotography, CC BY-SA 2.0
- "Pixie Cut (Unsplash)", Janko Ferlič, CC0

Each is at `https://commons.wikimedia.org/wiki/File:<title>`. Two more were downloaded and not used ("Woman with
curly hair 1", theritters, CC BY 2.0: hair half up, hard to label; "Old man face", Basile Morin, CC BY-SA 4.0: mostly
face).

Previews: the cover pictures of these Mod The Sims pages, as of 13 Dec 2026, deleted after measuring: Brick Without
Cap 4t2 Hair (701631), Ariana Hair (701771), fhairlongsimple replaced (701627), Hair Color Edit for "umhairmodbangs"
(701223), Sword Art Online Hair Set (701241), Aurora Hair (700933), Tommy Hair (700644), Megan Hair (700603), Classy
& Chic - Raonsims F050 Pookleted (700565), Leon Hair V2 (700515), Sophie Hair (700015), Hair Color Edit for
"amhairwill" (697010), Isabella Hair (697016), Ashley Hair (696883), Nami Hair (696633), fhairhatpropeller replaced
(696608), Luna Hair (696588), Flora Hair (696555), mhairrocker replaced (696449), fhairfuzzylongcp replaced (696448).
Each is at `https://modthesims.info/d/<number>`.

The labels (`labels.json`, with the crop boxes and head boxes), the sources (`preview-sources.json`,
`photo-credits.json`) and the results files stay in the trial folder. To run the trial again, fetch the pictures
again into `pictures/previews` and `pictures/photos` (named as in those files) and put `labels.json` in `pictures`.
