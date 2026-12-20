#!/usr/bin/env python3
"""HDRG100 şasi plakaları: lazer kesim için DXF, SVG ve PDF üretir.

Kullanım:
    pip3 install ezdxf shapely
    python3 docs/sasi/sasi_ciz.py

Çıktı (birim mm, ölçek 1:1, yalnız kesim çizgileri). Her kalınlık ayrı dosya,
.svg ve .pdf aynı çizimin DXF açılmazsa kullanılacak halleri:
    docs/sasi/HDRG100_sasi_5mm.dxf/.svg/.pdf   5 mm pleksi: Kat 1 (180 x 110 mm)
    docs/sasi/HDRG100_sasi_3mm.dxf/.svg/.pdf   3 mm pleksi: Kat 2, Kat 3, üç kutu çerçevesi (370 x 350 mm)

Malzeme döküm (cast) pleksi. Motorlar, pil ve braketler Kat 1'de olduğu için o 5 mm;
üstteki katlar yalnız kartları ve kutuyu taşıdığı için 3 mm. Üç çerçeve üst üste 9 mm kenar yapar.
Koordinatlar plaka merkezine göre; +x robotun sağı, +y robotun önü (istasyona bakan taraf).
İlaç kutusu farklı boyuttaysa yalnız KUTU_PENCERE değerlerini değiştirip betiği yeniden çalıştırın.
Betik her çalıştığında delikler arası et kalınlığını kontrol eder; sorun varsa dosya yazmaz.
"""
import math
import os
import sys

# ---------------- ana ölçüler (mm) ----------------
PLAKA_EN = 180.0        # sağ-sol (teker ekseni yönünde)
PLAKA_BOY = 110.0       # ön-arka
PLAKA_KOSE_R = 6.0
KALINLIK = 5.0          # Kat 1 (3D baskı betiği tüm plakalar için bunu kullanır)
UST_KALINLIK = 3.0      # Kat 2, Kat 3 ve çerçeveler

SAPLAMA_X = 80.0        # M5 saplama delikleri (±80, ±45)
SAPLAMA_Y = 45.0
SAPLAMA_D = 5.5

M3_D = 3.4
M3_KANAL = 3.5          # braket kanallarının genişliği

# 37 mm motor L-braketi (3 mm çelik, taban 40 x 43): taban delikleri 30 x 24 aralıklı.
# Braketin dış yüzü plaka kenarına gelir. Kanallar delik merkezini kenardan
# 7-16 mm ve 31-40 mm arasında kaydırmaya izin verir.
BRAKET_DELIK_Y = 15.0
BRAKET_KANAL_1 = (7.0, 16.0)
BRAKET_KANAL_2 = (31.0, 40.0)

KUTU_PENCERE = (126.0, 68.0)   # kutu yuvası iç ölçüsü (sağ-sol, ön-arka); Parol kutusu en çok 120 x 65
KUTU_PENCERE_R = 4.0

MIN_ET = 3.0            # iki kesim arası ve kesimle kenar arası en az et kalınlığı
PULLU_SOMUN_R = 6.0     # saplama pulunun yarıçapı (M5 pul Ø10 + pay)

BURADA = os.path.dirname(os.path.abspath(__file__))


# ---------------- şekiller ----------------
def daire(x, y, d, ad=""):
    return {"t": "daire", "x": x, "y": y, "d": d, "ad": ad}


def kanal(x1, y1, x2, y2, w, ad=""):
    # iki merkez arasında yuvarlak uçlu kanal (toplam boy = merkezler arası + w)
    return {"t": "kanal", "x1": x1, "y1": y1, "x2": x2, "y2": y2, "w": w, "ad": ad}


def pencere(x, y, w, h, r, ad=""):
    return {"t": "pencere", "x": x, "y": y, "w": w, "h": h, "r": r, "ad": ad}


def saplama_delikleri():
    return [daire(sx * SAPLAMA_X, sy * SAPLAMA_Y, SAPLAMA_D, "saplama")
            for sx in (-1, 1) for sy in (1, -1)]


def kat1():
    k = saplama_delikleri()
    yarim = PLAKA_EN / 2
    for sx in (-1, 1):
        for sy in (-1, 1):
            for a, b in (BRAKET_KANAL_1, BRAKET_KANAL_2):
                k.append(kanal(sx * (yarim - a), sy * BRAKET_DELIK_Y,
                               sx * (yarim - b), sy * BRAKET_DELIK_Y, M3_KANAL, "braket"))
    # motor/enkoder kabloları (arka)
    for sx in (-1, 1):
        k.append(kanal(sx * 18, -42, sx * 34, -42, 9.0, "kablo"))
    # pil kayışı (20 mm cırt bant)
    for sy in (-1, 1):
        k.append(kanal(-11, sy * 34, 11, sy * 34, 4.0, "kayis"))
    # ön kenar: TSOP, VL53L0X, şarj pedi ve istasyon anahtarı için M3 sırası
    for x in range(-60, 61, 20):
        k.append(daire(float(x), 48.0, M3_D, "on_sira"))
    return k


def kat2():
    k = saplama_delikleri()
    for sx in (-1, 1):
        for sy in (-1, 1):
            k.append(kanal(sx * 50, sy * 42, sx * 64, sy * 42, 9.0, "kablo"))
    return k


def kat3():
    k = saplama_delikleri()
    k.append(kanal(-10, 0, 10, 0, 10.0, "anahtar"))   # kutu anahtarının kolu
    return k


def cerceve():
    k = saplama_delikleri()
    w, h = KUTU_PENCERE
    k.append(pencere(0, 0, w, h, KUTU_PENCERE_R, "kutu"))
    return k


PARCALAR = [
    ("KAT1", "Kat 1 (alt)", kat1()),
    ("KAT2", "Kat 2 (orta)", kat2()),
    ("KAT3", "Kat 3 (üst)", kat3()),
    ("CERCEVE_A", "Kutu çerçevesi A", cerceve()),
    ("CERCEVE_B", "Kutu çerçevesi B", cerceve()),
    ("CERCEVE_C", "Kutu çerçevesi C", cerceve()),
]

# kalınlığa göre kesim dosyaları: (dosya adı kökü, kalınlık, parçalar)
KESIM_DOSYALARI = [
    ("HDRG100_sasi_5mm", KALINLIK, [p for p in PARCALAR if p[0] == "KAT1"]),
    ("HDRG100_sasi_3mm", UST_KALINLIK, [p for p in PARCALAR if p[0] != "KAT1"]),
]


# ---------------- çizgi verisi (DXF ve önizleme ortak) ----------------
def yuvarlak_dikdortgen(cx, cy, w, h, r):
    # saat yönünün tersine; her köşe 90° yay. [(x, y, bulge), ...]
    x0, x1 = cx - w / 2, cx + w / 2
    y0, y1 = cy - h / 2, cy + h / 2
    b = math.tan(math.radians(90) / 4)
    return [
        (x0 + r, y0, 0), (x1 - r, y0, b),
        (x1, y0 + r, 0), (x1, y1 - r, b),
        (x1 - r, y1, 0), (x0 + r, y1, b),
        (x0, y1 - r, 0), (x0, y0 + r, b),
    ]


def kanal_noktalari(s):
    x1, y1, x2, y2, r = s["x1"], s["y1"], s["x2"], s["y2"], s["w"] / 2
    L = math.hypot(x2 - x1, y2 - y1)
    ux, uy = (x2 - x1) / L, (y2 - y1) / L
    nx, ny = -uy, ux
    # yarım daire yaylar saat yönünde -> bulge -1
    return [
        (x1 + nx * r, y1 + ny * r, 0), (x2 + nx * r, y2 + ny * r, -1),
        (x2 - nx * r, y2 - ny * r, 0), (x1 - nx * r, y1 - ny * r, -1),
    ]


def dis_hat():
    return yuvarlak_dikdortgen(0, 0, PLAKA_EN, PLAKA_BOY, PLAKA_KOSE_R)


# ---------------- kontrol ----------------
def sekil_poligon(s):
    from shapely.geometry import Point, LineString, box
    if s["t"] == "daire":
        return Point(s["x"], s["y"]).buffer(s["d"] / 2, 64)
    if s["t"] == "kanal":
        return LineString([(s["x1"], s["y1"]), (s["x2"], s["y2"])]).buffer(s["w"] / 2, 64)
    r = s["r"]
    return box(s["x"] - s["w"] / 2 + r, s["y"] - s["h"] / 2 + r,
               s["x"] + s["w"] / 2 - r, s["y"] + s["h"] / 2 - r).buffer(r, 64)


def kontrol():
    from shapely.geometry import Point, box
    hatalar = []
    hx, hy = PLAKA_EN / 2, PLAKA_BOY / 2
    plaka = box(-hx + PLAKA_KOSE_R, -hy + PLAKA_KOSE_R,
                hx - PLAKA_KOSE_R, hy - PLAKA_KOSE_R).buffer(PLAKA_KOSE_R, 64)
    for kod, _, sekiller in PARCALAR:
        polis = [(s, sekil_poligon(s)) for s in sekiller]
        for s, p in polis:
            et = plaka.exterior.distance(p)
            if not plaka.contains(p) or et < MIN_ET:
                hatalar.append(f"{kod}: {s['ad']} kenara çok yakın ({et:.2f} mm)")
        for i in range(len(polis)):
            for j in range(i + 1, len(polis)):
                d = polis[i][1].distance(polis[j][1])
                if d < MIN_ET:
                    hatalar.append(f"{kod}: {polis[i][0]['ad']} ile {polis[j][0]['ad']} arası {d:.2f} mm")
        # saplama pulu başka bir kesimin üstüne binmesin
        for s, p in polis:
            if s["ad"] == "saplama":
                pul = Point(s["x"], s["y"]).buffer(PULLU_SOMUN_R, 64)
                for s2, p2 in polis:
                    if s2 is not s and s2["ad"] != "saplama" and pul.intersects(p2):
                        hatalar.append(f"{kod}: saplama pulu {s2['ad']} kesimine biniyor")
    # kat 1: braket tabanı (40 x 43) ve motor gövdesi altında başka kesim olmasın
    taban_sag = box(PLAKA_EN / 2 - 43, -20, PLAKA_EN / 2, 20)
    taban_sol = box(-PLAKA_EN / 2, -20, -PLAKA_EN / 2 + 43, 20)
    for s in [p for p in PARCALAR if p[0] == "KAT1"][0][2]:
        if s["ad"] in ("braket",):
            continue
        p = sekil_poligon(s)
        if p.intersects(taban_sag) or p.intersects(taban_sol):
            hatalar.append(f"KAT1: {s['ad']} braket tabanının altında kalıyor")
    w, h = KUTU_PENCERE
    if w > PLAKA_EN - 2 * 25 or h > PLAKA_BOY - 2 * 15:
        hatalar.append("kutu penceresi saplamalara çok yakın, daha büyük kutu için plakayı büyütün")
    return hatalar


# ---------------- kesim yerleşimi (DXF, SVG ve PDF ortak) ----------------
ARALIK = 10.0
SAYFA_PAYI = 5.0   # svg ve pdf'te çizginin sayfa kenarında kırpılmaması için


def yerlesim(parcalar):
    # en çok iki sütun -> (sütun, satır, genişlik, yükseklik)
    sutun = min(2, len(parcalar))
    satir = (len(parcalar) + 1) // 2
    return (sutun, satir, sutun * PLAKA_EN + (sutun - 1) * ARALIK,
            satir * PLAKA_BOY + (satir - 1) * ARALIK)


def konturlar(parcalar):
    # iki sütun yerleşim, hepsi pozitif bölgede (sol alt köşe 0,0)
    # ("daire", cx, cy, r) ya da ("poli", [(x, y, bulge), ...]) döner
    sutun, satir, _, _ = yerlesim(parcalar)
    out = []
    for n, (kod, _, sekiller) in enumerate(parcalar):
        ox = (n % sutun) * (PLAKA_EN + ARALIK) + PLAKA_EN / 2
        oy = (satir - 1 - n // sutun) * (PLAKA_BOY + ARALIK) + PLAKA_BOY / 2
        out.append(("poli", [(x + ox, y + oy, b) for x, y, b in dis_hat()]))
        for s in sekiller:
            if s["t"] == "daire":
                out.append(("daire", s["x"] + ox, s["y"] + oy, s["d"] / 2))
            elif s["t"] == "kanal":
                out.append(("poli", [(x + ox, y + oy, b) for x, y, b in kanal_noktalari(s)]))
            else:
                pts = yuvarlak_dikdortgen(s["x"], s["y"], s["w"], s["h"], s["r"])
                out.append(("poli", [(x + ox, y + oy, b) for x, y, b in pts]))
    return out


def bulge_yay(a, b, bulge):
    # a'dan b'ye bulge'lı yay -> merkez, başlangıç açısı, tarama açısı (saat yönü tersi +)
    (x1, y1), (x2, y2) = a, b
    c = math.hypot(x2 - x1, y2 - y1)
    teta = 4 * math.atan(bulge)
    h = c * (1 - bulge * bulge) / (4 * bulge)
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    nx, ny = -(y2 - y1) / c, (x2 - x1) / c
    cx, cy = mx + h * nx, my + h * ny
    return cx, cy, math.hypot(x1 - cx, y1 - cy), math.atan2(y1 - cy, x1 - cx), teta


def bezier_parcalari(cx, cy, r, a0, tarama):
    # yayı en fazla 90°'lik kübik bezier parçalarına böler
    n = max(1, math.ceil(abs(tarama) / (math.pi / 2) - 1e-9))
    d = tarama / n
    k = 4 / 3 * math.tan(d / 4)
    out = []
    for i in range(n):
        t0, t1 = a0 + i * d, a0 + (i + 1) * d
        p0 = (cx + r * math.cos(t0), cy + r * math.sin(t0))
        p3 = (cx + r * math.cos(t1), cy + r * math.sin(t1))
        p1 = (p0[0] - k * r * math.sin(t0), p0[1] + k * r * math.cos(t0))
        p2 = (p3[0] + k * r * math.sin(t1), p3[1] - k * r * math.cos(t1))
        out.append((p1, p2, p3))
    return out


# ---------------- DXF ----------------
def dxf_yaz(yol, parcalar):
    import ezdxf
    doc = ezdxf.new("R2000", setup=False)
    doc.units = ezdxf.units.MM
    doc.header["$MEASUREMENT"] = 1
    doc.layers.add("KESIM", color=7)
    msp = doc.modelspace()
    at = {"layer": "KESIM"}
    for k in konturlar(parcalar):
        if k[0] == "daire":
            msp.add_circle((k[1], k[2]), k[3], dxfattribs=at)
        else:
            msp.add_lwpolyline(k[1], format="xyb", close=True, dxfattribs=at)
    _, _, genislik, yukseklik = yerlesim(parcalar)
    # bazı lazer programları dosyayı açınca bu sınırlara yakınlaşıyor
    msp.dxf.extmin = (0, 0, 0)
    msp.dxf.extmax = (genislik, yukseklik, 0)
    msp.dxf.limmin = (0, 0)
    msp.dxf.limmax = (genislik, yukseklik)
    doc.header["$EXTMIN"] = (0, 0, 0)
    doc.header["$EXTMAX"] = (genislik, yukseklik, 0)
    doc.saveas(yol)
    return yol


# ---------------- SVG ----------------
def svg_yaz(yol, parcalar):
    # 1 birim = 1 mm; svg'de y aşağı doğru olduğu için y çevrilir
    _, _, GENISLIK, H = yerlesim(parcalar)
    m = SAYFA_PAYI

    def p(x, y):
        return f"{x:.4f},{H - y:.4f}"

    cizgiler = []
    for k in konturlar(parcalar):
        if k[0] == "daire":
            cizgiler.append(f'<circle cx="{k[1]:.4f}" cy="{H - k[2]:.4f}" r="{k[3]:.4f}"/>')
            continue
        pts = k[1]
        d = "M" + p(pts[0][0], pts[0][1])
        for i, (x, y, b) in enumerate(pts):
            x2, y2, _ = pts[(i + 1) % len(pts)]
            if abs(b) < 1e-12:
                d += " L" + p(x2, y2)
            else:
                _, _, r, _, teta = bulge_yay((x, y), (x2, y2), b)
                buyuk = 1 if abs(teta) > math.pi + 1e-9 else 0
                yon = 0 if b > 0 else 1   # y çevrilince saat yönü tersi -> sweep 0
                d += f" A{r:.4f},{r:.4f} 0 {buyuk} {yon} " + p(x2, y2)
        cizgiler.append(f'<path d="{d} Z"/>')
    svg = (f'<?xml version="1.0" encoding="UTF-8"?>\n'
           f'<svg xmlns="http://www.w3.org/2000/svg" width="{GENISLIK + 2 * m:g}mm" height="{H + 2 * m:g}mm" '
           f'viewBox="0 0 {GENISLIK + 2 * m:g} {H + 2 * m:g}">\n'
           f'<g transform="translate({m:g},{m:g})" fill="none" stroke="#000000" stroke-width="0.1">\n'
           + "\n".join(cizgiler) + "\n</g>\n</svg>\n")
    with open(yol, "w", encoding="utf-8") as fh:
        fh.write(svg)
    return yol


# ---------------- PDF (vektör, gerçek boyut) ----------------
def pdf_yaz(yol, parcalar, kalinlik):
    s = 72 / 25.4   # mm -> pt
    m = SAYFA_PAYI * s
    _, _, genislik, yukseklik = yerlesim(parcalar)
    W, H = genislik * s + 2 * m, yukseklik * s + 2 * m

    def q(x, y):
        return f"{x * s:.3f} {y * s:.3f}"

    ops = [f"1 0 0 1 {m:.3f} {m:.3f} cm", "0 0 0 RG", f"{0.1 * s:.3f} w", "1 J 1 j"]
    for k in konturlar(parcalar):
        if k[0] == "daire":
            cx, cy, r = k[1], k[2], k[3]
            ops.append(q(cx + r, cy) + " m")
            for p1, p2, p3 in bezier_parcalari(cx, cy, r, 0.0, 2 * math.pi):
                ops.append(f"{q(*p1)} {q(*p2)} {q(*p3)} c")
            ops.append("h S")
            continue
        pts = k[1]
        ops.append(q(pts[0][0], pts[0][1]) + " m")
        for i, (x, y, b) in enumerate(pts):
            x2, y2, _ = pts[(i + 1) % len(pts)]
            if abs(b) < 1e-12:
                ops.append(q(x2, y2) + " l")
            else:
                cx, cy, r, a0, teta = bulge_yay((x, y), (x2, y2), b)
                for p1, p2, p3 in bezier_parcalari(cx, cy, r, a0, teta):
                    ops.append(f"{q(*p1)} {q(*p2)} {q(*p3)} c")
        ops.append("h S")
    icerik = "\n".join(ops).encode("ascii")
    nesneler = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {W:.3f} {H:.3f}] "
         f"/Contents 4 0 R /Resources << >> >>").encode("ascii"),
        f"<< /Length {len(icerik)} >>\nstream\n".encode("ascii") + icerik + b"\nendstream",
        f"<< /Title (HDRG100 sasi {kalinlik:g} mm kesim) >>".encode("ascii"),
    ]
    veri = b"%PDF-1.4\n"
    ofs = []
    for i, n in enumerate(nesneler, 1):
        ofs.append(len(veri))
        veri += f"{i} 0 obj\n".encode("ascii") + n + b"\nendobj\n"
    xref = len(veri)
    veri += f"xref\n0 {len(nesneler) + 1}\n0000000000 65535 f \n".encode("ascii")
    for o in ofs:
        veri += f"{o:010d} 00000 n \n".encode("ascii")
    veri += (f"trailer\n<< /Size {len(nesneler) + 1} /Root 1 0 R /Info 5 0 R >>\n"
             f"startxref\n{xref}\n%%EOF\n").encode("ascii")
    with open(yol, "wb") as fh:
        fh.write(veri)
    return yol


if __name__ == "__main__":
    h = kontrol()
    if h:
        print("HATA, dosyalar yazılmadı:")
        for satir in h:
            print("  -", satir)
        sys.exit(1)
    print("kontrol tamam: en az et kalınlığı", MIN_ET, "mm")
    for kok, kalinlik, parcalar in KESIM_DOSYALARI:
        yol = os.path.join(BURADA, kok)
        print(f"{kalinlik:g} mm:", ", ".join(p[1] for p in parcalar))
        print("  yazıldı:", dxf_yaz(yol + ".dxf", parcalar))
        print("  yazıldı:", svg_yaz(yol + ".svg", parcalar))
        print("  yazıldı:", pdf_yaz(yol + ".pdf", parcalar, kalinlik))
