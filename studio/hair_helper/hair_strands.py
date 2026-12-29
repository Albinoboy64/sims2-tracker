"""Pictures of strands for one strip: shade (about -2 to 2) and how solid (0 to 1). Across is x, the root is at the top. Everything is drawn."""
import numpy as np, cv2
UP = 3
def _done(sh, al, w, h): return cv2.resize(sh, (w, h), interpolation=cv2.INTER_AREA), cv2.resize(al, (w, h), interpolation=cv2.INTER_AREA).clip(0, 1)
def _line(sh, al, x, y, shade, wide, a=1.):   # one strand, its shade along its length
    p = np.c_[x, y]; q = np.round(p*16).astype(np.int32)
    if np.isscalar(shade): cv2.polylines(sh, [q], False, float(shade), wide, cv2.LINE_AA, 4); cv2.polylines(al, [q], False, float(a), wide, cv2.LINE_AA, 4); return
    for k in range(len(q)-1): cv2.line(sh, tuple(map(int, q[k])), tuple(map(int, q[k+1])), float(shade[k]), wide, cv2.LINE_AA, 4); cv2.line(al, tuple(map(int, q[k])), tuple(map(int, q[k+1])), float(a), wide, cv2.LINE_AA, 4)
def straight(w, h, wcm, lcm, rng, wave=0., pitch=4., n=70, tip=.35, root=.1):
    W, H = w*UP, h*UP; sh = np.zeros((H, W), np.float32); al = np.zeros((H, W), np.float32); ph = rng.uniform(0, 6.28); clump = rng.uniform(.2, .8, 4); base = rng.normal(0, .25)
    for j in range(n):
        s0 = np.clip(rng.normal(.5, .21), .04, .96); c = clump[np.argmin(np.abs(clump - s0))]; t0 = max(0, rng.uniform(-root, root)); t1 = 1 - abs(rng.normal(0, tip))*(.5 + abs(s0-.5)*1.6); t1 = max(t0 + .35, min(1, t1)); t = np.linspace(t0, t1, 26); s = s0 + (c - s0)*.55*t**2.5 + rng.normal(0, .02)*t; s = s + wave/wcm*np.sin(2*np.pi*t*lcm/pitch + ph + rng.normal(0, .35))*np.clip(t*3, 0, 1); _line(sh, al, s*W, t*H, base + rng.normal(0, .75) + .25*np.sin(j), 2 if t1 < .8 else 3)
    return _done(sh, al, w, h)
def ringlet(w, h, wcm, lcm, rng, pitch=1.9, n=2):
    W, H = w*UP, h*UP; sh = np.full((H, W), -1.7, np.float32); al = np.zeros((H, W), np.float32); seg = []
    for b in range(n):   # each a lock of hair wound round its own line, wide enough nearly to close
        x0 = (b + .5)/n + rng.normal(0, .04); ph = rng.uniform(0, 6.28); R0 = .47/n*rng.uniform(.75, 1.0); pt = pitch*rng.uniform(.85, 1.2); end = rng.uniform(.84, 1); dr = rng.normal(0, .05); hand = rng.choice([-1, 1]); m = 26; swell = rng.uniform(0, 6.28); base = rng.normal(0, .25)
        for j in range(m):
            o = (j/(m-1) - .5)*3.3 + rng.normal(0, .16); t = np.linspace(0, end - .04*rng.random(), int(lcm*8)); wob = np.cumsum(rng.normal(0, .035, len(t))); a = 2*np.pi*t*lcm/pt + ph; R = R0*np.clip(.5 + t*3, 0, 1)*(1 - .4*t**4)*(1 + rng.normal(0, .07) + .16*np.sin(t*lcm*1.1 + swell)); x = x0 + dr*np.sin(t*4) + hand*R*np.sin(a + wob); y = t + (o/(2*np.pi))*pt/lcm*.98 + .06*pt/lcm*np.cos(a); d = np.cos(a); s = base + .95*d - .35 + rng.normal(0, .4) - .5*(abs(o)/2)**3; k = np.arange(len(t)-1); seg.append(np.c_[d[k], x[k]*W, y[k]*H, x[k+1]*W, y[k+1]*H, s[k]])
    seg = np.concatenate(seg); seg = seg[np.argsort(np.round(seg[:, 0]*3), kind="stable")]
    for d, x1, y1, x2, y2, s in seg:
        if y1 < 0 and y2 < 0: continue
        p, q = (int(x1*16), int(y1*16)), (int(x2*16), int(y2*16)); cv2.line(sh, p, q, float(s), 2, cv2.LINE_AA, 4); cv2.line(al, p, q, 1., 3, cv2.LINE_AA, 4)
    return _done(sh, al, w, h)
def frizz(w, h, wcm, lcm, rng, r=.22, dens=46.):   # small loose coils, thick in the middle, thin at the edges
    W, H = w*UP, h*UP; sh = np.zeros((H, W), np.float32); al = np.zeros((H, W), np.float32); sx, sy = W/wcm, H/lcm
    for j in range(int(dens*wcm*lcm)):
        x, y = np.clip(rng.normal(.5, .2), .03, .97), np.clip(rng.beta(1.6, 1.6), 0, .98); R = r*rng.uniform(.5, 1.3); a = rng.uniform(0, 6.28) + np.linspace(0, rng.uniform(2.5, 6), 12); d = np.linspace(-.6, .6, 12)*rng.uniform(.3, 1)*R; _line(sh, al, x*W + (R*np.cos(a) + d)*sx, y*H + (R*.8*np.sin(a) + d)*sy, float(np.clip(rng.normal(0, .8) + .5*np.sin(a.mean()), -1.6, 1.8)), 2)
    return _done(sh, al, w, h)
def braid(w, h, wcm, lcm, rng, n=2):   # three-strand plaits, side by side: each lobe a lock running from the outside down to the middle
    W, H = w*UP, h*UP; sh = np.full((H, W), -1.9, np.float32); al = np.zeros((H, W), np.float32)
    for b in range(n):
        x0 = (b + .5)/n; half = .45/n*W; step = .62*(wcm/n)/lcm*H; end = rng.uniform(.86, .97)*H; k = 0; y = -2*step; bend = rng.normal(0, .12)
        while y < end:
            t = max(0, y/H); hw = half*(1 - .28*t); side = 1 if k % 2 else -1; mid = x0*W + bend*half*np.sin(t*5); u = np.linspace(0, 1, 9); m = 13; tone = rng.normal(0, .18)
            edge = []
            for e in (-1, 1): edge.append(np.c_[mid + side*hw*(np.sin(np.pi*(.5 + .62*u))*1.0) + 0*u, y + step*(1.9*u) + e*step*.52*np.sin(np.pi*(.12 + .82*u))])
            poly = np.r_[edge[0], edge[1][::-1]]; P = (poly*16).astype(np.int32); cv2.fillPoly(sh, [P], -1.7, cv2.LINE_AA, 4); cv2.fillPoly(al, [P], 1., cv2.LINE_AA, 4); cv2.polylines(sh, [P], True, -2.1, 2, cv2.LINE_AA, 4)
            for j in range(m):
                f = (j + .5)/m; q = edge[0]*(1 - f) + edge[1]*f; lit = 1.5*np.exp(-((f - .4)/.3)**2) - .75 + tone; _line(sh, al, q[1:-1, 0], q[1:-1, 1], np.clip(lit + rng.normal(0, .3) - 1.3*(u[1:-2] - .35)**2*2, -1.8, 1.8), 2)
            y += step; k += 1
        for j in range(9): xx = x0*W + rng.normal(0, .16)*half*2; _line(sh, al, np.array([xx, xx + rng.normal(0, 4)]), np.array([end - step*.3, min(H-1, end + rng.uniform(.2, 1)*(H - end))]), float(rng.normal(-.3, .5)), 2)
    return _done(sh, al, w, h)
