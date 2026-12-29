"""Pictures of strands for one strip: shade (about -2 to 2) and how solid (0 to 1). Across is x, the root is at the top. Everything is drawn."""
import numpy as np, cv2
UP = 2
def _done(sh, al, w, h): return cv2.resize(sh, (w, h), interpolation=cv2.INTER_AREA), cv2.resize(al, (w, h), interpolation=cv2.INTER_AREA).clip(0, 1)
def _line(sh, al, x, y, shade, wide, a=1.):   # one strand, its shade along its length
    p = np.c_[x, y]; q = np.round(p*16).astype(np.int32)
    if np.isscalar(shade): cv2.polylines(sh, [q], False, float(shade), wide, cv2.LINE_AA, 4); cv2.polylines(al, [q], False, float(a), wide, cv2.LINE_AA, 4); return
    for k in range(len(q)-1): cv2.line(sh, tuple(map(int, q[k])), tuple(map(int, q[k+1])), float(shade[k]), wide, cv2.LINE_AA, 4); cv2.line(al, tuple(map(int, q[k])), tuple(map(int, q[k+1])), float(a), wide, cv2.LINE_AA, 4)
def _step(x): x = np.clip(x, 0, 1); return x*x*(3 - 2*x)
def locks(w, h, wcm, lcm, rng, wide=.27, wave=0., pitch=4., tip=.22, fan=.5, own=.0, lit=.0, root=.06):
    """Painted locks, as the game's artists draw them: each one broad, light down its middle and dark at its sides, coming to a point. wide: centimetres
    across one; wave and pitch: how far it swings and how often (cm); own: how much each swings in its own time; lit: how much lighter it is where it swings out."""
    W, H = w*UP, h*UP; X = (np.arange(W) + .5)[None]/W*wcm; t = ((np.arange(H) + .5)/H)[:, None]
    sh, al = np.full((H, W), -1.6, np.float32), np.zeros((H, W), np.float32); n = max(5, int(round(wcm/wide*2.1))); ph = rng.uniform(0, 6.28)
    place = np.linspace(.09, .91, n)[rng.permutation(n)]; meet = np.sort(rng.uniform(.15, .85, 3))
    for k, s0 in enumerate(place):   # (the first ones lie underneath, and are darker)
        up = k/(n - 1); half = wide/2*rng.uniform(1.0, 1.9); c = meet[np.argmin(np.abs(meet - s0))]
        t0 = 0 if k < n*.6 else rng.uniform(0, root*2); t1 = max(t0 + .45, 1 - abs(rng.normal(0, tip)) - .35*abs(s0 - .5)**1.5*rng.uniform(.4, 1.6))
        a = 2*np.pi*t*lcm/(pitch*(1 + own*rng.normal(0, .18))) + ph + own*rng.uniform(-3, 3) + rng.normal(0, .25); grow = _step(t*3)
        x = (s0 + (c - s0)*fan*t**2)*wcm + wave*(1 + own*rng.normal(0, .25))*np.sin(a)*grow + .05*np.sin(t*rng.uniform(3, 8) + rng.uniform(0, 6.28))
        hw = half*np.clip((t1 - t)/(.30*rng.uniform(.7, 1.3)), 0, 1)**.75*np.clip(.55 + (t - t0)*6, 0, 1)*(t >= t0); d = (X - x)/np.maximum(hw, 1e-3)
        m = np.clip((1 - np.abs(d))*hw/(.7*wcm/W) , 0, 1)*(hw > 1e-3); f = rng.uniform(2.2, 3.6)
        s = -.75 + 1.0*up + rng.normal(0, .22) + .85*(1 - np.abs(d + .15)**2.2*1.7) + .20*np.sin(d*f + rng.uniform(0, 6.28)) + lit*np.cos(a - .5)*grow - .25*_step((t - .75)*4)
        sh = sh*(1 - m) + s*m; al = np.maximum(al, m)
    return _done(sh.astype(np.float32), al.astype(np.float32), w, h)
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
