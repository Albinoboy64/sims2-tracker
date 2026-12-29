"""Makes studio/web/hair_words.json: the phrases a photo's hair is judged by, as the picture-matching model's numbers (29 Dec 2026).

    python -B tools/hair_words.py <words.npz> [out.json]

The numbers come from SigLIP 2's text half (google/siglip2-base-patch16-224, Apache 2.0), run once with PyTorch on another PC or in a folder of its
own: each kind of hair's phrases, made unit length and averaged. Only the numbers are kept, rounded; the text half isn't shipped. The page
(studio/web/makerhair.js) holds a photo's own numbers against them. PHRASES is what they were made from; make them again if the model changes."""
import json, os, re, sys

PHRASES = {
    "straight": ["a person with straight hair", "smooth straight hair"], "wavy": ["a person with loose wavy hair", "soft waves in the hair"],
    "curly": ["a person with loose curly hair", "big loose curls"],
    "tight": ["a person with long curly hair hanging down in ringlets", "long spiral curls falling to the shoulders"],
    "afro": ["a person with a big round afro", "frizzy hair standing out all round the head"], "braids": ["a person with box braids", "braided hair"],
    "bun_braids": ["a bun made of braids", "braids tied up on top of the head"], "bun_smooth": ["a smooth sleek bun", "straight hair tied back in a ponytail"],
    "bun_coils": ["an afro puff", "curly hair tied up on top of the head"],
    "up": ["a person with their hair tied up in a bun", "hair pulled up into a top knot"], "down": ["a person with their hair down", "loose hair, not tied"],
    "bald": ["a bald man", "a man with thinning hair and a receding hairline", "a balding head"], "buzz": ["a person with a shaved head", "a very short buzz cut"],
    "hairy": ["a person with a full head of hair", "a person with thick hair"],
    "hat": ["a person wearing a hat", "a person wearing a headscarf"], "nohat": ["a person with a bare head", "a person with uncovered hair"]}


def main():
    if not 2 <= len(sys.argv) <= 3:
        return print(__doc__)
    import numpy as np
    got = np.load(sys.argv[1])
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(here, "studio", "server_parts", "into_the_game.py"), encoding="utf-8") as f:
        model = re.search(r'MODEL = \{.*?"sha256": "([0-9a-f]{64})"', f.read(), re.S).group(1)[:16]   # (the page uses them only with that very model)
    out = {"model": model, "scale": round(float(got["scale"]), 3), "words": {k: [round(float(x), 5) for x in got[k]] for k in PHRASES}}
    with open(sys.argv[2] if len(sys.argv) > 2 else os.path.join(here, "studio", "web", "hair_words.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, separators=(",", ":"))
    print(len(out["words"]), "phrases kept")


if __name__ == "__main__":
    main()
