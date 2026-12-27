# Sims 2 Tracker Studio's server: recolours and Make for the game.
# One of the files studio/studio_server.py runs into its own namespace, in the order of SERVER_PARTS, so every
# name here is still studio_server.<name>, as it was before the server was split into parts (8.30).

# (0.77) Recolours of the game's own hairstyles and clothes, into Downloads\Sims 2 Tracker made (studio/recolour.py)
PART_KEY = re.compile(r"[0-9a-f]{8}:[0-9a-f]{8}")
HEX_COLOUR = re.compile(r"#[0-9a-fA-F]{6}")
RECOLOUR_KINDS = {"hair": "hair", "top": "top", "bottom": "bottom", "body": "outfit"}


def _recolour_source(planner, install):
    """recolour.InstallSource for the 3D files' index and this install's catalogue packages, kept on the planner
    (so it goes when an idle planner is let go) while its index and the install are the same."""
    from studio import recolour, savedsim
    with _lock:
        got = getattr(planner, "_s2t_recolour", None)
        if got and got[0] is planner.install.idx and got[1] == install:
            return got[2]
    src = recolour.InstallSource(planner.install, planner.tex, savedsim.bins_files(install), meshes=getattr(planner, "_mesh", None))
    with _lock:
        planner._s2t_recolour = (planner.install.idx, install, src)
    return src


def _recolour_ready(h, sc, hood, doing):
    """(planner, install, MadeFolder) or {"error"} when the 3D files aren't read."""
    planner = h._get_planner()
    if not h._planner_ready(planner) or planner.game_faces() is None:
        return {"error": "Couldn't %s: the game's 3D files aren't read yet. Try again in a moment." % doing}
    _, install, made = _ingame_place(h, sc, hood)
    return planner, install, made


def face3d_png(w, h, rgba):
    import face3d
    return face3d.png(w, h, rgba)


def recolours_in_game(h, sc, hood_key):
    """The recolours the tracker put into this neighbourhood's game (not undone): hair and clothes, and (stage 1)
    furniture colours, each with its kind."""
    from studio import dbpf_write, sharing
    try:
        _, _, made = _ingame_place(h, sc, hood_key)
        m = made.manifest()
    except dbpf_write.Refused as e:
        return {"recolours": [], "error": str(e)}
    except Bad:
        return {"recolours": []}
    out = [{"file": r["file"], "what": r.get("what"), "made": r.get("made"), "state": r["state"], "kind": r["kind"], "pack": _made_switched_on(r),
            # (plan 321) Share needs how it was made: a moving painting's pictures are never kept, nor was anything before 7.92
            "noshare": "" if sharing.recipe_of(os.path.dirname(sc.root), r.get("sha256")) else "moving" if "MOVING_IN_GAME" in (r.get("uses") or ()) else "old"}
           for r in m["made"] if r.get("kind") in MADE_KINDS and r.get("place", "downloads") == "downloads" and not r.get("undone")
           and (r["state"] != "pending" or os.path.isfile(os.path.join(made.folder, r["file"])))]
    for r in out:
        if r["kind"] in ("table", "decor") and not _made_clickable(os.path.join(made.folder, r["file"])):
            r["old"] = True
    return {"recolours": out}


def _made_clickable(path):
    """(8.47) lotmade.clickable of a made file; True when it can't be read, as that's said elsewhere."""
    import dbpf
    from studio import lotmade
    try:
        return lotmade.clickable(dbpf.Package(path))
    except (OSError, ValueError, dbpf.Damaged):
        return True


def _eye_family(made, file, part="XTOL"):
    """The family ID (the gene a Sim carries) of the made eye colour in `file` (or, part "SKIN", its skin tone), or None
    if it can't be read."""
    import dbpf
    from studio import cc_check, dbpf_write, recolour
    try:
        pk = dbpf.Package(os.path.join(made.downloads, dbpf_write.FOLDER, file))
        e = next(e for e in pk.entries if e[0] == cc_check.T[part])
        fam = recolour.props_of(recolour.cpf_items(pk.data(e))).get("family")
    except (OSError, ValueError, StopIteration, recolour.RecolourError, cc_check.Bad):
        return None
    return fam.lower() if isinstance(fam, str) else None


def eye_carriers(h, game, family, genes=("3",)):
    """[(name, neighbourhood)] of every Sim, in the neighbourhoods this game plays, whose eye genes (shown or carried)
    include `family`, from the tracker's last read of each save. (8.37, item 27) genes ("6", "2"): a skin tone, shown
    or in the two skin tone range genes a child takes one each of."""
    out = []
    for hood in h.store.hoods():
        if _game_of(h, hood["id"]) != game:
            continue
        data = h.store.hood(hood["id"]) or {}
        for s in data.get("sims", []):
            raw = ((s.get("genes") or {}).get("raw") or {})
            pair = [x for g in genes for x in (raw.get(g) or [])]
            if any(isinstance(x, str) and x.strip().lower() == family for x in pair):
                name = " ".join(x for x in (s.get("first"), s.get("last")) if x) or "A Sim with no name"
                out.append((name, data.get("name") or hood.get("name") or hood["folder"]))
    return sorted(out)


def recolour_out_of_game(h, sc, body):
    """Undo: the recolour's file moved out of Downloads into the tracker's data folder (never deleted). An eye colour
    first lists the Sims who carry it (rule C: children inherit eye colours) and is taken out only once the player
    has seen them and said yes ("confirm")."""
    from studio import dbpf_write
    game, _, made = _ingame_place(h, sc, body.get("hood", ""))
    try:
        rec = next((r for r in made.manifest()["made"] if r.get("kind") in MADE_KINDS and r.get("file") == body.get("file")), None)
        if rec is None:
            return {"error": "Couldn't undo it: the tracker has no record of that recolour."}
        if rec.get("kind") in ("eyes", "skin") and body.get("confirm") is not True:   # (8.37: skin tones too)
            skin = rec["kind"] == "skin"
            fam = _eye_family(made, rec["file"], "SKIN" if skin else "XTOL")
            sims = (eye_carriers(h, game, fam, ("6", "2")) if skin else eye_carriers(h, game, fam)) if fam else []
            if sims:
                return {"ask": True, "what": "skin" if skin else "eyes", "count": len(sims), "sims": [{"name": n, "hood": hd} for n, hd in sims[:60]]}
        made.undo(body.get("file"), "downloads")
    except dbpf_write.Refused as e:
        return {"error": str(e)}
    return {"ok": True, "put_back": can_put_back(made, body.get("file"))}


# ---------------------------------------------------------------- Make for the game (stage 1)
# One screen for everything Studio makes for the game (docs/CONTENT_MAKER_PROPOSAL.md, studio/web/maker.js): hair and
# clothes colours (recolour.py) and furniture colours (furniture.py), each painted by a recipe (paint.py), shown on a
# stand-in Sim or the piece itself, checked and put in the game through MadeFolder.save as the 0.77 recolours are.
MAKE_KINDS = ("hair", "clothes", "furniture", "makeup", "eyes", "accessories", "skins", "hairstyles", "walls", "pets")
FREE_NAMES = ("walls", "skins", "pets", "hair", "clothes")   # (made with the game to hand, so a name whose numbers are taken steps to the next free one; hair and clothes: 1107)
SHARED_TRIES = 9   # (phase 4.3: names a shared made item may try before it gives up rather than clash)
MADE_KINDS = ("recolour", "furniture", "makeup", "eyes", "skin", "hairstyle", "covering", "table", "decor", "accessories", "clothes", "petcoat")   # (the records the made list shows and its Undo takes)
ACCESSORIES_IN_GAME = True   # (Phase 4b: glasses and jewellery colours; switched on in 8.06 after the Legacy copy tests
#                              of 16 Dec 2026: made glasses and a made earring listed first with a star and worn right)
SKINS_IN_GAME = True   # (Phase 4b group 3: skin tones; on in 8.11 after the Legacy copy sittings of 17-18 Dec 2026, where
#                        made tones were listed under Custom Skins and worn right, and the owner judged the look)
SKIN_KEY = re.compile(r"0000000[1-4]-0000-0000-0000-000000000000")   # (a game tone to start from: its family)
HAIRSTYLES_IN_GAME = True   # (Phase 4b group 4: hairstyles made to a photo; on in 8.07 after Sitting B on the Legacy copy,
#                             where made ones loaded and moved right; adult only, so a Sim ageing up gets a game style)
HAIRSTYLE_AGES_IN_GAME = True   # (17 Dec 2026: a made hairstyle also at the game style's other ages, one family, so a
#                                  teen or child photo Sim keeps it growing up; and their own made style. On since
#                                  18 Dec after its Legacy copy test: listed as a teen style in Create-a-Sim with no
#                                  holes, grey at elder; a real birthday is left to the owner)
AGE_BIT_INDEX = {1: 0, 2: 1, 4: 2, 8: 3, 16: 4, 64: 3}   # (a part's lowest age bit to AGES' number; young adults the adults')
HAIRSTYLE_TURN = (0.35, 0.6)   # (a kept outline under the first turn is the face-on one; from the second, the side one)
OVERLAY_KINDS = ("makeup", "eyes")   # (the kinds studio/makeup.py makes: make-up, brows and beards; eye colours)
COVERINGS_IN_GAME = True   # (Phase 6 extra: walls and floors; switched on in 8.04 after Phase 6's Sitting 1 on the
#                            Legacy copy, 16 Dec 2026: listed in Build mode with name and price, drawn evenly, kept
#                            after save and reload, and after Undo the game's own covering in their place)
OUTDOORS_IN_GAME = True   # (8.47: roof coverings, fences and ground paints: on since the 22 Dec 2026 sittings, each seen on a lot)
OUTDOORS = {"roof": "roof covering", "fence": "fence", "terrain": "ground paint"}   # (coverings.kind_of, in words)
COVER_KEY = re.compile(r"[0-9a-f]{8}")   # (a game wall or floor to start from: its catalogue GUID)
MOVING_IN_GAME = True   # (8.47: a video in a painting: on since the 22 Dec 2026 sitting saw one hung and playing)
PETS_IN_GAME = True   # (8.47: dogs' and cats' coat colours: on since the 22 Dec 2026 sitting saw both in Create-a-Pet)
FURNITURE_IN_GAME = True   # (furniture colours: their in-game test passed on 12 Dec 2026, a checked club sofa in Buy mode)
MAKEUP_IN_GAME = True      # (stage 2: make-up, brows and facial hair passed their in-game test on 12 Dec 2026, listed in
#                            Create-a-Sim and drawn right; switched on at the owner's yes)
EYES_IN_GAME = True        # (stage 2: eye colours are genes, passed on to children; their game test passed on 12 Dec 2026
#                            (listed, drawn, inherited; brown after Undo) and the owner said yes to rule C: Undo first
#                            names the Sims who carry one and asks)
MODEL_NAME = re.compile(r"[a-z0-9_]{1,80}_cres")
MAKE_LIST_MAX = 400
MAKE_SIZES = (128, 256, 512)
DATA_PNG = "data:image/png;base64,"
MAX_LAYER = 6_000_000   # one part's picture (1024 pixels square, as big as a PNG of it can be)
STAND_IN = {"sex": "f", "tone": 2, "eye": "dkbrown", "brow": "combed", "hair": "brown", "fit": {}}   # (who wears it)
CLOTHES_WORD = {4: "top", 8: "outfit", 16: "bottom"}
CLOTHES_WORDS = sorted(set("""shirt pants jeans skirt dress top long sleeve sleeves short shorts collar vneck hooded sweatshirt
sweat jacket boots coat polo tucked waist sheer halter wrap arm open over cargo tank tee suit tux formal gown sweater vest
cardigan blouse overalls belt button down denim leather sport athletic swim swimsuit bikini pajama pajamas robe kimono trench hoodie
cap tie scarf plaid striped stripes floral layered peasant cropped capri slacks khaki cuffed rolled low high mini maxi
sleeveless turtleneck scoop neck crew blazer jumper puffy fur trim lab coat apron uniform work out workout jogging track
pleated flared bell bottoms baggy skinny tight loose dressy casual lace silk satin velvet wool knit cable hawaiian print
camo camouflage leggings tights stockings socks shoes sneakers heels sandals boot tunic poncho cape shawl wedding party
evening cocktail prom ball school business office night gown nightgown underwear briefs boxers bra tankini one piece two
plain black white red blue green yellow orange purple pink brown grey gray tan beige cream navy olive teal maroon gold
silver dark light toxic rose and with sporty sweats hiphop hood flower flowers sunflower sunflowers sixties
mandarin band bandw goldenrod flaired sleeved overall stripe pinstripe goth gothic above knee basketball bball
african albino aline alpha animal animals aqua army asymetrical asymmetric asymmetrical baby babydoll backpacker badger ballerina ballet
bandana barefoot bath bear belted berlin big blood bloody bloused board bodice bohemian boiler bomber bow bowler bowling bragg breasted bright
brocade bronze brooch bruno buckle buff bunny burgandy burgundy bustier butterflies buttoned buttons cable camel camisole cammo candy capris
captain carpenter celadon charcoal check checked checks cheerleader chef cherries cherry china chinoise chocolate circles citrus classic clerk
closed clothing clouds clover clown colored colour comfy cool copper cord corset cotton couture cowboy cowgirl cowl crimson cuff cuffs custard
dada daisy dance dancer diamond diamonds dinosaur disco distressed diving donna dot dots double doublebreasted dragon drawstring drs duck
duckie earth emerald english ethan exercise faded family fancy female fish fishnet fishtail fit flair flamenco flapper flare flares fleece
flip flipflops flops flora flow fluor forest forge forster front funky girl girlie glass glitter gloves gnome granny grape grass half
handkerchief hang heart hearts heather hip hippie hobby houndstooth hourglass hula indigo is islands ivory jane jennifer jersey jessica jkt
jodhpur jog journalist jump jumpsuit kerchief khakis kilt kitchen korean laced laces lad ladybug lapel lara lavender leaf leafy leg legwarmer
legwarmers leisure lemon leopard leotard letter lime line logo luca lucas lumberjack madras magenta malcom male medieval mellow micro mid mint
mock mod mom morning moto multi music mustard nantes natalia necklace nightie nightshirt nite no note nylons ocean off outerwear outfit
overcoat overhang oxblood oxford paint paisley panda pant pantsuit parka pattern paw paws pea peach peacoat pearl pin piping pirate pj pjs
pleat pleats plum plunge pointy polar polka poodle power preppy price puff pull pullover pumps punk quilted radish rain rainbow raincoat
rainslicker rave resort rockstar roger roll royal ruffle ruffles run saddle sailor sand sandra sash sauna sequin seventies sheath shells shoe
shoulder side simple single skate skater skull sky slate slick slicker slinky slip sloppy smock smoking sneaks snorkel snow snowboarder
snowbunny snowsuit solid spaceship spandex spider sportif spring squares stadium stained stan star straps string studs suede summer sun
sundress sunny suspenders sweatpants swimwear swirls tailored tails tangelo tangerine tattoo teddy tennies tennis thermal tied tiger toe tone
tops toulon tourist towel tracksuit train trim trouser trousers trs trunks tshirt tube tuck turquoise turtle tuxedo tweed twotone uber under
undershirt underthings unicorn unitard untucked vase violet waistcoat walk warm warmer warmup wave wear weathered weave wet wetsuit whiskers
wide wool yoga zebra zip
adam admiral alexandra almond amanda android ankle anorak antique apple arctic argyle armour ash autumn aztec azul bamboo bananas bandeau
bangles barrel basic basil basque batik beaded beads bella berry bgator bishop blossom bonnet bootcut bootleg bowtie braid braided brand
branded brandon breeches brick bridal bridesmaid brogue bustle buttercup cafe calico camouflaged camper captured carla carnival cars cashmere
cathedral celtic chained chandelier cheetah chemise chenille chestnut chevron chickymonkey chiffon chiq chunky citro citron cloak clubwear coastal cobalt
coil collared color coral corduroy corn cosmic costume cranberry cravat crescent crinoline crochet crossed crystal cummerbund curvy dainty
damask daring dashing deadly deco deep definite delicate desert designer deviant diag diagonal diana dirndl dirty dolphin drac drape
draped duffel dungarees dusty eclipse elastic elbow elegant elite embroidered emily empire enchanted espadrille ethnic expandable eyelet
fabric fantasy fauna feather ferret festive figure fiona fire fishing fitted flannel flapjack fleur florence flounce flowing frill fringe
frosted fruit fuchsia fuzzy gabardine gainsboro galaxy garden garter gator gaucho geek gemma geometric georgia gingham gladiator glamorous
glamour glossy gorilla grandma granite graphic greaser grecian greek grunge guayabera gypsy halloween hamptons hand handbag handmade hannah
harem harness heidi hell heritage hibiscus hipster hole holiday honey houndstoo hunter iceland icing ignite indie isabel island jacquard
jasmine jean jester jewel joggers josie kaftan kangaroo karen karin kasa keyhole kiddies kindred kitten kitty knitted ktdream ladies lady lake
landscape lantern lattice lavish legend lightning lightweight lily lined linen lingerie loafers lobster lounge lunar luxury magician magnolia
mandala marble maria marine mariner matching maternity medallions melon mermaid metallic midi military mistletoe misty model modern mold
monogram monster moonlight more mosaic moss motorcycle mracer mud mustang mystic nadia nautical nehru nightfall ninja nordic north nose nova
number nyc oatmeal ochre old olivia onyx orchid organza outback oversized pale panel parade passion pastel pasteldreams pastels patchwork
patent pearls pebble penguin peplum pepper perdita petal petticoat pinafore pippa pirates pirouette platinum playsuit plumbob pocket pockets
poplin poppy prairie pretty princess pupleripple puppy pvt python quilt ragged raglan raspberry raven rebel regal reindeer retro rhinestone
ribbon rings ripped ripple rockabilly rocker rockerbilly romper rooster rosie rouge ruched rugby runner rust sable sack safari sailboat salt sandy
santorini sarong savannah scalloped scarecrow scarlet scout sea seahorse seashell sequins serpent shabby shadow sherpa shimmer shine shrug
silhouette simplicity skeleton sleeper slipper slippers sliq slob slouchy small smart smocked snake snowflake sophie spike spiral split spooky
spots spotted stand standard starlet starry stars steampunk stitched stole strand strapless strawberry street strip studded sultry sunglasses
sunset surf surfer sweetheart swirl taffeta tangled tartan tarten tassel tasselled taupe tavern tech tempest temple tessa thigh thunder tiedye
tiered tiles timeless tina toddler tomboy topaz triangles tribal trinket tropical trumpet tulle turban turq twilight twill ufo ultramarine
umbrella unite up urban urbpri valentine vampire vanilla velour victorian viking vintage vinyl vivid vmaloon voyage walnut wand warrior
waterfall wavy western whimsy whisper wildcat willow windbreaker winter witchy wolei wood wooden woodland worldcup woven wright yukata zigzag
zipped zipper zodiac
alternate ambulance commercial double breasted driver end high mascot nanny waitress""".split()), key=len, reverse=True)  # (1146: a word missing here can come out in pieces, "P and a"; from "adam" on, 1157: words creators use)
CLOTHES_START = re.compile(r"^([pctyae])([mfu])(body|top|bottom)?")
PACK_TAG = re.compile(r"_?ep\d+(?=_|$)")   # (the expansion pack a part came with, on the end of a word: 'sportyep8_navy')
UK_WORDS = {"gray": "grey", "pajama": "pyjama", "pajamas": "pyjamas",   # (the game's file names spell them the US way)
            "blck": "black", "dk": "dark", "lt": "light", "bnw": "black and white", "bandw": "black and white",
            "tshirt": "t shirt", "twotone": "two tone", "colored": "coloured", "color": "colour", "center": "centre", "burgandy": "burgundy", "jkt": "jacket", "drs": "dress", "trs": "trousers", "nite": "night"}   # (1089: and shorten some colours)
HAIR_COLOURS = ("black", "brown", "blond", "red", "grey")
AGE_WORD = {"p": "toddler ", "c": "child ", "t": "teen ", "e": "elder "}   # (the first letter of a part's name; adults say nothing)
# (8.35) who a part is for, as a player says it: "toddlers", "teen girls", "elder men"; was "toddler everyone"
_WHO = {"p": ("toddlers", "toddler girls", "toddler boys"), "c": ("children", "girls", "boys"), "t": ("teens", "teen girls", "teen boys"),
        "e": ("elders", "elder women", "elder men"), "": ("everyone", "women", "men")}


AGE_OF = {"p": "toddler", "c": "child", "t": "teen", "e": "elder"}   # (8.37, item 47: the Age filter; anything else is an adult)
ITEM_AGES = ("toddler", "child", "teen", "adult", "elder")


def _ages_in(bits):
    """The ages in a part's age bits, as the Age filter has them (a young adult counts as an adult)."""
    return [a for a, bit in zip(ITEM_AGES, (1, 2, 4, 8 | 64, 16)) if (bits or 0) & bit]




def for_of(sex):
    """(8.37, item 47) who an item is for without its age: "women", "men" or "everyone", for one card a item."""
    return _WHO[""][{"f": 1, "m": 2}.get(sex, 0)]


def who_for(age, sex):
    """age: a part name's first letter (p, c, t, e; anything else is an adult); sex: "f", "m" or anything else."""
    return _WHO.get(age if age in AGE_WORD else "", _WHO[""])[{"f": 1, "m": 2}.get(sex, 0)]


def who_ages(ages, sex):
    """(1115) who a style made for these ages (ITEM_AGES' words) is for: "elder women", "girls", "women and girls"."""
    ages = set(ages)
    if len(ages) == 1:
        return who_for({a: k for k, a in AGE_OF.items()}.get(*ages, ""), sex)
    young = ages & {"toddler", "child"}
    if young and young == ages:
        return who_for("c", sex)
    return {"f": "women and girls", "m": "men and boys"}.get(sex, "everyone") if young else who_for("", sex)


def _found_in_name(find, x):
    """(1108) whether Find's words are in an item's name in the game's files, which its card doesn't show: from three
    letters, and only where they start or end a word there ("ep" is in "whitepink", and "7" in a pack's number)."""
    if len(find) < 3 or find.isdigit():
        return False
    name, words = re.sub(r"ep\d+", "", x["name"].lower()), tuple(re.findall(r"[a-z]{2,}", x["label"].lower()))
    edge = lambda i: i in (0, len(name)) or not (name[i - 1].isalpha() and name[i].isalpha()) or name.startswith(words, i)   # noqa: E731
    return any(edge(m.start()) or edge(m.start() + len(find)) for m in re.finditer("(?=%s)" % re.escape(find), name))


HAT_HAIR = re.compile(r"^([pctyae])([mfu])hairhat(?!.*_clone$)(.+)$")
# (1128) the game's 20 fire fighter helmets, whose materials name no picture to colour
NO_PICTURE = re.compile(r"hairhatfirefighter_")
# (stage 2) words in the names of the game's make-up, brows and facial hair, with the clothes' colours
MAKEUP_WORDS = sorted(set(CLOTHES_WORDS) | set("""makeup eye eyeliner liner shadow eyeshadow lip lips bright bushy tweased tweezed
combed thin thick goatee mustache moustache beard stubble sideburns chin cold mint glitter fade burgundy ice amber always
drenched pale very base cheeks hint of mauve plum gloss nude coral frost natural smoky shade soft deep hot berry wine
cherry rust peach dk lt vandyke twotone wispy""".split()), key=len, reverse=True)


# (1061) words in the names of the game's hats
HAT_WORDS = sorted("""animal cap brown green grey ball up baker boy beard genie big foot witch crown princess classic straw cowboy dome flat
fedora casual band fire fighter flamenco hat grad hard hot dog human statue night paper plantsim snow ear muffs sea captain sleeping mask
tour guide npc""".split(), key=len, reverse=True)
# (1171) and in the names of its hairstyles, and of its hats' own colours
HAIR_WORDS = sorted(set(HAT_WORDS) | set("""acorn tuck line bad bald ancient bangs banks barrette bean blonde bowl bow braid braids bun caesar camo center checker choppy close clown combed comb over corn rows crew crop curls cut foot vest
cute dark david deco delivery person dots dread dreads lock exterminator fabulous far east fast food faux hawk feather flip flower flowers fly french frontal fuzzy gardner gel get gibs good grass gwen gypsy hair halo
head heltmet helmet high hula kilt kimono knot leather light twist llama long low cp lunch server mail maroon mature medium meg mess messed messy mesh mid mob mod mohawk mop mullet myrtle navy neutral no orange page pageboy part pattern paws
peak perm pg pig pigtails pink pixie plaid plain pompadour pompodore pony ponytail poofs puff punk purple rave red ribbon rice rockabilly rocker rod rosettes round scott semi short side silver simple sixty skater slick spike spikey
stripes stubble surfer sweep swirl swoop tails tan taupe teen thin tiara tropical tuckin ultramarine up updo updoo vampire veil wave wedding white will wilt wreath yellow aqua artsy bananas black blue fargo fronds
crumplebottom propeller safari tricorn trucker villain visor magician maid panama bellhop beret bonnet bucket elf aviator hip""".split()), key=len, reverse=True)


def _hair_words(stem):
    """A hairstyle's name in the game's files, in words: 'dreadsbandmaroon' -> 'Dreads band maroon'."""
    text = _split_words(stem, HAIR_WORDS, True)
    return text[:1].upper() + text[1:]


# (1157) words that nearly always stand by themselves in these names: only a letter or two goes back on one ("dress es")
PLAIN_WORDS = frozenset("""long short top bottom shirt dress skirt pants jeans jacket coat sweater suit shorts sleeve sleeves sleeveless collar vest robe
belt boots shoes heels sandals tights leggings blouse gown tshirt tee vneck camo logo plaid school pajama pajamas pyjama pyjamas swimsuit bikini hair hat glasses formal casual
black white red blue green yellow orange purple pink brown grey gray gold silver navy teal dark light plain stripe stripes""".split())


_WORD_INDEX = {}   # a word list's id -> (the list, its words with UK_WORDS' own, its words by their first letter)


def _word_index(words):
    """A list of words ready to look up, worked out once for each list."""
    got = _WORD_INDEX.get(id(words))
    if not got or got[0] is not words:
        by = {}
        for w in words:
            by.setdefault(w[0], []).append(w)
        got = _WORD_INDEX[id(words)] = (words, set(words) | set(UK_WORDS), by)
    return got[1:]


def _rejoined(parts, known):
    """(1157) A name's pieces with the leftovers put back: a few letters beside a known word are more likely the rest of a longer word nobody
    listed ("lad y", "zip per", "sun glass es") than a word of their own. They go on the shorter neighbour, the one before where they're
    alike; PLAIN_WORDS only take an ending. A letter alone is only ever an ending too ("black n blue", "v shirt"), and a word of two letters
    is part of the leftover beside it ("no se")."""
    out = []
    for p in parts:   # (two-letter words beside a leftover are taken into it)
        loose = p.isalpha() and p not in known
        small = p.isalpha() and len(p) == 2 and p not in UK_WORDS and p != "up"
        if out and (loose and out[-1][2] or small and out[-1][1] and len(out[-1][0]) > 1):
            out[-1] = [out[-1][0] + p, True, False]
        else:
            out.append([p, loose, small and not loose])

    def takes(at, p, before):
        if not 0 <= at < len(out) or out[at][1] or not out[at][0].isalpha():
            return False
        w = out[at][0]
        if w in PLAIN_WORDS or w in UK_WORDS and w != "nite":   # ("gra-nite")
            return before and p in ("s", "es", "y", "ed", "er")
        if w not in known:   # (one put back together already)
            return before and len(p) < 3
        if len(p) < 3:
            return p in "sydrne" or len(p) == 2 if before else len(w) < 4 and (len(p) == 2 or w in ("and", "is"))
        return len(p) <= 4 or len(w) <= 4
    i = 0
    while i < len(out):
        p = out[i][0]
        near = [(len(out[k][0]), k) for k in (i - 1, i + 1) if out[i][1] and takes(k, p, k < i)]
        if near:
            i = min(min(near)[1], i)
            out[i:i + 2] = [[out[i][0] + out[i + 1][0], False, False]]
        i += 1
    return [x[0] for x in out]


SHORT_COST = {1: 1, 2: 1}
THING_COST = {1: 2, 2: 1.5, 3: 1, 4: 0.75}


def _split_words(text, words=None, rejoin=None, things=False):
    """'vnecklongsleeve' -> 'vneck long sleeve': split into known words (CLOTHES_WORDS unless given), letters between them
    kept together. (1133) The way that leaves fewest letters over, then has fewest words, then the longest first: taking the
    longest at each point made 'shortsleeve' "shorts leeve" and 'mandarin' "m and arin". (1146) Each scrap between words counts
    as three letters more, so a word that isn't known stays whole: 'journalist' isn't "journal is t". (1157) And what's left over goes back
    on the short word it was cut from (_rejoined): 'granite' isn't "gra night". Clothes only, unless rejoin says: in the make-up and accessory
    names a short piece means something ("eyeshadow n green", "pale s"). things (1180): the game's 7,000 names of objects are mostly words no list
    has, so there letters left over cost less than the short words that turn up inside them: 'canister' isn't "can ister"."""
    each, short = (0.25, THING_COST) if things else (1, SHORT_COST)
    known, by = _word_index(CLOTHES_WORDS if words is None else words)
    best = [((0, 0), [])] * (len(text) + 1)   # (from each letter on: (letters left over, words), the words)
    scrap = [None] * (len(text) + 1)          # (the same, starting with letters that aren't a known word)
    for i in range(len(text) - 1, -1, -1):
        (over, n), rest = best[i + 1]
        ways = [((over + 3 + each, n + 1), 0, [text[i]] + rest)]
        if scrap[i + 1]:
            (over, n), rest = scrap[i + 1]
            ways.append(((over + each, n), 0, [text[i] + rest[0]] + rest[1:]))
        cost, _, got = min(ways, key=lambda x: x[:2])
        scrap[i] = (cost, got)
        ways = [(cost, 0, got)]
        for w in by.get(text[i], ()):
            if text.startswith(w, i):
                (over, n), rest = best[i + len(w)]
                ways.append(((over + short.get(len(w), 0) + 2 * (w == "tshirt"), n + 1), -len(w), [w] + rest))   # ('smartshirt' isn't "smar t shirt"; two letters are as likely part of a word that isn't known)
        cost, _, got = min(ways, key=lambda x: x[:2])
        best[i] = (cost, got)
    out = [UK_WORDS.get(x, x) for x in (_rejoined(best[0][1], known) if (words is None if rejoin is None else rejoin) else best[0][1])]
    return " ".join(" ".join(out).replace("_", " ").split())


def _file_label(file):
    """A Downloads file's name, for a part in it whose own name says little (made in Studio: 's2t_beahair_hairponytaillong_2a5adc_s_0')."""
    stem = re.sub(r"(?i)^sims 2 tracker ", "", os.path.splitext(os.path.basename(file.replace("\\", "/")))[0])
    return stem[:1].upper() + stem[1:]


def _clothes_label(name):
    """'aftopvnecklongsleeve_orange' -> 'Vneck long sleeve, orange': the style's words (longest known word at each
    point, as _words) and its colour after the comma."""
    name = re.sub(r"^contest_[pctyae][mfu](?:body|top|bottom)", "contest_", name.lower())
    stem = PACK_TAG.sub("", CLOTHES_START.sub("", name).replace("_clone", ""))
    style, _, colour = stem.partition("_")

    split = _split_words
    text = split(style) or style or name
    if colour:
        text += ", " + re.sub(r"\s+", " ", split(re.sub(r"^body_", "", colour)))   # (962: "trenchcoat_body_tan" is "Trench coat, tan")
    return text[:1].upper() + text[1:]


WEAR_NAME = re.compile(r"[pctyaeu][mfu](body|top|bottom|hair)(.+)")


def wear_labels(names):
    """(1176) {a part's own name: it in plain words, as Make for the game's lists have it} for Scene's lists of clothes and hair, which split no
    words of their own. One not named as the game's are is left out, and shown as it is."""
    out = {}
    for name in names:
        plain = (name or "").lower().removeprefix("casie_")
        m = WEAR_NAME.fullmatch(plain)
        if m and m[1] == "hair":
            words = [x for x in PACK_TAG.sub("", m[2].removeprefix("hat") if HAT_HAIR.match(plain) else m[2]).removesuffix("_clone").split("_") if x]
            out[name] = (", ".join([_hair_words(words[0]) + (" hat" if HAT_HAIR.match(plain) and not words[0].endswith("hat") else "")] + [_hair_words(x).lower() for x in words[1:]])
                         if words else name)
        elif m:
            out[name] = _clothes_label(plain)
    return out


def _painting_of(src, model):
    """(Phase 6) {"painting": furniture.picture_box's} for one of the game's paintings a photo can go in
    (furniture.PAINTINGS): its picture part, where that is in its texture and which way up; {} for other furniture."""
    from studio import furniture
    if model not in furniture.PAINTINGS:
        return {}
    got = furniture.picture_box(src, model)
    if got is None:   # (its meshes not found: the whole texture, upright)
        k = next((i for i, p in enumerate(furniture.parts(src, model)) if p["subset"] == furniture.PAINTINGS[model][0]), 0)
        got = {"part": k, "box": [0, 0, 1, 1], "turn": 0, "mirror": False}
    return {"painting": got}


def _covering_source(planner, install):
    """(Phase 6) coverings.GameSource for the 3D files' index and the game's Catalog packages, kept as
    _furniture_source keeps its own."""
    from studio import coverings
    with _lock:
        got = getattr(planner, "_s2t_coverings", None)
        if got and got[0] is planner.install.idx and got[1] == install:
            return got[2]
    src = coverings.GameSource(planner, coverings.catalogue_files(install))
    with _lock:
        planner._s2t_coverings = (planner.install.idx, install, src)
    return src


def _covering_size(body):
    """A wall or floor's texture size from a request ("tsize": "size" is the preview's): None (the kind's first) or [width, height]; Bad for anything else."""
    v = body.get("tsize")
    if v is None:
        return None
    if not isinstance(v, list) or len(v) != 2 or not all(type(x) is int for x in v):
        raise Bad("bad request")
    return tuple(v)


def _furniture_source(planner, install):
    """furniture.GameSource for the 3D files' index and this install's Catalog packages, kept on the planner while
    both are the same (as _recolour_source)."""
    from studio import furniture
    with _lock:
        got = getattr(planner, "_s2t_furniture", None)
        if got and got[0] is planner.install.idx and got[1] == install:
            return got[2]
    src = furniture.GameSource(planner, furniture.materials_files(install))
    with _lock:
        planner._s2t_furniture = (planner.install.idx, install, src)
    return src


def _makeup_source(planner, install):
    """makeup.GameSource for this install, kept on the planner while its index and the install are the same."""
    from studio import makeup, savedsim
    with _lock:
        got = getattr(planner, "_s2t_makeup", None)
        if got and got[0] is planner.install.idx and got[1] == install:
            return got[2]
    src = makeup.GameSource(install, planner.tex, savedsim.bins_files(install))
    with _lock:
        planner._s2t_makeup = (planner.install.idx, install, src)
    return src


def _accessory_source(planner, install):
    """accessories.GameSource for this install, kept as _makeup_source keeps its own."""
    from studio import accessories, savedsim
    with _lock:
        got = getattr(planner, "_s2t_accessories", None)
        if got and got[0] is planner.install.idx and got[1] == install:
            return got[2]
    src = accessories.GameSource(install, planner.tex, savedsim.bins_files(install))
    with _lock:
        planner._s2t_accessories = (planner.install.idx, install, src)
    return src


ACCESSORY_WORDS = sorted(set(CLOTHES_WORDS) | set("""eyeglasses sunglasses glasses goggles rave snorkel monocle patch earring
bracelet bangle necklace ring rings nose stud studs septum lip eyebrow clip frame noframe aviator thin rims rim
designer retro hip more even shell beaded beads watch cuff band gem gems pearl pearls hoop hoops chain silver gold
gem tortoiseshell tortoise jade ruby diamond lens lenses""".split()), key=len, reverse=True)


def _pet_source(planner, install):
    """petcoats.GameSource for this install, kept as _makeup_source keeps its own."""
    from studio import petcoats, savedsim
    with _lock:
        got = getattr(planner, "_s2t_pets", None)
        if got and got[0] is planner.install.idx and got[1] == install:
            return got[2]
    src = petcoats.GameSource(install, planner.tex, savedsim.bins_files(install))
    with _lock:
        planner._s2t_pets = (planner.install.idx, install, src)
    return src


def _accessory_error():
    """(Phase 4b) The errors glasses, jewellery, (group 3) skin tones and (group 4) hairstyles give, for an except
    clause."""
    from studio import accessories, coverings, hairstyles, petcoats, skins
    return (accessories.AccessoryError, skins.SkinError, hairstyles.HairstyleError, coverings.CoveringError, petcoats.PetError)


def _hair_source(planner, install):
    """hairstyles.GameSource for this install, kept as _skin_source keeps its own."""
    from studio import hairstyles, savedsim
    with _lock:
        got = getattr(planner, "_s2t_hairstyles", None)
        if got and got[0] is planner.install.idx and got[1] == install:
            return got[2]
    src = hairstyles.GameSource(planner.install, planner.tex, savedsim.bins_files(install), hairstyles.scene_files(install))
    with _lock:
        planner._s2t_hairstyles = (planner.install.idx, install, src)
    return src


def _hair_fits(spec):
    """(face-on, side): the photo Sim's kept hair outlines a hairstyle is made to (each look.hair's "fit"), or None."""
    fits = [x["fit"] for x in ((spec.get("look") or {}).get("hair") or []) if isinstance(x, dict) and x.get("fit")]
    lo, hi = HAIRSTYLE_TURN
    front = min((x for x in fits if abs(x["turn"]) < lo), key=lambda x: abs(x["turn"]), default=None)
    side = max((x for x in fits if abs(x["turn"]) >= hi), key=lambda x: abs(x["turn"]), default=None)
    return front, side


def _hairstyle_sim(h, body):
    """(Phase 4b group 4) The photo Sim a hairstyle is made for (body "sim", their id), as photo_sims lists it, with
    their age and sex as the 3D faces take them; Bad if there's no such Sim or they wear another style."""
    sid = body.get("sim")
    if not isinstance(sid, str) or not re.fullmatch(r"[0-9a-f]{16}", sid):
        raise Bad("bad request")
    sim = next((x for x in _scenes(h).photo_sims()["sims"] if x.get("id") == sid), None)
    if sim is None or sim.get("style") != body.get("key") or not any(_hair_fits(sim)):
        raise Bad("bad request")
    age = AGES.get(sim.get("age") or "Adult")
    if age is None or sim.get("sex") not in ("f", "m"):
        raise Bad("bad request")
    return sim, age, sim["sex"]


def hairstyle_steps(planner, age, sex, key, spec, downloads=None):
    """(Phase 4b group 4) How a hairstyle is reshaped to the photo Sim's kept outlines: the face-on one's shape
    (hair_shape_fit), then the side one's, made in its own view after the first. ([{"shape", "turn", "mid"}] for each
    that brought the outline closer, {"front": [before, after], "side": [...]}: how closely the outline matches each
    photo's hair). The steps are all a shared hairstyle carries (never the photo)."""
    steps, scores, move = [], {}, None
    for name, fit in zip(("front", "side"), _hair_fits(spec)):
        if fit is None:
            continue
        photo, known = base64.b64decode(fit["hair"]), base64.b64decode(fit["known"])
        turn, mid = float(fit["turn"]), [float(m) for m in fit["mid"]]
        got = hair_shape_fit(planner, age, sex, key, fit["box"], photo, known, downloads, turn=turn, mid=tuple(mid), start=move)
        scores[name] = [got["before"], got["after"]]
        if got["shape"]:
            steps.append({"shape": got["shape"], "turn": round(turn, 4), "mid": [round(m, 4) for m in mid]})
            move = steps_move(planner, age, sex, steps)
    return steps, scores


def steps_move(planner, age, sex, steps):
    """The steps (hairstyle_steps') as one move of the mesh's points, or None for none."""
    moves = [turned_reshape(s["shape"], _turned_profile(planner, age, sex, s["turn"], tuple(s["mid"])), s["turn"], tuple(s["mid"])) for s in steps]
    moves = [m for m in moves if m]
    if not moves:
        return None

    def move(V):
        for m in moves:
            V = m(V)
        return V
    return move


def _hair_recipe(r):
    """A hairstyle's recipe as it's kept and shared: {"age", "sex", "steps"} (hairstyle_steps'). Bad otherwise."""
    num = lambda v, lim: type(v) in (int, float) and math.isfinite(v) and abs(v) <= lim   # noqa: E731
    if not (isinstance(r, dict) and set(r) == {"age", "sex", "steps"} and r["age"] in AGES and r["sex"] in ("f", "m")
            and isinstance(r["steps"], list) and len(r["steps"]) <= 2):
        raise Bad("bad request")
    for s in r["steps"]:
        if not (isinstance(s, dict) and set(s) == {"shape", "turn", "mid"} and isinstance(s["shape"], list)
                and len(s["shape"]) == 1 + 2 * HAIR_SHAPE_K and all(num(v, 0.5) for v in s["shape"])
                and num(s["turn"], math.pi) and isinstance(s["mid"], list) and len(s["mid"]) == 2 and all(num(m, 10) for m in s["mid"])):
            raise Bad("bad request")
    return r


def _hair_tag(steps):
    return hashlib.sha256(json.dumps(steps, sort_keys=True).encode()).hexdigest()[:8]


HAIRSTYLE_VIEW = 3   # (each outline cell drawn as 3 x 3 pixels)


def hairstyle_views(planner, age, sex, key, spec, move, downloads=None):
    """[(index, (w, h, rgba))]: for each kept outline (face on, then side), a picture of the photo's hair (light), the
    game's style (mid) and the made one (dark) where they cover it, over the photo's part of the picture."""
    with planner.__dict__.setdefault("_work", threading.Lock()):
        if downloads:
            planner.install.ready(downloads)
        mname = planner._hair_materials(key)[0]
        hm = planner._mesh(mname[:-len("_tslocator_gmdc")]) if mname else None
        if not (hm and hm.v and hm.t):
            raise Bad("that hairstyle's mesh couldn't be read")
        head = _head_meshes(planner, age, sex)
        moved = move(hm.v) if move else hm.v
        out = []
        for n, fit in enumerate(_hair_fits(spec)):
            if fit is None:
                continue
            photo, known = base64.b64decode(fit["hair"]), base64.b64decode(fit["known"])
            turn, mid, box = fit["turn"], tuple(fit["mid"]), tuple(fit["box"])
            game = hair_outline(hm.v, hm.t, box, head=head, turn=turn, mid=mid)
            made = hair_outline(moved, hm.t, box, head=head, turn=turn, mid=mid)
            G, s = HAIR_GRID, HAIRSTYLE_VIEW
            on = lambda b, i: (b[i >> 3] >> (i & 7)) & 1   # noqa: E731
            px = bytearray(G * s * G * s * 4)
            for j in range(G):
                for i in range(G):
                    c = j * G + i
                    col = (52, 58, 70) if on(made, c) else (120, 140, 175) if on(game, c) else (226, 214, 190) if on(photo, c) \
                        else (238, 238, 238) if on(known, c) else (200, 200, 200)
                    for y in range(s):
                        row = ((j * s + y) * G * s + i * s) * 4
                        for x in range(s):
                            px[row + 4 * x:row + 4 * x + 4] = bytes(col) + b"\xff"
            out.append((n, (G * s, G * s, bytes(px))))
        return out


def _skin_source(planner, install):
    """skins.GameSource for this install, kept as _accessory_source keeps its own."""
    from studio import skins
    with _lock:
        got = getattr(planner, "_s2t_skins", None)
        if got and got[0] is planner.install.idx and got[1] == install:
            return got[2]
    src = skins.GameSource(install, planner.tex)
    with _lock:
        planner._s2t_skins = (planner.install.idx, install, src)
    return src


def _skin_genetic(body, src, target):
    """(owner, 13 Dec) The genetic value the player chose: "off" (Not genetic, 0, the default) or "scale" (On the
    scale, from the tone's darkness). Bad for anything else."""
    from studio import skins
    g = body.get("genetic", "off")
    if g not in ("off", "scale"):
        raise Bad("bad request")
    return skins.genetic_on_scale(src, target) if g == "scale" else 0.0


def _skin_colour(target):
    """A skin tone's one colour, from the recipe the page sends (its first picture's even colour)."""
    from studio import skins
    c = target if isinstance(target, tuple) else _main_colour(target)
    if c is None:
        raise skins.SkinError("a skin tone is one colour")
    return c


def _accessory_label(props):
    """'afaccessoryeyeglassesaviatorframe_black' -> 'Eyeglasses aviator frame, black'."""
    stem = re.sub(r"^[a-z]{1,2}acc(?:essory)?_?", "", str(props.get("name", "")).lower())
    words = [x for x in stem.split("_") if x and not re.fullmatch(r"ep\d+", x)]
    text = ", ".join(_split_words(x, ACCESSORY_WORDS).lower() for x in words) or "accessory"
    text = re.sub(r"^([lr]) ", lambda m: "left " if m.group(1) == "l" else "right ", text)   # (the packs' left- and right-hand pieces)
    text = text.replace("evenmore", "even more").replace("noframe", "rimless")
    return text[:1].upper() + text[1:]


def _makeup_label(props):
    """'uuface_browbushy_black' -> 'Bushy, black'; a lipstick or other make-up by the name 3D faces' table gives it."""
    from studio import makeup
    kind = makeup.kind_of(props)
    name = str(props.get("name", "")).lower()
    stem = re.sub(r"^uuface_?", "", name)
    for k in ("lip_", "lip", "makeup", "eyeshadown", "eyeshadow", "eyeshade", "brow", "eye_"):
        if stem.startswith(k) and len(stem) > len(k):
            stem = stem[len(k):].lstrip("_")
            break
    words = [x for x in stem.split("_") if x and not re.fullmatch(r"ep\d+", x)]
    text = ", ".join(_split_words(x, MAKEUP_WORDS).replace("dk ", "dark ").replace("lt ", "light ").replace("vandyke", "Van Dyke")
                     .replace("twotone", "two-tone").replace("gray", "grey") for x in words)
    if not text or stem == "makeup" or text.isdigit():
        text = kind["what"] + (" " + text if text.isdigit() else "")   # ('uuface_makeup2': "Blush 2")
    return text[:1].upper() + text[1:]


def _make_target(kind, body):
    """The recipe a request gives, as _make_recipe; hairstyles (Phase 4b group 4) have none from the page (their shape
    is the photo Sim's) but carry their steps when shared (_hair_recipe)."""
    if kind == "hairstyles":
        return _hair_recipe(body["recipe"]) if body.get("recipe") is not None else None
    return _make_recipe(body.get("recipe"))


def _make_args(body):
    """(kind, key or model) from a request; Bad if they aren't one."""
    kind, key = body.get("kind"), body.get("key")
    if kind not in MAKE_KINDS or not isinstance(key, str) or not (MODEL_NAME if kind == "furniture" else SKIN_KEY if kind == "skins" else COVER_KEY if kind == "walls" else PART_KEY).fullmatch(key):
        raise Bad("bad request")
    return kind, key


def _make_recipe(v):
    """A recipe as the page sends it (a colour "#rrggbb", or {"textures": [...]} with each layer a PNG data URL), as
    paint.recipe_from takes it; Bad for anything not in that form (recipe_from then checks what's in it)."""
    if isinstance(v, str) and HEX_COLOUR.fullmatch(v):
        return tuple(int(v[k:k + 2], 16) for k in (1, 3, 5))
    if not isinstance(v, dict) or set(v) != {"textures"} or not isinstance(v["textures"], list) or len(v["textures"]) > 16:
        raise Bad("bad request")
    out = []
    for r in v["textures"]:
        if r == "keep":
            out.append(r)
            continue
        if not isinstance(r, dict):
            raise Bad("bad request")
        r = dict(r)
        for c in ("colour", "second"):
            if isinstance(r.get(c), str):
                if not HEX_COLOUR.fullmatch(r[c]):
                    raise Bad("bad request")
                r[c] = [int(r[c][k:k + 2], 16) for k in (1, 3, 5)]
        if r.get("layer") is not None:
            lay = r["layer"]
            if not isinstance(lay, str) or not lay.startswith(DATA_PNG) or len(lay) > MAX_LAYER:
                raise Bad("bad request")
            try:
                r["layer"] = base64.b64decode(lay[len(DATA_PNG):], validate=True)
            except (ValueError, TypeError):
                raise Bad("bad request") from None
        out.append(r)
    return {"textures": out}


def _make_ready(h, sc, hood, doing):
    """(planner, install, MadeFolder) or {"error"}, as _recolour_ready."""
    return _recolour_ready(h, sc, hood, doing)


def photo_sims_wearing(h, sc, body):
    """(Phase 5, P8) {"wearing": {file: [{"name", "what"}]}}: the photo Sims whose hairstyle or everyday clothes come
    from one of these Downloads files (relative to `folder`). Read only. Answered only once the game's 3D files are
    read (it never starts the reading): before that, {"wearing": {}, "unknown": True}."""
    folder, files = body.get("folder"), body.get("files")
    if not isinstance(folder, str) or not folder or not isinstance(files, list) or len(files) > 500 or not all(isinstance(f, str) for f in files):
        raise Bad("bad request")
    planner = h._get_planner()
    if planner.status() != "ready":
        return {"wearing": {}, "unknown": True}
    want = {os.path.normcase(os.path.abspath(os.path.join(folder, f))): f for f in files}
    idx = planner.install.idx
    out = {}
    for sim in sc.photo_sims()["sims"]:
        for field, table, what in (("style", "gzps", "hair"), ("outfit", "outfits", "clothes"), ("bottom", "outfits", "clothes")):
            v = idx.get(table, {}).get(sim.get(field) or "")
            pkgs = idx.get("pkgs") or []
            f = want.get(os.path.normcase(os.path.abspath(pkgs[v[1]]))) if v and isinstance(v[1], int) and 0 <= v[1] < len(pkgs) else None   # (628)
            if f and {"name": sim.get("name") or "A photo Sim", "what": what} not in out.get(f, []):
                out.setdefault(f, []).append({"name": sim.get("name") or "A photo Sim", "what": what})
    return {"wearing": out}


def make_items(h, sc, qs):
    """{"items": [{"key", "label", "who", "file", "what", "name"}], "total"}: what can be started from for a kind, the game's
    and (hair and clothes) Downloads', matching `find`, at most MAKE_LIST_MAX."""
    import face3d
    kind, find = qs.get("kind", [""])[0], qs.get("find", [""])[0][:60].strip().lower()
    if kind not in MAKE_KINDS:
        raise Bad("bad request")
    got = _make_ready(h, sc, qs.get("hood", [""])[0], "list them")
    if isinstance(got, dict):
        return got
    planner, install, made = got
    if kind == "hairstyles":   # (Phase 4b group 4: each photo Sim's hairstyle with the outlines kept from their photos)
        out = []
        for sim in _scenes(h).photo_sims()["sims"]:
            key, (front, side) = sim.get("style"), _hair_fits(sim)
            if not key or key not in planner.install.idx.get("gzps", {}) or not (front or side):
                continue
            views = " and ".join(w for w, x in (("face on", front), ("side", side)) if x)
            out.append({"key": key, "label": "%s's hairstyle" % sim.get("name", "A photo Sim"), "who": {"f": "women", "m": "men"}.get(sim.get("sex"), ""),
                        "file": "", "what": "hairstyle, made to the photo " + views, "name": sim.get("sname") or "", "sim": sim["id"]})
        items = [x for x in out if not find or any(find in x[f].lower() for f in ("label", "name", "who"))]
        return {"items": items[:MAKE_LIST_MAX], "total": len(items)}
    waiting = False
    if kind in ("hair", "clothes") and qs.get("from", [""])[0] == "downloads":   # (1071: a file just added is in the list, not only once something is drawn)
        lock = planner.__dict__.setdefault("_work", threading.Lock())
        # (1110: a long 3D job holds this: with a list to give already, it's given after a moment, and the page asks again)
        if lock.acquire(timeout=1.5 if planner.install.idx else -1):
            try:
                planner.install.ready(made.downloads)
            finally:
                lock.release()
        else:
            waiting = True
    cache, lists = _cache(planner).setdefault("make_items", {}), _cache(planner)
    if lists.get("make_items_from") is not planner.install.idx:   # (Downloads has changed: its hair and clothes listed again)
        lists["make_items_from"] = planner.install.idx
        for k in ("hair", "clothes"):
            cache.pop(k, None)
    if kind not in cache:
        out = []
        if kind == "hair":
            # (1101: the game has up to three more copies of some styles with no catalogue entry, and other styles only so: a colour can't be
            # made from one, so those are left out. Not told by the hidden flag, which work hats have too, and they can be coloured)
            catalogue = _recolour_source(planner, install).catalogue
            unlisted = lambda k, v: not _is_cc(planner, v[1]) and catalogue(k) is None   # noqa: E731
            best, worn = {}, {}   # (1090: worn: a part for each age a style is made for, for the Age filter; one entry stands for them all)
            for p in planner._hair_db()["parts"]:
                v = planner.install.idx["gzps"].get(p["key"])
                if not v or p["clone"] or p["name"].startswith("casie_") or unlisted(p["key"], v):
                    continue
                file = _cc_file(planner, v[1], made.downloads)
                k = (p["sex"], p["stem"], p["colour"], file)
                rank = (bool(p["ages"] & 8), p["ages"])
                for a in _ages_in(p["ages"]):
                    worn.setdefault(k, {}).setdefault(a, p["key"])
                if k not in best or rank > best[k][0]:
                    best[k] = (rank, p, file)
            for (sex, stem, colour, file), (_, p, _f) in best.items():
                out.append({"key": p["key"], "label": "%s, %s" % (_hair_words(stem), colour), "who": {"f": "women", "m": "men"}.get(sex, "everyone"),
                            "file": file, "what": "hair", "name": p["name"], "sex": sex, "by_age": {**worn.get((sex, stem, colour, file), {}), **dict.fromkeys(_ages_in(p["ages"]), p["key"])}})
            # (941: and those of the game's that list leaves out by how they're named, Caesar bald among them; a bare head has no hair to colour)
            more, listed = {}, {re.sub(r"^.", "", p["name"]) for _, p, _f in best.values()}
            listed_cc = {p["name"] for p in planner._hair_db()["parts"] if not p["name"].startswith("casie_")}   # (their other ages)
            for p in photo_hair_db(planner)["parts"]:
                m = re.match(r"[a-z]([mfu])hair(?!.*_clone$|bald_bare)([a-z\d]+(?:_[a-z\d]+)*?)(?:_ep\d+)?_([a-z]+)$", p["name"])
                if m and not p["cc"] and p["name"][1:] not in listed and not HAT_HAIR.match(p["name"]) and catalogue(p["key"]):   # (hats have entries of their own, below)
                    rank, k = (bool(p["ages"] & 8), p["ages"]), m.groups()
                    for a in _ages_in(p["ages"]):
                        worn.setdefault(k, {}).setdefault(a, p["key"])
                    if k not in more or rank > more[k][0]:
                        more[k] = (rank, p)
            # (1089: Downloads' hair that isn't named as the game's is, a colour made in Studio among it: by its own fields, one entry for each
            # style and colour in a file, named after the file)
            shown, other = {x["key"] for x in out}, {}
            for p in photo_hair_db(planner)["parts"]:
                if p["cc"] and p["key"] not in shown and p["name"] not in listed_cc:
                    file = _cc_file(planner, planner.install.idx["gzps"][p["key"]][1], made.downloads)
                    k, rank = (file, p["sex"], p["colour"], p["fam"]), (bool(p["ages"] & 8), p["ages"])
                    for a in _ages_in(p["ages"]):
                        worn.setdefault(k, {}).setdefault(a, p["key"])
                    if k not in other or rank > other[k][0]:
                        other[k] = (rank, p, file)
            for k, (_, p, file) in other.items():
                out.append({"key": p["key"], "label": (_file_label(file) or p["name"]) + (", " + p["colour"] if p["colour"] else ""), "who": {"f": "women", "m": "men"}.get(p["sex"], "everyone"),
                            "file": file, "what": "hair", "name": p["name"], "sex": p["sex"], "by_age": {**worn.get(k, {}), **dict.fromkeys(_ages_in(p["ages"]), p["key"])}})
            # (1133: and hats, and the game's other hidden styles, made in Studio, which that list leaves out: told by the name Studio gives a part)
            hats_made = {}
            for key, v in planner.install.idx["gzps"].items():
                if (v[0] or "").startswith("s2t_") and _is_cc(planner, v[1]) and key not in shown and key not in photo_hair_db(planner)["by_key"]:
                    file, sex = _cc_file(planner, v[1], made.downloads), {1: "f", 2: "m"}.get((v[7] if len(v) > 7 else 0) or 0, "u")
                    colour, ages = _HAIR_COLOURS.get(v[8] if len(v) > 8 else "") or "", v[3] or 0
                    k, rank = (file, sex, colour), (bool(ages & 8), ages)
                    for a in _ages_in(ages):
                        worn.setdefault(k, {}).setdefault(a, key)
                    if k not in hats_made or rank > hats_made[k][0]:
                        hats_made[k] = (rank, key, v[0], ages)
            for k, (_, key, name, ages) in hats_made.items():
                file, sex, colour = k
                out.append({"key": key, "label": (_file_label(file) or name) + (", " + colour if colour else ""), "who": "", "file": file, "what": "hair", "name": name, "sex": sex,
                            "by_age": {**worn.get(k, {}), **dict.fromkeys(_ages_in(ages), key)}})
            for (sex, stem, colour), (_, p) in more.items():
                if (sex, stem.replace("_", ""), colour, "") in best:
                    continue
                out.append({"key": p["key"], "label": "%s, %s" % (_hair_words(stem), colour), "who": {"f": "women", "m": "men"}.get(sex, "everyone"),
                            "file": "", "what": "hair", "name": p["name"], "sex": sex, "by_age": {**worn.get((sex, stem, colour), {}), **dict.fromkeys(_ages_in(p["ages"]), p["key"])}})
            # (hat hairstyles, which 3D faces' hair list leaves out: one entry a name, the hat's colour and the hair's)
            hats = {}
            for k, v in planner.install.idx["gzps"].items():
                m = HAT_HAIR.match(v[0] or "")
                if not m or NO_PICTURE.search(v[0]) or unlisted(k, v) or (v[0] in hats and (v[3] or 0) <= (hats[v[0]][1][3] or 0)):
                    continue
                hats[v[0]] = (k, v, m)
            for name, (k, v, m) in hats.items():
                words = [x for x in m.group(3).split("_") if x and not re.fullmatch(r"ep\d+", x)] or ["hat"]
                hair_colour = words.pop() if len(words) > 1 and words[-1] in HAIR_COLOURS else ""
                style = _split_words(PACK_TAG.sub("", words[0]) or words[0], HAIR_WORDS, True).replace("npc", "uniform")   # (1061: "ballcapupep3")
                label = ", ".join([style[:1].upper() + style[1:] + ("" if style.endswith("hat") else " hat")] + [UK_WORDS.get(x) or _hair_words(x).lower() for x in words[1:]] + ([hair_colour + " hair"] if hair_colour else []))
                out.append({"key": k, "label": label,
                            "who": who_for(m.group(1), m.group(2)), "file": _cc_file(planner, v[1], made.downloads),
                            "what": "hair", "name": name, "age": AGE_OF.get(m.group(1), "adult"), "for": for_of(m.group(2))})
        elif kind == "clothes":
            for k, v in planner.install.idx.get("outfits", {}).items():
                name, ages, gender, part, flags = v[0], v[2] or 0, v[3] or 0, v[5], v[6] or 0
                if part not in CLOTHES_WORD or flags & 1 or name.startswith("casie_") and not _is_cc(planner, v[1]) or face3d.OUTFIT_BAD.search(name):   # (Downloads' are often named so)
                    continue
                name = name[6:] if name.startswith("casie_") else name
                m = CLOTHES_START.match(name.lower())
                sex = {1: "f", 2: "m"}.get(gender)
                who = who_for(m.group(1) if m else "", sex)
                file = _cc_file(planner, v[1], made.downloads)
                out.append({"key": k, "label": name.startswith("s2t_") and _file_label(file) or _clothes_label(name), "who": who, "file": file,
                            "what": CLOTHES_WORD[part], "name": name, "age": AGE_OF.get(m.group(1) if m else "", "adult"), "for": for_of(sex)})
        elif kind == "skins":   # (Phase 4b group 3: the game's four tones, to start from; each with its face's colour)
            from studio import recolour, skins
            ssrc = _skin_source(planner, install)
            for fam, (name, genetic, parts) in sorted(ssrc.tones().items()):
                try:
                    colour = "#%02x%02x%02x" % tuple(recolour.rgb(skins.face_lab(ssrc, fam)))
                except skins.SkinError:
                    continue
                out.append({"key": fam, "label": name or "Skin tone", "who": "everyone", "file": "", "what": "skin tone",
                            "name": name, "colour": colour})
        elif kind == "walls":   # (Phase 6: the game's walls and floors, to start from)
            from studio import coverings
            for k, props in _covering_source(planner, install).items().items():
                out.append({"key": k, "label": str(props.get("name") or props.get("material")), "who": "", "file": "",
                            "what": OUTDOORS.get(coverings.kind_of(props), coverings.kind_of(props)),
                            "name": str(props.get("material") or props.get("texturetop") or props.get("texturetname") or props.get("rail") or "")})
        elif kind == "pets":   # (8.47)
            for k, c in _pet_source(planner, install).coats().items():
                out.append({"key": k, "label": re.sub(r"^(dk|lt|med|blue)", lambda m: {"dk": "dark ", "lt": "light ", "med": "medium ", "blue": "blue-"}[m.group(1)], c["name"]).capitalize(), "who": c["animal"], "file": "",
                            "what": "coat for " + c["animal"], "name": c["name"]})
        elif kind == "accessories":   # (Phase 4b: the game's glasses and jewellery)
            from studio import accessories
            for k, (_, props, _) in _accessory_source(planner, install).makeable().items():
                sex = {1: "f", 2: "m"}.get(props.get("gender"))
                who = who_for(str(props.get("name", ""))[:1], sex)
                out.append({"key": k, "label": _accessory_label(props), "who": who, "file": "", "what": accessories.kind_of(props),
                            "name": props.get("name", ""), "age": AGE_OF.get(str(props.get("name", ""))[:1], "adult"), "for": for_of(sex)})
        elif kind in OVERLAY_KINDS:
            from studio import makeup
            src = _makeup_source(planner, install)
            seen = {}
            for k, (_, props, _) in sorted(src.items().items(), key=lambda kv: str(kv[1][1].get("name"))):
                who = {2: "men", 1: "women"}.get(props.get("gender"), "everyone")
                what, label = makeup.kind_of(props)["what"], _makeup_label(props)
                if (what == "eye colour") != (kind == "eyes"):
                    continue
                seen[(what, label)] = n = seen.get((what, label), 0) + 1
                out.append({"key": k, "label": label + (" %d" % n if n > 1 else ""), "who": who, "file": "", "what": what,
                            "name": props.get("name", "")})   # (two of the game's eyeshadows are both burgundy: "Burgundy 2")
        else:
            from studio import furniture
            src = _furniture_source(planner, install)
            for model in src.models():
                if MODEL_NAME.fullmatch(model) and furniture.parts(src, model):
                    out.append({"key": model, "label": _words(model[:-len("_cres")]), "who": "", "file": "", "what": "furniture", "name": model})
        for x in out:
            if "by_age" in x:   # (1115)
                x["who"] = who_ages(x["by_age"], x["sex"])
        if kind != "skins":   # (skins keep the game's order, lightest first)
            out.sort(key=lambda x: (bool(x["file"]), x["what"] if kind in OVERLAY_KINDS + ("accessories", "walls") else "", x["label"].lower(), x["who"]))
        cache[kind] = out
    pool = cache[kind]
    if kind == "furniture" and qs.get("only", [""])[0] == "paintings":   # (Phase 6: the paintings a photo can go in)
        from studio import furniture
        pool = sorted(({**x, "label": furniture.PAINTINGS[x["key"]][1], "what": "painting"} for x in pool
                       if x["key"] in furniture.PAINTINGS), key=lambda x: x["label"].lower())
    if kind == "walls":   # (8.47: roofs, fences and ground have a card of their own)
        outside = qs.get("only", [""])[0] == "outdoors"
        pool = [x for x in pool if (x["what"] in OUTDOORS.values()) == outside]
    if qs.get("only", [""])[0] == "shapes":   # (8.47: the game's own that Create-a-Sim lists, to change the shape of)
        src = _hair_source(planner, install) if kind != "accessories" else _accessory_source(planner, install)
        pool = [x for x in pool if not x["file"] and src.catalogue(x["key"])]
    # (1071) the tab chosen, before the list is cut short: the game's own come first, so Downloads' were never reached
    if qs.get("from", [""])[0] in ("game", "downloads"):
        pool = [x for x in pool if bool(x["file"]) == (qs["from"][0] == "downloads")]
    # (8.37, item 47) the Age and Kind filters beside Find, applied before the list is cut short
    age, what = qs.get("age", [""])[0], qs.get("what", [""])[0][:40]
    whats = sorted({x["what"] for x in pool if x.get("what")})
    aged = lambda x: x.get("by_age") or [x.get("age")]   # noqa: E731
    seen = {a for x in pool for a in aged(x)}
    ages = [a for a in ITEM_AGES if a in seen]
    # (1039: a file name's pack number, as in ep7, shows nowhere, so Find with 7 gave styles with no 7 to be seen)
    # (1061: nor do the other digits of its name in the game's files, so digits by themselves aren't looked for in it. 1087: "ballcapupep3" too)
    shown = lambda x: "\n".join([x["label"], x["file"], x["who"]]).lower()   # noqa: E731
    items = [x for x in pool if (not find or find in shown(x) or _found_in_name(find, x))
             and (not age or age in aged(x)) and (not what or x.get("what") == what)]
    # (1090: an age chosen starts from that age's own part: a style's children's version may be a family of its own, which the adults' wouldn't recolour)
    sent = [{**{f: v for f, v in x.items() if f not in ("by_age", "sex")}, "key": x.get("by_age", {}).get(age, x["key"]),
             **({"who": who_ages([age], x["sex"])} if age and "by_age" in x else {})} for x in items[:MAKE_LIST_MAX]]
    return {**({"waiting": True} if waiting else {}), "items": sent, "total": len(items), "whats": whats if len(whats) > 1 else [], "ages": ages if len(ages) > 1 else []}


def _tids(planner, name):
    """The ids the page's 3D view may know a texture by (outfits' layers, hair, furniture)."""
    return [planner._tid(k, name) for k in ("t", "h", "ob")]


def make_plan(h, sc, body):
    """What a thing is made of, for the page: {"kind", "textures": [{"label", "tids"}], "ages", "sex", "what",
    "colours" (furniture: the game's colours for each part)}."""
    from studio import furniture, recolour
    kind, key = _make_args(body)
    got = _make_ready(h, sc, body.get("hood", ""), "start from that")
    if isinstance(got, dict):
        return got
    planner, install, _ = got
    if kind == "hairstyles":   # (Phase 4b group 4)
        from studio import hairstyles, recolour
        sim, age, sex = _hairstyle_sim(h, body)
        hsrc = _hair_source(planner, install)
        try:
            ch = hairstyles.chain(hsrc, key)
            cols = hairstyles.colours(hsrc, key, ch)
        except hairstyles.HairstyleError as e:
            return {"error": "Couldn't start from that: %s." % e}
        front, side = _hair_fits(sim)
        return {"kind": kind, "what": "hairstyle", "sex": sex, "ages": [], "textures": [], "parts": len(cols),
                "colours": [str(recolour.props_of(it).get("name", "")) for _k, it, _r in cols], "views": [bool(front), bool(side)],
                "tested": HAIRSTYLES_IN_GAME, "from": sim.get("sname") or "the game's hairstyle"}
    if kind == "skins":   # (Phase 4b group 3)
        from studio import skins
        ssrc = _skin_source(planner, install)
        try:
            pl = skins.plan(ssrc, key)
        except skins.SkinError as e:
            return {"error": "Couldn't start from that: %s." % e}
        return {"kind": kind, "what": "skin tone", "sex": "f", "ages": ["Baby", "Toddler", "Child", "Teen", "Adult", "Elder"],
                "textures": [{"label": "skin", "tids": [], "size": _size_of(ssrc, pl["face"])}], "parts": len(pl["parts"]),
                "tested": SKINS_IN_GAME, "from": pl["name"]}
    if kind == "walls":   # (Phase 6: a wall or floor, its texture at the size the player picks)
        from studio import coverings
        try:
            pl = coverings.plan(_covering_source(planner, install), key, _covering_size(body))
        except coverings.CoveringError as e:
            return {"error": "Couldn't start from that: %s." % e}
        csrc = _covering_source(planner, install)
        texs = [{"label": x["label"], "tids": [], "size": _size_of(csrc, x["texture"])} for x in pl["textures"]] if pl["what"] == "fence" \
            else [{"label": pl["what"], "tids": [], "size": pl["size"]}]
        return {"kind": kind, "what": pl["what"], "ages": [], "parts": 1, "tested": OUTDOORS_IN_GAME if pl["what"] in OUTDOORS else COVERINGS_IN_GAME,
                "flat": pl["what"], "textures": texs, "sizes": pl["sizes"],
                "cost": pl["cost"], "subsort": pl["subsort"], "from": pl["label"]}
    if kind == "pets":   # (8.47)
        from studio import petcoats
        psrc = _pet_source(planner, install)
        try:
            pl = petcoats.plan(psrc, key)
        except petcoats.PetError as e:
            return {"error": "Couldn't start from that: %s." % e}
        return {"kind": kind, "what": "coat", "ages": [], "textures": [{"label": "fur", "tids": [], "size": _size_of(psrc, pl["pictures"][0][4])}],
                "parts": len(pl["pictures"]), "tested": PETS_IN_GAME, "from": pl["animal"]}
    if kind == "accessories":   # (Phase 4b)
        from studio import accessories
        asrc = _accessory_source(planner, install)
        try:
            pl = accessories.plan(asrc, key)
        except accessories.AccessoryError as e:
            return {"error": "Couldn't start from that: %s." % e}
        p = pl["props"]
        first = next(t for _, (_, names, paint_it) in sorted(pl["materials"].items()) if paint_it for t in names)
        texs = [{"label": pl["kind"], "tids": _tids(planner, first), "size": _size_of(asrc, first)}]   # (one colour for all but lenses)
        return {"kind": kind, "what": pl["kind"], "sex": "m" if p.get("gender") == 2 else "f",
                "ages": [a for a, bit in (("Child", 2), ("Teen", 4), ("Adult", 8 | 64), ("Elder", 16)) if p.get("age", 0) & bit],
                "textures": texs[:1], "parts": 1, "tested": ACCESSORIES_IN_GAME}
    if kind in OVERLAY_KINDS:
        from studio import makeup
        msrc = _makeup_source(planner, install)
        try:
            pl = makeup.plan(msrc, key)
        except makeup.MakeupError as e:
            return {"error": "Couldn't start from that: %s." % e}
        p = pl["props"]
        if (pl["kind"]["what"] == "eye colour") != (kind == "eyes"):
            raise Bad("bad request")
        return {"kind": kind, "what": pl["kind"]["what"], "sex": "m" if p.get("gender") == 2 else "f",
                "ages": [a for a, bit in (("Child", 2), ("Teen", 4), ("Adult", 8 | 64), ("Elder", 16)) if p.get("age", 0) & bit],
                "textures": [{"label": pl["kind"]["what"], "tids": _tids(planner, pl["texture"]), "size": _size_of(msrc, pl["texture"])}],
                "parts": 1, "tested": EYES_IN_GAME if kind == "eyes" else MAKEUP_IN_GAME,
                **({"genetic": p.get("genetic")} if kind == "eyes" else {})}
    try:
        if kind == "furniture":
            fsrc = _furniture_source(planner, install)
            pl = furniture.plan(fsrc, key, body.get("starts") or None)
            return {"kind": kind, "what": "furniture", "tested": FURNITURE_IN_GAME,
                    "moving_tested": MOVING_IN_GAME, "textures": [{"label": _words(p["subset"]), "subset": p["subset"], "tids": [], "size": _size_of(fsrc, p["texture"]),
                                  "colours": [[c, _colour_name(c, key[:-len("_cres")], p["subset"])] for c in p["colours"]],
                                  "default": p["default"]} for p in pl["parts"]],
                    **_painting_of(fsrc, key)}
        src = _recolour_source(planner, install)
        pl = recolour.plan(src, key)
    except (recolour.RecolourError, furniture.FurnitureError) as e:
        return {"error": "Couldn't start from that: %s." % e}
    props = [recolour.props_of(items) for _, items, _ in pl["parts"]]
    ages = 0
    for p in props:
        ages |= p.get("age", 0) if isinstance(p.get("age"), int) else 0
    return {"kind": kind, "what": recolour.OUTFITS[props[0]["outfit"]], "sex": "m" if props[0].get("gender") == 2 else "f",
            "ages": [a for a, bit in (("Toddler", 1), ("Child", 2), ("Teen", 4), ("Adult", 8 | 64), ("Elder", 16)) if ages & bit],
            "textures": [{"label": lab, "tids": _tids(planner, t), "size": _size_of(src, t), "own": _own_colour(src, t)} for t, lab in zip(pl["textures"], pl["labels"])],
            "parts": len(pl["parts"]), "tested": True}


def _own_colour(src, name):
    """(8.37, item 48) "#rrggbb": a texture's own colour, the average of its pixels that show, so Make for the game
    opens an item on its own colour and Back to the game's colour has somewhere to go; "" when it can't be read."""
    got = src.texture(name, 32)
    if not got:
        return ""
    px, total, sums = got[2], 0, [0, 0, 0]
    for i in range(0, len(px), 4):
        a = px[i + 3]
        if a > 32:
            total += a
            sums[0] += px[i] * a
            sums[1] += px[i + 1] * a
            sums[2] += px[i + 2] * a
    return "#%02x%02x%02x" % tuple(min(255, round(v / total)) for v in sums) if total else ""


def _colour_name(material, base, subset):
    """'sofaclub_fabric_dkcamel' -> 'Dark camel': one of the game's colours for a part, in words."""
    rest = material[len(base) + 1:] if material.startswith(base + "_") else material
    if rest.startswith(subset + "_"):
        rest = rest[len(subset) + 1:]
    return _words(rest.replace("_", "")) or material


def _size_of(src, name):
    """[width, height] of one of the game's textures, or [256, 256] if it can't be read (the page's layer size)."""
    got = src.texture(name)
    return [got[0], got[1]] if got else [256, 256]


def make_view(h, sc, qs):
    """What the maker's 3D view draws: a stand-in Sim of the right age and sex wearing the hairstyle or clothes
    (photo_face, wear_on), or the piece of furniture on its own; with "tids" (furniture: each part's)."""
    import face3d
    from studio import recolour
    kind, key = _make_args({"kind": qs.get("kind", [""])[0], "key": qs.get("key", [""])[0]})
    hood = qs.get("hood", [""])[0]
    got = _make_ready(h, sc, hood, "draw it")
    if isinstance(got, dict):
        return got
    planner, install, _ = got
    if kind == "furniture":
        base = key[:-len("_cres")]
        with planner.__dict__.setdefault("_work", threading.Lock()):
            stage = planner.object_stage("plant", base)
        if not stage:
            return {"error": "Couldn't draw that piece: its 3D files couldn't be read."}
        return dict(stage, subsets=_furniture_tids(planner, base))
    game = _game_of(h, hood)
    age = AGES.get(qs.get("age", ["Adult"])[0] or "Adult")
    if age is None or not game:
        raise Bad("bad request")
    if kind in OVERLAY_KINDS:
        return _makeup_view(planner, install, game, key, age)
    if kind == "accessories":   # (Phase 4b: shown as its texture only, until worn in the 3D view)
        return {"error": "Couldn't draw it: glasses and jewellery are shown as their colours only."}
    src = _recolour_source(planner, install)
    try:
        parts = recolour.parts_for(src, key)
    except recolour.RecolourError as e:
        return {"error": "Couldn't draw it: %s." % e}
    bit = face3d.AGE_BITS.get(age, 8)
    part = next((k for k, items, _ in parts if recolour.props_of(items).get("age", 0) & bit), None)
    if part is None:
        return {"error": "Couldn't draw it: it isn't made for that age."}
    props = recolour.props_of(next(items for k, items, _ in parts if k == part))
    spec = dict(STAND_IN, sex="m" if props.get("gender") == 2 else "f")
    try:
        out = photo_face(planner, game, spec, "everyday", 0, "", age, whole=True, lists=False)
        if props.get("outfit") == 1:
            out = wear_on(planner, game, out, age, spec["sex"], "", hair=part, tone=spec["tone"])
        elif props.get("outfit") == 16:
            top = next((k for k in planner.outfit_choices(age, spec["sex"], "everyday") if planner.install.idx["outfits"][k][5] == 4), None)
            out = wear_on(planner, game, out, age, spec["sex"], "", top, tone=spec["tone"], bottom=part)
        else:
            out = wear_on(planner, game, out, age, spec["sex"], "", part, tone=spec["tone"])
    except Bad as e:
        return {"error": "Couldn't draw it: %s." % e}
    except Exception as e:  # noqa: BLE001 - an odd custom content file shouldn't break the Studio
        log.info("Studio: the maker's stand-in couldn't wear %s: %s", key, e)
        return {"error": "Couldn't draw it: its files couldn't be read."}
    return out


def _makeup_view(planner, install, game, key, age):
    """The maker's stand-in Sim with the game's item on their face: its texture layer put among the face's in the
    game's order (skin, eyes, make-up under 80, brows, lipstick), brows in place of the stand-in's own."""
    import face3d
    from studio import makeup
    try:
        pl = makeup.plan(_makeup_source(planner, install), key)
    except makeup.MakeupError as e:
        return {"error": "Couldn't draw it: %s." % e}
    p = pl["props"]
    if not p.get("age", 0) & face3d.AGE_BITS.get(age, 8):
        return {"error": "Couldn't draw it: it isn't made for that age."}
    spec = dict(STAND_IN, sex="m" if p.get("gender") == 2 else "f")
    try:
        out = photo_face(planner, game, spec, "everyday", 0, "", age, whole=True, lists=False)
    except (Bad, ValueError) as e:
        return {"error": "Couldn't draw it: %s." % str(e).rstrip(".")}
    face = out.get("face") or {}
    layers = list(face.get("tex") or [])
    with planner.__dict__.setdefault("_work", threading.Lock()):
        mine = planner._layers([pl["texture"]])
    if len(layers) < 3 or not mine:
        return {"error": "Couldn't draw it: its picture couldn't be read."}
    what, at = pl["kind"]["what"], len(layers) - 1      # (the stand-in's layers: skin, eyes, brows)
    if what == "eye colour":
        layers[1] = mine[0]
    elif what == "eyebrows":
        layers[at] = mine[0]
    elif what == "lipstick":
        layers.append(mine[0])
    else:
        layers.insert(at, mine[0])
    face["tex"] = layers
    return out


def _furniture_tids(planner, base):
    """{mesh group: [texture ids]} of a piece as object_stage draws it: each shape's mesh groups and the texture of the
    material the shape names for each (the same reading as object_stage's)."""
    import face3d
    out = {}
    objs = planner._objects()
    for sname in sorted(n for n in objs["shpe"] if n.startswith(base + "_") and not re.search(r"thumbnail|lod\d|shadow", n)):
        texts = face3d._sg_texts(planner._obj_res("shpe", sname) or b"")
        node = next((x for x in texts if x.endswith("_gmnd") and "lod" not in x), None)
        if not node:
            continue
        k = texts.index(node) + 1
        while k + 1 < len(texts):
            group, mat = texts[k], texts[k + 1]
            k += 2
            md = planner._obj_res("txmt", mat + "_txmt")
            tex = face3d._txmt_texture(md) if md else None
            if tex:
                tid = planner._tid("ob", tex)
                if tid not in out.setdefault(group.lower(), []):
                    out[group.lower()].append(tid)
    return out


def make_preview(h, sc, body):
    """{"pictures": [{"index", "w", "h", "rgba" (base64)}], "tone"}: each of the thing's pictures painted by the recipe,
    at most `size` wide (a kept one is the game's own). "own": true shows all of it as the game has it (Hold to compare)."""
    from studio import furniture, paint, recolour
    kind, key = _make_args(body)
    own = body.get("own", False)
    if type(own) is not bool:
        raise Bad("bad request")
    target = paint.OWN if own else _make_target(kind, body)
    size = body.get("size", 256)
    if size not in MAKE_SIZES:
        raise Bad("bad request")
    got = _make_ready(h, sc, body.get("hood", ""), "show it")
    if isinstance(got, dict):
        return got
    planner, install, made = got
    from studio import makeup
    extra = {}
    try:
        if kind == "hairstyles":   # (Phase 4b group 4: its outline against the photo's hair, face on and from the side)
            sim, age, sex = _hairstyle_sim(h, body)
            steps, scores = ([], None) if own else hairstyle_steps(planner, age, sex, key, sim, made.downloads)
            pics, tone = hairstyle_views(planner, age, sex, key, sim, steps_move(planner, age, sex, steps), made.downloads), None
            extra = {"scores": scores} if scores else {}
        elif kind in OVERLAY_KINDS:
            pics, tone = makeup.previews(_makeup_source(planner, install), key, target, size), None
        elif kind == "pets":
            from studio import petcoats
            pics, tone = petcoats.previews(_pet_source(planner, install), key, target, size), None
        elif kind == "accessories":
            from studio import accessories
            pics, tone = accessories.previews(_accessory_source(planner, install), key, target, size)[:1], None
        elif kind == "skins":   # (Phase 4b group 3: the adult woman's face and body; and the value On the scale would give)
            from studio import skins
            ssrc = _skin_source(planner, install)
            colour = target if own else _skin_colour(target)
            pics, tone = skins.previews(ssrc, key, colour, size), None
            extra = {} if own else {"genetic": skins.genetic_on_scale(ssrc, colour)}
        elif kind == "walls":   # (Phase 6; 8.47: fences too)
            from studio import coverings, fences
            csrc = _covering_source(planner, install)
            pics, tone = fences.previews(csrc, key, target, size) if coverings.kind_of(csrc.items().get(key) or {}) == "fence" \
                else [(0, coverings.previews(csrc, key, target, _covering_size(body), size))], None
        elif kind == "furniture":
            pics = [(k, pic) for k, _, pic in furniture.previews(_furniture_source(planner, install), key, target, body.get("starts") or None, size)]
            tone = None
        else:
            src = _recolour_source(planner, install)
            pics = recolour.previews(src, key, target, size)
            parts = recolour.parts_for(src, key)
            colour = None if own else target if isinstance(target, tuple) else _main_colour(target)
            tone = recolour.shown_tone(parts, recolour.nearest_hair(recolour.lab(colour))) if recolour.OUTFITS.get(recolour.props_of(parts[0][1]).get("outfit")) == "hair" and colour else None
    except (recolour.RecolourError, furniture.FurnitureError, makeup.MakeupError) + _accessory_error() as e:
        return {"error": "Couldn't show it: %s." % e}
    # (the pixels themselves, not a PNG: the page's 2D canvas would premultiply a PNG, turning see-through texels'
    # colour black, as f3dTex notes for the game's own)
    return {"pictures": [{"index": k, "w": pic[0], "h": pic[1], "rgba": base64.b64encode(pic[2]).decode()} for k, pic in pics],
            "tone": tone, **extra}


def _main_colour(target):
    first = next((r for r in target["textures"] if r != "keep"), None)
    c = first.get("colour") if isinstance(first, dict) else None
    return tuple(c) if isinstance(c, list) and len(c) == 3 and all(type(x) is int and 0 <= x <= 255 for x in c) else None


def _moving_asked(src, key, body):
    """furniture.make's `moving` for a request with a painting's video ("moving"), or None."""
    from studio import furniture, movingpicture, paint
    v = body.get("moving")
    if v is None:
        return None
    if not isinstance(v, dict) or type(v.get("part")) is not int or not isinstance(v.get("sheet"), str) or not v["sheet"].startswith("data:image/png;base64,"):
        raise Bad("bad request")
    parts = furniture.plan(src, key, body.get("starts") or None)["parts"]
    if not 0 <= v["part"] < len(parts):
        raise Bad("bad request")
    got = src.texture(parts[v["part"]]["texture"])
    try:
        sheet = base64.b64decode(v["sheet"].split(",", 1)[1], validate=True)
        return dict(movingpicture.checked({**{k: x for k, x in v.items() if k != "part"}, "sheet": sheet}, *got[:2], paint.png_read), part=v["part"])
    except (movingpicture.MovingError, paint.PaintError, ValueError, TypeError) as e:
        raise furniture.FurnitureError(str(e) if isinstance(e, (movingpicture.MovingError, paint.PaintError)) else "the video's pictures aren't ones the tracker can use") from None


def _make_resources(planner, install, kind, key, target, title, body, small):
    """(resources, what make gave, record kind, word for the file name, what it is in words)."""
    from studio import accessories, furniture, makeup, recolour
    if kind == "hairstyles":   # (Phase 4b group 4: body "_sim" is _hairstyle_sim's, set by the route; or a shared recipe)
        from studio import cc_check, dbpf_write, hairstyles
        if body.get("_sim"):
            sim, age, sex = body["_sim"]
            steps, _scores = hairstyle_steps(planner, age, sex, key, sim)
            body["recipe"] = {"age": next(a for a, n in AGES.items() if n == age), "sex": sex, "steps": steps}   # (kept for sharing)
        else:
            r = _hair_recipe(body.get("recipe"))
            age, sex, steps = AGES[r["age"]], r["sex"], r["steps"]
        move_for = accept = None
        if HAIRSTYLE_AGES_IN_GAME:   # (the same steps on each other age's own head; an age the checker refuses is left out)
            world = body.get("_world")

            def move_for(bits):
                try:
                    return steps_move(planner, AGE_BIT_INDEX.get(bits & -bits, 3), sex, steps)
                except (Bad, ValueError, KeyError, IndexError, TypeError) as e:
                    raise hairstyles.HairstyleError("that age's head couldn't be read") from e

            def accept(resources, copied):
                if world is None:
                    return False
                world.add_copied(copied)
                return cc_check.check(dbpf_write.package_bytes(resources), world).ok
        res = hairstyles.make(_hair_source(planner, install), key, steps_move(planner, age, sex, steps), title, _hair_tag(steps),
                              move_for=move_for, accept=accept)
        return res, "hairstyle", "hairstyle", "the hairstyle “%s”" % title
    if kind == "skins":   # (Phase 4b group 3: always the smaller picture format; see studio/skins.py)
        from studio import skins
        ssrc = _skin_source(planner, install)
        colour = _skin_colour(target)
        world = body.get("_world")   # (a name that clashes steps to the next free one, as walls and floors do)
        res = skins.make(ssrc, key, colour, title, _skin_genetic(body, ssrc, colour), clash=world.clash if world is not None else None)
        return res, "skin", "skin tone", "the skin tone “%s”" % title
    if kind == "pets":   # (8.47)
        from studio import petcoats
        world = body.get("_world")
        res = petcoats.make(_pet_source(planner, install), key, target, title, small=small, clash=world.clash if world is not None else None)
        return res, "petcoat", "pet coat", "the %s “%s”" % (res["what"], title)
    if kind == "accessories":
        res = accessories.make(_accessory_source(planner, install), key, target, title, small=small)
        return res, "accessories", res["what"], "the %s colour “%s”" % (res["what"], title)
    if kind in OVERLAY_KINDS:
        res = makeup.make(_makeup_source(planner, install), key, target, title, small=small)
        if (res["what"] == "eye colour") != (kind == "eyes"):
            raise makeup.MakeupError("that isn't one of the game's %s" % ("eye colours" if kind == "eyes" else "make-up"))
        if kind == "eyes":
            return res, "eyes", "eyes", "the eye colour “%s”" % title
        return res, "makeup", res["what"], "the %s colour “%s”" % (res["what"], title)
    if kind == "furniture":
        fsrc = _furniture_source(planner, install)
        res = furniture.make(fsrc, key, target, title, body.get("starts") or None, small=small, moving=_moving_asked(fsrc, key, body))
        if body.get("moving"):
            return res, "furniture", "moving painting", "the moving painting “%s”" % title
        return res, "furniture", "furniture", "the furniture colour “%s”" % title
    if kind == "walls":   # (Phase 6: always DXT1; a GUID no covering or object in the game or Downloads has)
        from studio import coverings
        world = body.get("_world")
        taken = (world.covering_guids | world.object_guids) if world is not None else set()
        cost = body.get("cost")
        if cost is not None and type(cost) is not int:
            raise coverings.CoveringError("its price must be a whole number")
        desc = body.get("description")
        res = coverings.make(_covering_source(planner, install), key, target, title, taken, _covering_size(body), cost,
                             desc if isinstance(desc, str) else "", clash=world.clash if world is not None else None)
        res["parts"] = 1
        word = OUTDOORS.get(res["what"], res["what"])
        return res, "covering", word, "the %s “%s”" % (word, title)
    world = body.get("_world")   # (past the game's own numbers only: the same thing made twice still says so)
    res = recolour.make(_recolour_source(planner, install), key, target, title, small=small,
                        clash=(lambda t, i: world.clash(t, i) == "game") if world is not None else None, tone=body.get("_tone"))
    word = RECOLOUR_KINDS.get(res["kind"], "outfit")
    return res, "recolour", word, "the %s recolour “%s”" % (word, title)


def _tone_before(made, res):
    """(1158) The hair colour this very recolour was filed under when it was made before and undone, from the copy Undo kept, or None. The rule
    for the nearest colour can change (8.83 files dark near-greys as black, not brown), and a Sim who wore it has the colour it had."""
    from studio import cc_check, dbpf_write, recolour
    import dbpf
    parts = {tuple(r[:4]) for r in res["resources"] if r[0] == cc_check.T["GZPS"]}
    rec = next((r for r in reversed(made.manifest()["made"]) if r.get("kind") == "recolour" and r.get("place", "downloads") == "downloads"
                and isinstance(r.get("undone"), dict) and r["undone"].get("kept") and parts & {tuple(x) for x in r.get("resources") or ()}), None)
    if rec is None:
        return None
    try:
        pk = dbpf.Package("", raw=made.undone_bytes(rec["file"], sha=rec["sha256"])[1])
        for e in pk.entries:
            p = recolour.props_of(recolour.cpf_items(pk.data(e))) if tuple(e[:4]) in parts else {}
            tone = next((t for t, n in recolour.HAIRTONES.items() if t != "grey" and str(p.get("hairtone", "")).startswith("%08x-" % n)), None)
            if tone:
                return tone
    except (dbpf_write.Refused, recolour.RecolourError, ValueError, KeyError, IndexError, struct.error) as e:
        log.info("Studio: the colour %s was filed under before couldn't be read: %s", rec["file"], e)
    return None


def _make_uses(body, res):
    """The in-game switches beyond its kind's own that a made item needs, kept in its record so Put it back asks them again (plan 308)."""
    ages = res.get("ages") or () if res.get("kind") == "hairstyle" else ()   # (more than one, or not the adults')
    return tuple(name for name, on in (("MOVING_IN_GAME", body.get("moving")), ("HAIRSTYLE_AGES_IN_GAME", len(ages) > 1 or any(not a & 8 for a in ages))) if on)


def _make_title(body, kind):
    """The name a made item has in the game ("Nan's café" as typed; 724). A skin tone's stays in plain letters: accents in one haven't been
    seen there. Its file's is _file_stem's."""
    from studio import plaintext
    said = body.get("name")
    if kind == "skins" and isinstance(said, str):
        said = plaintext.plain_marks(said)
    return plaintext.name_words(said) or {"tables": "Table", "shapes": "Shape", "pets": "Pet coat", "decor": "Decor", "walls": "Wall or floor", "furniture": "Furniture colour", "makeup": "Make-up", "eyes": "Eye colour", "accessories": "Accessory colour", "skins": "Skin tone", "hairstyles": "Hairstyle"}.get(kind, "Recolour")


def _file_stem(title, word, once=True):
    """A made item's file name: its name in plain letters and what it is ("Oak desk", not "Oak desk desk", where once), or only what it is for a
    name with no plain letters (in Russian)."""
    from studio import plaintext
    words = plaintext.file_words(title)
    return "Sims 2 Tracker %s" % (words if once and words.lower().endswith(word) else ("%s %s" % (words, word)).strip())


def _plain_words(body, title, empty=""):
    """(904) {"named", "described"}: a made item's name and description as they went in, each only where that isn't what was typed. "cut" (955): the
    name was only too long. empty: what the item has for a description with nothing left in it (956: a table's or decor's is its name)."""
    from studio import plaintext
    said, name = body.get("description"), body.get("name")
    plain = re.sub(r"\s+", " ", plaintext.game_text(said)).strip()[:200] if isinstance(said, str) else ""
    if plaintext.changed(name, title):
        whole = plaintext.name_words(name, 1000)
        named = {"named": title, **({"cut": True} if len(whole) > len(title) and whole.startswith(title) and not plaintext.changed(name, whole) else {})}
    else:
        named = {}
    return {**named, **({"described": plain or empty} if plaintext.changed(said, plain) else {})}


def _missing_said(text, rkind):
    """(1148) The checker's refusal of a colour whose own model names something the game hasn't got (the snow hats), as a player would say it."""
    if rkind != "recolour":
        return text
    return re.sub(r"(^|: )[^:]* needs (.+? \(ID [0-9A-F]{8}\)) that isn't in the package, the game or Downloads", lambda m: "%s needs %s that's missing from the game's own "
                  "files and Downloads, so it can't be coloured" % (m[1] + ("it" if m[1] else "It"), m[2]), text)


def make_check(h, sc, body):
    """The Check button: the file made and checked as Put in the game would check it, but not saved. {"ok", "problems",
    "size", "needs", "resources", "kinds"}."""
    from studio import cc_check, dbpf_write, furniture, makeup, recolour
    kind, key = _make_args(body)
    target = _make_target(kind, body)
    small = body.get("small", True)
    if type(small) is not bool:
        raise Bad("bad request")
    if kind == "hairstyles":
        body["_sim"] = _hairstyle_sim(h, body)
    got = _make_ready(h, sc, body.get("hood", ""), "check it")
    if isinstance(got, dict):
        return got
    planner, install, made = got
    world = _saved_sim_world(install, made.downloads)
    if kind == "walls":
        world.made_fences = _covering_source(planner, install)   # (8.47)
    if kind in FREE_NAMES + ("hairstyles",):
        body["_world"] = world   # (Phase 6: the GUIDs a made wall or floor mustn't take; free names, other ages' checks)
    try:
        res, rkind, _, _ = _make_resources(planner, install, kind, key, target, _make_title(body, kind), body, small)
    except (recolour.RecolourError, furniture.FurnitureError, makeup.MakeupError) + _accessory_error() as e:
        return {"error": "Couldn't check it: %s." % e}
    raw = dbpf_write.package_bytes(res["resources"])
    world.add_copied(res.get("copied", ()))   # (Phase 4b group 4: the game's own models and mesh nodes it copies)
    rep = cc_check.check(raw, world)
    kinds = {}
    for r in res["resources"]:
        kinds[cc_check.NAMES.get(r[0], "%08X" % r[0])] = kinds.get(cc_check.NAMES.get(r[0], "%08X" % r[0]), 0) + 1
    import gamegate   # (phase 4c) the memory it adds once on screen, at High and at Medium, for the gauge's line
    facts = gamegate.inspect_bytes(raw)
    return {"ok": rep.ok, "problems": [_missing_said(x, rkind) for x in rep.problems[:5]], "size": len(raw), "needs": len(rep.needs_downloads),
            "resources": len(res["resources"]), "kinds": kinds, "parts": res["parts"],
            "cost": gamegate.cost([facts])["bytes"], "cost_medium": gamegate.cost([facts], 1)["bytes"],
            "replaced_by": _replaced_names(h, made, rep) if rkind == "recolour" else [], **_plain_words(body, _make_title(body, kind))}


def _known_names(h, downloads):
    """(Phase 5, P6) {Downloads file, as normcase'd relative path: the known mod's name} from the last Downloads check of
    the user folder these Downloads belong to (its kept result's knownmods entries). {} when there's none. Read only."""
    import discovery
    import json
    try:
        location = os.path.dirname(downloads)
        inst = next((i for i in h.store.instances() if discovery.same_path(i["path"], location)), None)
        if not inst:
            return {}
        with open(h._cc_saved(inst["id"]), encoding="utf-8") as f:
            known = (json.load(f).get("report") or {}).get("known") or []
    except (OSError, ValueError, AttributeError, TypeError, KeyError):
        return {}
    out = {}
    for e in known if isinstance(known, list) else []:
        if isinstance(e, dict) and isinstance(e.get("name"), str):
            for f in e.get("files") or []:
                if isinstance(f, str):
                    out[os.path.normcase(f.replace("/", os.sep))] = e["name"]
    return out


def _replaced_names(h, made, rep):
    """(Phase 5, P6) The Downloads files that replace a game part a hair or clothes recolour is drawn with (its mesh,
    say: a default replacement), so the game may draw theirs instead of the new colour. [{"file", "name"}], each named
    as the last Downloads check knew it (knownmods), else by its file name. Only said, never a reason to refuse."""
    files = sorted({x[3] for x in rep.replaced})
    if not files:
        return []
    known = _known_names(h, made.downloads)
    return [{"file": f, "name": known.get(os.path.normcase(f.replace("/", os.sep))) or os.path.splitext(os.path.basename(f))[0]}
            for f in files[:5]]


def make_into_game(h, sc, body, shared=None):
    """Make it and save it into "Sims 2 Tracker made" in Downloads: the player's click, the game
    closed, checked twice, recorded with Undo; refused if the same thing is there already. shared (phase 4.3): a made
    item from a shared file (shared_into_game): if its names would clash with the game, Downloads or something made
    here, it's made again under a new name (so new IDs), up to SHARED_TRIES times; the very same file already made
    here is reported as there rather than refused."""
    from studio import cc_check, dbpf_write, furniture, makeup, recolour
    kind, key = _make_args(body)
    target = _make_target(kind, body)
    small = body.get("small", True)
    if type(small) is not bool:
        raise Bad("bad request")
    title = _make_title(body, kind)
    if kind == "hairstyles" and not HAIRSTYLES_IN_GAME:
        return {"error": "Couldn't put it in the game: hairstyles wait for their test in the game first."}
    if kind == "hairstyles" and shared is None:
        body["_sim"] = _hairstyle_sim(h, body)
    if kind == "hairstyles" and not HAIRSTYLE_AGES_IN_GAME and (body["_sim"][1] if body.get("_sim") else AGES.get((target or {}).get("age"))) != AGES["Adult"]:
        return {"error": "Couldn't put it in the game: hairstyles for teens, children and elders wait for their test in the game first."}
    if kind == "furniture" and not FURNITURE_IN_GAME:
        return {"error": "Couldn't put it in the game: furniture colours wait for their test in the game first."}
    if body.get("moving") and not MOVING_IN_GAME:
        return {"error": "Couldn't put it in the game: a video in a painting waits for its test in the game first."}
    if kind == "makeup" and not MAKEUP_IN_GAME:
        return {"error": "Couldn't put it in the game: make-up waits for its test in the game first."}
    if kind == "eyes" and not EYES_IN_GAME:
        return {"error": "Couldn't put it in the game: eye colours aren't switched on in the tracker yet."}
    if kind == "accessories" and not ACCESSORIES_IN_GAME:
        return {"error": "Couldn't put it in the game: glasses and jewellery wait for their test in the game first."}
    if kind == "pets" and not PETS_IN_GAME:
        return {"error": "Couldn't put it in the game: pet coats wait for their test in the game first."}
    if kind == "skins" and not SKINS_IN_GAME:
        return {"error": "Couldn't put it in the game: skin tones wait for their test in the game first."}
    if kind == "walls" and not COVERINGS_IN_GAME:
        return {"error": "Couldn't put it in the game: walls and floors wait for their test in the game first."}
    if kind == "walls" and not OUTDOORS_IN_GAME:   # (8.47)
        got = _make_ready(h, sc, body.get("hood", ""), "put it in the game")
        if isinstance(got, dict):
            return got
        if (_covering_source(got[0], got[1]).items().get(key) or {}).get("type") in OUTDOORS:
            return {"error": "Couldn't put it in the game: roofs, fences and ground wait for their test in the game first."}
    got = _make_ready(h, sc, body.get("hood", ""), "put it in the game")
    if isinstance(got, dict):
        return got
    planner, install, made = got
    if _game_running():
        return {"error": "Couldn't put it in the game: The Sims 2 is open. Close the game, then try again."}
    try:
        have = made.manifest()["made"]
    except dbpf_write.Refused as e:
        return {"error": str(e)}
    ages = kind == "hairstyles" and HAIRSTYLE_AGES_IN_GAME
    world = _saved_sim_world(install, made.downloads) if shared is not None or kind in FREE_NAMES or ages else None
    if kind in FREE_NAMES or ages:
        body["_world"] = world
    if kind == "walls":
        world.made_fences = _covering_source(planner, install)
    base_title = title
    for attempt in range(1, (SHARED_TRIES if shared is not None else 1) + 1):
        if attempt > 1:
            title = "%s %d" % (base_title[:36].strip(), attempt)
        try:
            res, rkind, word, what = _make_resources(planner, install, kind, key, target, title, body, small)
        except (recolour.RecolourError, furniture.FurnitureError, makeup.MakeupError) + _accessory_error() as e:
            return {"error": "Couldn't put it in the game: %s." % e}
        if rkind == "recolour" and res.get("kind") == "hair" and shared is None:
            was = _tone_before(made, res)
            if was and res["hairtone"] not in (was, "grey"):
                res = _make_resources(planner, install, kind, key, target, title, {**body, "_tone": was}, small)[0]
        raw = dbpf_write.package_bytes(res["resources"])
        mine = {tuple(r[:4]) for r in res["resources"]}
        live = [r for r in have if not r.get("undone") and os.path.isfile(os.path.join(made.folder, r["file"]))]
        if shared is not None:
            digest = hashlib.sha256(raw).hexdigest()
            same = next((r for r in live if r.get("sha256") == digest), None)
            if same:
                return {"already": same["file"], "error": "It's in your game already, as “%s”." % same["file"]}
            if any(world.clash(r[0], r[2]) for r in res["resources"]) or any(mine & {tuple(x) for x in r.get("resources") or ()} for r in live):
                continue   # (a name taken here: made again under the next name)
            what = what.replace("the ", "the shared ", 1)
            break
        if any(r.get("kind") == rkind and mine & {tuple(x) for x in r.get("resources") or ()} for r in live):
            return {"error": "Couldn't put it in the game: the same thing is already there. Change it a little, or Undo the one in the game first."}
        break
    else:
        return {"error": "Couldn't put it in the game: its names clash with things already in your game or Downloads folder, even under new names."}
    first = stem = _file_stem(title, word, once=False)
    n = 2
    while os.path.lexists(os.path.join(made.folder, stem + ".package")):
        stem, n = "%s %d" % (first, n), n + 1
    world = world or _saved_sim_world(install, made.downloads)
    world.add_copied(res.get("copied", ()))
    # (Phase 5, P6) a default replacement in Downloads for the same hair or clothes is named, as the check did (asked
    # before saving: the world then holds the new package too)
    replaced = _replaced_names(h, made, cc_check.check(raw, world)) if rkind == "recolour" else []
    try:
        rec = made.save(stem, raw, world, what, kind=rkind, full_colour=not small, uses=_make_uses(body, res))
    except dbpf_write.Refused as e:
        return {"error": _missing_said(str(e), rkind)}
    if body.get("moving"):   # (8.47: its frames aren't kept, so it isn't one to share)
        return {"file": rec["file"], "kind": rkind, "tone": None, "parts": res["parts"], "size": len(raw), "needs": len(rec.get("needs_downloads") or []), "family": "", "replaced_by": replaced, **_plain_words(body, title)}
    from studio import sharing   # (phase 4.3: what it was made from, so it can be shared and made again)
    sharing.keep_recipe(os.path.dirname(made.home), rec["sha256"], {"kind": kind, "key": key, "recipe": body.get("recipe"), "name": title,
                                                                    "small": small, **({"starts": body["starts"]} if body.get("starts") else {}),
                                                                    **{k: body[k] for k in ("tsize", "cost", "description") if kind == "walls" and body.get(k) is not None}})
    return {"file": rec["file"], "kind": rkind, "tone": res.get("hairtone"), "parts": res["parts"], "size": len(raw),
            "needs": len(rec.get("needs_downloads") or []), "family": res.get("family", ""), "worn": res.get("worn", ""),   # (13 Dec 2026: a photo Sim can then wear it)
            "replaced_by": replaced, **(_plain_words(body, title) if shared is None else {})}


