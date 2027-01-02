# logo.py : draws the app's logo (flat and round, two colours: light pink horseshoe with a star on a dark blue circle) -> app/icon.ico, app/ui/icon.png and the drawing "i-shoe" of both pages
import io, math, os, re
from PIL import Image, ImageDraw
A = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'app'); BLUE = '#24346d'; PINK = '#f9c1da'
R, TALL, W, OPEN = 76, 1.05, 40, 38            # of 256: middle line of the shoe, how much taller than wide, its width, half its opening in degrees
STAR, TILT, SOFT, HOLE = 41, 12, .2, 5.2       # star: size, turned by, how round its tips are; nail holes
Y = 128 + R * TALL * (1 - math.cos(math.radians(OPEN))) / 2      # as far from the top as from the bottom
at = lambda a: (128 + R * math.sin(math.radians(a)) * (1 - .07 * max(0, -math.cos(math.radians(a)))), Y - R * TALL * math.cos(math.radians(a)))
SHOE = [at(OPEN - 180 + i * (360 - 2 * OPEN) / 90) for i in range(91)]; HOLES = [at(s * a) for s in (-1, 1) for a in (42, 80, 118)]; r0, r1 = STAR * (1 - SOFT * .9), STAR * SOFT
TIPS = [(128 + r * math.sin(math.radians(a * 36 + TILT)), Y + 3 - r * math.cos(math.radians(a * 36 + TILT))) for a in range(10) for r in [r0 if a % 2 == 0 else r0 * .56]]

def svg():
    P = lambda L: ' '.join('%.1f,%.1f' % q for q in L)
    return (f'<circle cx="128" cy="128" r="128" fill="{BLUE}"/><polyline points="{P(SHOE[::3])}" fill="none" stroke="{PINK}" stroke-width="{W}" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<polygon points="{P(TIPS)}" fill="{PINK}" stroke="{PINK}" stroke-width="{2 * r1:.1f}" stroke-linejoin="round"/>' + ''.join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{HOLE}" fill="{BLUE}"/>' for x, y in HOLES))

def draw(n):       # the icon: the logo inside a thin light pink ring, so that the circle also shows on a dark taskbar (in the app the ring is in style.css)
    return logo(n, max(1.3, n * .05) / n)

def logo(n, ring):
    k = max(4, 2048 // n); N = n * k; e = N * ring; f = (N - 2 * e) / 256; m = Image.new('RGB', (N, N), PINK); d = ImageDraw.Draw(m); d.ellipse([e, e, N - 1 - e, N - 1 - e], fill=BLUE)
    dot = lambda x, y, r, c: d.ellipse([(x - r) * f + e, (y - r) * f + e, (x + r) * f + e, (y + r) * f + e], fill=c)
    def line(L, w): d.line([(x * f + e, y * f + e) for x, y in L], fill=PINK, width=int(w * f)); [dot(x, y, w / 2, PINK) for x, y in L]
    line(SHOE, W); d.polygon([(x * f + e, y * f + e) for x, y in TIPS], fill=PINK); line(TIPS + TIPS[:1], 2 * r1); [dot(x, y, HOLE, BLUE) for x, y in HOLES]
    a = Image.new('L', (N, N)); ImageDraw.Draw(a).ellipse([0, 0, N - 1, N - 1], fill=255); m = m.resize((n, n), Image.BOX); m.putalpha(a.resize((n, n), Image.BOX)); return m      # (the edge keeps its pink: no dark rim)

if __name__ == '__main__':
    L = [draw(n) for n in (256, 128, 64, 48, 40, 32, 24, 20, 16)]; L[0].save(A + '/icon.ico', sizes=[m.size for m in L], append_images=L[1:]); L[0].save(A + '/ui/icon.png')
    for f in ('index.html', 'place.html'):
        p = os.path.join(A, 'ui', f); t = io.open(p, encoding='utf8', newline='').read(); t, n = re.subn(r'<symbol id="i-shoe".*?</symbol>', lambda _: f'<symbol id="i-shoe" viewBox="0 0 256 256">{svg()}</symbol>', t); assert n == 1, f
        io.open(p, 'w', encoding='utf8', newline='').write(t)
