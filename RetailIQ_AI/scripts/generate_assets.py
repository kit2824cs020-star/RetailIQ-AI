"""Generates the illustrated SVG banners (13 business categories) and festival cards.
These are original vector illustrations (no network / licensing needed). To use real photos instead,
drop files into frontend/public/assets/... with the same names, or set image URLs in frontend/lib/images.js."""
import os, random
OUT = os.path.join(os.path.dirname(__file__), "..", "frontend", "public", "assets")

def svg(w, h, bg1, bg2, body, defs=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" preserveAspectRatio="xMidYMid slice">'
            f'<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{bg1}"/><stop offset="1" stop-color="{bg2}"/></linearGradient>{defs}</linearGradient></defs>'
            .replace("</linearGradient></defs>", "</defs>", 1) if False else
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" preserveAspectRatio="xMidYMid slice"><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{bg1}"/><stop offset="1" stop-color="{bg2}"/></linearGradient>{defs}</defs><rect width="{w}" height="{h}" fill="url(#g)"/>{body}</svg>')

def circles(seed, w, h, n, cols, rmin=10, rmax=60, op=.12):
    r = random.Random(seed); s = ""
    for _ in range(n):
        s += f'<circle cx="{r.randint(0,w)}" cy="{r.randint(0,h)}" r="{r.randint(rmin,rmax)}" fill="{r.choice(cols)}" opacity="{op}"/>'
    return s

# ---- motif library (drawn around x,y; scale s) ----
def basket(x, y, s=1):
    return (f'<g transform="translate({x},{y}) scale({s})"><path d="M-70 -10 L70 -10 L55 60 Q52 70 42 70 L-42 70 Q-52 70 -55 60Z" fill="#c98a4b"/>'
            '<path d="M-60 10 H60 M-55 32 H55 M-48 52 H48" stroke="#a46a31" stroke-width="4"/><path d="M-60 -10 Q0 -90 60 -10" fill="none" stroke="#a46a31" stroke-width="8" stroke-linecap="round"/>'
            '<circle cx="-30" cy="-22" r="22" fill="#e53935"/><circle cx="8" cy="-30" r="24" fill="#fb8c00"/><circle cx="40" cy="-18" r="20" fill="#7cb342"/><ellipse cx="-5" cy="-48" rx="10" ry="18" fill="#2e7d32" transform="rotate(20 -5 -48)"/></g>')
def cart(x, y, s=1):
    return (f'<g transform="translate({x},{y}) scale({s})"><path d="M-80 -50 H-55 L-30 40 H60 L80 -25 H-48" fill="none" stroke="#fff" stroke-width="9" stroke-linejoin="round" stroke-linecap="round"/>'
            '<circle cx="-18" cy="68" r="12" fill="#fff"/><circle cx="48" cy="68" r="12" fill="#fff"/><rect x="-30" y="-18" width="30" height="40" rx="5" fill="#ffd54f"/><rect x="2" y="-30" width="30" height="52" rx="5" fill="#ef5350"/><rect x="36" y="-8" width="24" height="30" rx="5" fill="#66bb6a"/></g>')
def hanger_dress(x, y, s=1):
    return (f'<g transform="translate({x},{y}) scale({s})"><path d="M0 -90 Q0 -110 14 -110 Q28 -110 28 -96" fill="none" stroke="#fff" stroke-width="6" stroke-linecap="round"/><path d="M0 -88 L-70 -45 H70 Z" fill="none" stroke="#fff" stroke-width="6" stroke-linejoin="round"/>'
            '<path d="M-26 -40 Q-10 -20 -34 20 L-62 90 H62 L34 20 Q10 -20 26 -40Z" fill="#fff" opacity=".95"/><path d="M-26 -40 H26" stroke="#ec407a" stroke-width="8"/><path d="M-30 20 H30" stroke="#ec407a" stroke-width="6"/></g>')
def shirt(x, y, s=1, c="#fff"):
    return f'<g transform="translate({x},{y}) scale({s})"><path d="M-30 -50 L-70 -30 L-55 0 L-35 -10 V60 H35 V-10 L55 0 L70 -30 L30 -50 Q0 -30 -30 -50Z" fill="{c}"/></g>'
def shoe(x, y, s=1, c="#fff"):
    return (f'<g transform="translate({x},{y}) scale({s})"><path d="M-80 30 V-20 Q-80 -30 -68 -28 L-30 -22 Q-15 -20 -5 -5 L10 5 Q45 10 70 20 Q85 25 85 38 V45 H-80Z" fill="{c}"/>'
            '<path d="M-85 45 H88 V58 Q88 66 78 66 H-75 Q-85 66 -85 56Z" fill="#263238" opacity=".75"/><path d="M-30 -14 L-22 6 M-14 -8 L-6 12" stroke="#90a4ae" stroke-width="5" stroke-linecap="round"/></g>')
def phone(x, y, s=1):
    return (f'<g transform="translate({x},{y}) scale({s})"><rect x="-38" y="-75" width="76" height="150" rx="14" fill="#263238"/><rect x="-31" y="-64" width="62" height="120" rx="6" fill="#64b5f6"/>'
            '<circle cx="0" cy="65" r="5" fill="#90a4ae"/><path d="M-18 -30 L0 -10 L18 -30" stroke="#fff" stroke-width="5" fill="none"/><circle cx="0" cy="20" r="14" fill="#fff" opacity=".8"/></g>')
def laptop(x, y, s=1):
    return (f'<g transform="translate({x},{y}) scale({s})"><rect x="-80" y="-55" width="160" height="100" rx="8" fill="#263238"/><rect x="-72" y="-47" width="144" height="84" rx="4" fill="#4dd0e1"/>'
            '<path d="M-100 55 H100 L88 68 H-88Z" fill="#b0bec5"/><path d="M-50 -20 H20 M-50 0 H40 M-50 18 H0" stroke="#fff" stroke-width="5" stroke-linecap="round" opacity=".8"/></g>')
def pill_cross(x, y, s=1):
    return (f'<g transform="translate({x},{y}) scale({s})"><rect x="-26" y="-80" width="52" height="160" rx="12" fill="#fff"/><rect x="-80" y="-26" width="160" height="52" rx="12" fill="#fff"/>'
            '<rect x="-26" y="-26" width="52" height="52" fill="#ef5350"/></g>')
def capsule(x, y, s=1, r=0):
    return (f'<g transform="translate({x},{y}) rotate({r}) scale({s})"><rect x="-50" y="-20" width="100" height="40" rx="20" fill="#fff"/><path d="M0 -20 H30 Q50 -20 50 0 Q50 20 30 20 H0Z" fill="#ffb74d"/></g>')
def cake(x, y, s=1):
    return (f'<g transform="translate({x},{y}) scale({s})"><rect x="-70" y="10" width="140" height="55" rx="10" fill="#8d5524"/><rect x="-60" y="-25" width="120" height="40" rx="8" fill="#f8bbd0"/>'
            '<path d="M-60 -15 Q-45 5 -30 -15 Q-15 5 0 -15 Q15 5 30 -15 Q45 5 60 -15" fill="#fff"/><rect x="-3" y="-55" width="6" height="30" fill="#ffd54f"/><ellipse cx="0" cy="-62" rx="6" ry="9" fill="#ff7043"/><circle cx="-35" cy="-30" r="7" fill="#e53935"/><circle cx="35" cy="-30" r="7" fill="#e53935"/></g>')
def bread(x, y, s=1):
    return (f'<g transform="translate({x},{y}) scale({s})"><path d="M-80 30 Q-90 -40 -30 -45 Q0 -60 30 -45 Q90 -40 80 30 Q80 50 60 50 H-60 Q-80 50 -80 30Z" fill="#e0a458"/><path d="M-40 -30 L-25 0 M0 -38 L15 -5 M38 -30 L50 0" stroke="#b9772f" stroke-width="7" stroke-linecap="round"/></g>')
def pencil(x, y, s=1, r=-35):
    return (f'<g transform="translate({x},{y}) rotate({r}) scale({s})"><rect x="-90" y="-14" width="150" height="28" fill="#ffca28"/><path d="M60 -14 L100 0 L60 14Z" fill="#ffe0b2"/><path d="M85 -5 L100 0 L85 5Z" fill="#37474f"/><rect x="-110" y="-14" width="20" height="28" rx="4" fill="#ef9a9a"/><rect x="-90" y="-14" width="150" height="8" fill="#fff" opacity=".25"/></g>')
def book(x, y, s=1, c="#7e57c2"):
    return (f'<g transform="translate({x},{y}) scale({s})"><rect x="-55" y="-70" width="110" height="140" rx="8" fill="{c}"/><rect x="-45" y="-70" width="8" height="140" fill="#000" opacity=".18"/><rect x="-25" y="-45" width="62" height="12" rx="3" fill="#fff" opacity=".85"/><rect x="-25" y="-25" width="42" height="8" rx="3" fill="#fff" opacity=".6"/></g>')
def lipstick(x, y, s=1):
    return (f'<g transform="translate({x},{y}) scale({s})"><rect x="-22" y="-5" width="44" height="75" rx="6" fill="#263238"/><rect x="-24" y="-18" width="48" height="16" fill="#cfd8dc"/><path d="M-18 -18 V-70 L18 -95 V-18Z" fill="#e91e63"/></g>')
def bottle(x, y, s=1, c="#f48fb1"):
    return (f'<g transform="translate({x},{y}) scale({s})"><rect x="-14" y="-95" width="28" height="22" rx="4" fill="#37474f"/><rect x="-10" y="-73" width="20" height="14" fill="#cfd8dc"/><rect x="-38" y="-59" width="76" height="130" rx="16" fill="{c}"/><rect x="-24" y="-20" width="48" height="50" rx="8" fill="#fff" opacity=".85"/></g>')
def wrench(x, y, s=1, r=-40):
    return (f'<g transform="translate({x},{y}) rotate({r}) scale({s})"><rect x="-12" y="-60" width="24" height="150" rx="10" fill="#cfd8dc"/><circle cx="0" cy="-70" r="34" fill="#cfd8dc"/><rect x="-14" y="-110" width="28" height="42" fill="#546e7a"/></g>')
def hammer(x, y, s=1, r=35):
    return (f'<g transform="translate({x},{y}) rotate({r}) scale({s})"><rect x="-9" y="-30" width="18" height="130" rx="6" fill="#a1704a"/><rect x="-55" y="-55" width="110" height="38" rx="8" fill="#90a4ae"/><rect x="-55" y="-55" width="30" height="38" rx="8" fill="#607d8b"/></g>')
def veg(x, y, s=1):
    return (f'<g transform="translate({x},{y}) scale({s})"><circle cx="-50" cy="10" r="34" fill="#e53935"/><path d="M-60 -22 Q-50 -40 -38 -22" fill="#2e7d32"/><path d="M10 -40 Q60 0 20 70 Q-10 20 10 -40Z" fill="#fb8c00"/><path d="M12 -40 Q20 -64 40 -60" stroke="#2e7d32" stroke-width="8" fill="none"/><ellipse cx="70" cy="30" rx="26" ry="38" fill="#7cb342"/></g>')
def diya(x, y, s=1):
    return (f'<g transform="translate({x},{y}) scale({s})"><path d="M-60 0 Q-55 50 0 50 Q55 50 60 0Z" fill="#e65100"/><path d="M-60 0 H60" stroke="#ffb74d" stroke-width="6"/>'
            '<path d="M0 -10 Q-26 -45 0 -85 Q26 -45 0 -10Z" fill="#ffca28"/><path d="M0 -14 Q-12 -38 0 -62 Q12 -38 0 -14Z" fill="#fff59d"/></g>')
def pot(x, y, s=1):
    return (f'<g transform="translate({x},{y}) scale({s})"><path d="M-55 -10 Q-70 70 0 75 Q70 70 55 -10Z" fill="#d84315"/><rect x="-62" y="-26" width="124" height="20" rx="8" fill="#bf360c"/>'
            '<path d="M-40 -30 Q-45 -70 -20 -80 Q-30 -55 0 -60 Q30 -55 20 -80 Q45 -70 40 -30Z" fill="#fff" opacity=".95"/><circle cx="0" cy="30" r="12" fill="#ffcc80"/></g>')
def sugarcane(x, y, s=1):
    return f'<g transform="translate({x},{y}) scale({s})"><rect x="-8" y="-120" width="16" height="190" rx="6" fill="#7cb342"/><path d="M-8 -60 H8 M-8 -10 H8 M-8 40 H8" stroke="#33691e" stroke-width="4"/><path d="M0 -120 Q-60 -150 -80 -100 M0 -110 Q50 -150 80 -105" stroke="#558b2f" stroke-width="10" fill="none" stroke-linecap="round"/></g>'
def star(x, y, r=14, c="#fff", op=1):
    pts = []
    import math
    for i in range(10):
        rr = r if i % 2 == 0 else r * .45; a = -math.pi / 2 + i * math.pi / 5
        pts.append(f"{x + rr * math.cos(a):.1f},{y + rr * math.sin(a):.1f}")
    return f'<polygon points="{" ".join(pts)}" fill="{c}" opacity="{op}"/>'
def tree(x, y, s=1):
    return (f'<g transform="translate({x},{y}) scale({s})"><rect x="-10" y="40" width="20" height="30" fill="#6d4c41"/><path d="M0 -85 L-50 -20 H-25 L-60 30 H-30 L-70 50 H70 L30 30 H60 L25 -20 H50Z" fill="#2e7d32"/>'
            + star(0, -92, 16, "#ffd54f") + '<circle cx="-18" cy="-10" r="6" fill="#ef5350"/><circle cx="20" cy="20" r="6" fill="#42a5f5"/><circle cx="-30" cy="38" r="6" fill="#ffca28"/></g>')
def crescent(x, y, s=1):
    return f'<g transform="translate({x},{y}) scale({s})"><path d="M30 -70 A70 70 0 1 0 30 70 A56 56 0 1 1 30 -70Z" fill="#fff59d"/>' + star(55, -20, 12, "#fff59d") + '</g>'
def balloon(x, y, c, s=1):
    return f'<g transform="translate({x},{y}) scale({s})"><ellipse cx="0" cy="0" rx="26" ry="34" fill="{c}"/><path d="M0 34 L-5 46 H5Z" fill="{c}"/><path d="M0 46 Q-8 80 0 110" stroke="#fff" stroke-width="2" fill="none" opacity=".7"/></g>'
def powder(x, y, c, r=40):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}" opacity=".75"/><circle cx="{x+r*.5}" cy="{y-r*.4}" r="{r*.6}" fill="{c}" opacity=".6"/>'
def lotus(x, y, s=1, c="#f48fb1"):
    return (f'<g transform="translate({x},{y}) scale({s})"><path d="M0 40 Q-50 10 -40 -40 Q-10 -20 0 40Z M0 40 Q50 10 40 -40 Q10 -20 0 40Z M0 40 Q-22 -10 0 -70 Q22 -10 0 40Z" fill="{c}"/><path d="M-60 45 Q0 70 60 45" stroke="#2e7d32" stroke-width="8" fill="none" stroke-linecap="round"/></g>')
def sun(x, y, r=50, c="#ffeb3b"):
    s = f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}"/>'
    import math
    for i in range(12):
        a = i * math.pi / 6
        s += f'<line x1="{x+(r+10)*math.cos(a):.1f}" y1="{y+(r+10)*math.sin(a):.1f}" x2="{x+(r+30)*math.cos(a):.1f}" y2="{y+(r+30)*math.sin(a):.1f}" stroke="{c}" stroke-width="6" stroke-linecap="round"/>'
    return s
def flag_rect(x, y, s=1):
    return f'<g transform="translate({x},{y}) scale({s})"><rect x="-4" y="-80" width="8" height="170" fill="#eceff1"/><rect x="4" y="-80" width="100" height="22" fill="#ff9933"/><rect x="4" y="-58" width="100" height="22" fill="#fff"/><rect x="4" y="-36" width="100" height="22" fill="#138808"/><circle cx="54" cy="-47" r="8" fill="none" stroke="#1a237e" stroke-width="2"/></g>'
def umbrella(x, y, s=1):
    return f'<g transform="translate({x},{y}) scale({s})"><path d="M-80 0 Q-80 -80 0 -80 Q80 -80 80 0 Q60 -14 40 0 Q20 -14 0 0 Q-20 -14 -40 0 Q-60 -14 -80 0Z" fill="#42a5f5"/><path d="M0 0 V70 Q0 90 -20 85" stroke="#fff" stroke-width="7" fill="none" stroke-linecap="round"/></g>'
def drops(x, y, n=14, seed=1):
    r = random.Random(seed); return "".join(f'<path d="M{x+r.randint(-300,300)} {y+r.randint(-120,120)} q-5 12 0 16 q5 -4 0 -16Z" fill="#fff" opacity=".5"/>' for _ in range(n))

W, H = 1200, 360
BAN = {
 "grocery": ("#0e9f8e", "#2ec4b6", lambda: basket(930, 190, 1.7) + veg(720, 215, 1.3)),
 "supermarket": ("#1565c0", "#26a69a", lambda: cart(900, 190, 1.9)),
 "fruits_veg": ("#2e9e4f", "#8bc34a", lambda: veg(900, 190, 2.0) + circles(5, W, H, 6, ["#fff"], 8, 24, .25)),
 "clothing": ("#c2185b", "#f06292", lambda: hanger_dress(930, 190, 1.6) + shirt(740, 200, 1.4, "#ffe0ec")),
 "footwear": ("#e65100", "#ffa726", lambda: shoe(900, 200, 1.9) + shoe(700, 235, 1.1, "#ffe0b2")),
 "electronics": ("#283593", "#00acc1", lambda: laptop(900, 205, 1.6) + phone(740, 190, 1.2)),
 "pharmacy": ("#00796b", "#4db6ac", lambda: pill_cross(920, 190, 1.4) + capsule(740, 130, 1.1, -25) + capsule(760, 260, 1, 20)),
 "bakery": ("#a1662f", "#f2b26b", lambda: cake(900, 200, 1.7) + bread(715, 245, 1.0)),
 "stationery": ("#5e35b1", "#7986cb", lambda: book(900, 190, 1.4) + pencil(750, 200, 1.3) + book(1030, 215, 1.0, "#26a69a")),
 "cosmetics": ("#ad1457", "#f48fb1", lambda: lipstick(880, 200, 1.5) + bottle(1000, 200, 1.2) + bottle(760, 225, 1.0, "#ce93d8")),
 "hardware": ("#37474f", "#78909c", lambda: hammer(820, 200, 1.6) + wrench(980, 200, 1.4)),
 "general": ("#00838f", "#4dd0e1", lambda: basket(900, 200, 1.5) + book(740, 215, 0.9, "#ffb300") + bottle(1030, 220, 0.9, "#80cbc4")),
}
def write(path, s):
    os.makedirs(os.path.dirname(path), exist_ok=True); open(path, "w", encoding="utf-8").write(s)

for k, (c1, c2, fn) in BAN.items():
    body = circles(sum(map(ord,k)) % 1000, W, H, 14, ["#fff"], 20, 110, .08) + fn()
    write(f"{OUT}/banners/{k}.svg", svg(W, H, c1, c2, body))
CAT = {"grocery": "grocery", "supermarket": "supermarket", "fruits_veg": "fruits_veg", "clothing": "clothing", "footwear": "footwear",
       "electronics": "electronics", "pharmacy": "pharmacy", "bakery": "bakery", "stationery": "stationery", "cosmetics": "cosmetics",
       "hardware": "hardware", "general": "general", "other": "general"}
SQ = {"grocery": basket, "supermarket": cart, "fruits_veg": veg, "clothing": hanger_dress, "footwear": shoe, "electronics": laptop,
      "pharmacy": pill_cross, "bakery": cake, "stationery": book, "cosmetics": lipstick, "hardware": hammer, "general": basket}
for k, b in CAT.items():
    c1, c2, _ = BAN[b]
    body = circles(sum(map(ord,k)) % 777, 400, 260, 8, ["#fff"], 14, 70, .1) + SQ[b](200, 135, 1.25)
    write(f"{OUT}/categories/{k}.svg", svg(400, 260, c1, c2, body))

FW, FH = 640, 380
FEST = {
 "pongal": ("#f9a825", "#e65100", lambda: sun(480, 90, 46, "#fff59d") + pot(300, 240, 1.7) + sugarcane(110, 240, 1.2) + sugarcane(540, 250, 1.0)),
 "deepavali": ("#311b92", "#d81b60", lambda: "".join(star(x, y, r, "#ffd54f", .9) for x, y, r in [(80, 60, 10), (560, 80, 12), (200, 40, 7), (460, 40, 8), (100, 160, 6)]) + diya(200, 260, 1.5) + diya(440, 260, 1.5) + diya(320, 230, 2.0)),
 "karthigai": ("#1a237e", "#ef6c00", lambda: "".join(diya(70 + i * 100, 300, .8) for i in range(6)) + diya(320, 180, 1.8) + "".join(star(x, y, 7, "#ffe082", .8) for x, y in [(90, 60), (540, 90), (300, 40)])),
 "christmas": ("#b71c1c", "#1b5e20", lambda: tree(320, 205, 1.9) + "".join(star(x, y, 8, "#fff", .8) for x, y in [(80, 60), (540, 80), (180, 120), (470, 150), (120, 220)])),
 "new_year": ("#0d1b4a", "#6a1b9a", lambda: "".join(star(x, y, r, c, .95) for x, y, r, c in [(120, 90, 18, "#ffd54f"), (320, 60, 24, "#fff"), (520, 110, 16, "#ff80ab"), (220, 200, 12, "#80d8ff"), (440, 230, 20, "#ffd54f")]) + balloon(150, 250, "#ec407a") + balloon(500, 240, "#26c6da", 1.1)),
 "tamil_new_year": ("#2e7d32", "#fbc02d", lambda: sun(320, 100, 52, "#fff59d") + lotus(320, 270, 1.8, "#f8bbd0") + veg(130, 260, 1.0)),
 "holi": ("#8e24aa", "#00bcd4", lambda: powder(120, 120, "#ff4081", 70) + powder(300, 90, "#ffeb3b", 60) + powder(500, 140, "#00e676", 70) + powder(220, 270, "#448aff", 65) + powder(440, 280, "#ff6e40", 55)),
 "shivaratri": ("#0d1642", "#37474f", lambda: crescent(320, 160, 1.5) + "".join(star(x, y, 6, "#fff", .7) for x, y in [(80, 60), (560, 90), (150, 250), (500, 260)])),
 "eid": ("#004d40", "#00897b", lambda: crescent(320, 170, 1.9) + "".join(star(x, y, r, "#fff59d", .9) for x, y, r in [(110, 80, 12), (520, 70, 14), (160, 250, 9), (500, 250, 10)])),
 "ganesh": ("#ef6c00", "#c62828", lambda: lotus(320, 250, 2.0, "#ffe0b2") + sun(320, 100, 44, "#fff176") + "".join(diya(x, 320, .6) for x in (100, 540))),
 "navaratri": ("#ad1457", "#ff8f00", lambda: lotus(320, 240, 2.2, "#fff") + "".join(diya(x, 320, .7) for x in (90, 230, 410, 550)) + star(320, 60, 18, "#ffd54f")),
 "onam": ("#1b5e20", "#fdd835", lambda: lotus(320, 250, 1.8, "#fff59d") + powder(320, 150, "#ff7043", 36) + powder(250, 150, "#fdd835", 28) + powder(390, 150, "#ec407a", 28) + veg(120, 260, 1.0)),
 "valentines": ("#ad1457", "#ff5252", lambda: "".join(f'<path d="M{x} {y+14} C{x-40} {y-20} {x-10} {y-50} {x} {y-24} C{x+10} {y-50} {x+40} {y-20} {x} {y+14}Z" fill="#fff" opacity="{o}" transform="scale(1)"/>' for x, y, o in [(320, 200, .95), (150, 120, .5), (500, 130, .55), (220, 300, .4), (450, 290, .45)])),
 "flag": ("#ff9933", "#138808", lambda: flag_rect(280, 200, 1.9) + "".join(star(x, y, 8, "#fff", .8) for x, y in [(90, 70), (550, 90), (120, 280), (520, 290)])),
 "school": ("#1976d2", "#26a69a", lambda: book(200, 210, 1.5) + pencil(360, 230, 1.5) + book(470, 215, 1.1, "#ff7043")),
 "summer": ("#ff8f00", "#ffd54f", lambda: sun(320, 130, 70, "#fff176") + "".join(f'<path d="M0 {300+i*14} Q80 {285+i*14} 160 {300+i*14} T320 {300+i*14} T480 {300+i*14} T640 {300+i*14}" stroke="#fff" stroke-width="5" fill="none" opacity=".5"/>' for i in range(3))),
 "monsoon": ("#37474f", "#0277bd", lambda: umbrella(320, 190, 1.8) + drops(320, 190, 26, 4)),
 "generic": ("#0e9f8e", "#1e88e5", lambda: "".join(star(x, y, r, "#fff", .8) for x, y, r in [(120, 90, 14), (320, 60, 22), (520, 110, 14), (220, 250, 10), (440, 260, 16)]) + lotus(320, 250, 1.6, "#fff")),
}
for k, (c1, c2, fn) in FEST.items():
    body = circles(sum(map(ord,k)) % 555, FW, FH, 10, ["#fff"], 20, 90, .07) + fn()
    write(f"{OUT}/festivals/{k}.svg", svg(FW, FH, c1, c2, body))
print("assets written:", len(BAN), "banners,", len(CAT), "category tiles,", len(FEST), "festival cards")
