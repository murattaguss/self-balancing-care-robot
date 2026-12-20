#!/usr/bin/env python3
"""HDRG100 şasi: 3D yazıcı için STL ve STEP dosyaları üretir.

Kullanım:
    pip3 install ezdxf shapely manifold3d numpy gmsh
    python3 docs/sasi/sasi_3d.py

Plaka ölçüleri lazer sürümüyle (sasi_ciz.py) aynı. Baskıda delikler biraz dar çıktığı için
delikler 0,2-0,3 mm büyük çizilir. Lazer sürümünden farkları:
  - iki kutu çerçevesi yerine Kat 3'ün üstünde duvarlı tek parça kutu yuvası
  - katlar arası yükseklik basılı ara borularla sabit (45 ve 55 mm)

Çıktı: docs/sasi/3d/*.stl ve *.step (birim mm). STEP'te yaylar ve delikler gerçek daire,
atölyeler genelde bunu ister; STL dilimleyiciye doğrudan atılabilir.
"""
import math
import os
import struct
import sys

import numpy as np

BURADA = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BURADA)
import sasi_ciz as S  # noqa: E402

# ---------------- baskı payları ----------------
S.M3_D = 3.6
S.M3_KANAL = 3.7
S.SAPLAMA_D = 5.8

KAT_ARASI_1 = 45.0      # Kat 1 üstü -> Kat 2 altı
KAT_ARASI_2 = 55.0      # Kat 2 üstü -> Kat 3 altı
BORU_DIS = 12.0
BORU_IC = 5.8

DUVAR_KAL = 3.0         # kutu yuvası duvarı
DUVAR_YUK = 15.0        # Kat 3 üst yüzünden itibaren (kutu 35 mm yüksekliğe kadar)
OYUK_R = 15.0           # kutuyu tutmak için parmak oyuğu
OYUK_DERIN = 8.0

# sensör ayağı: Kat 1'in ön kenarındaki M3 sırasına vidalanan L parça. Dikey kanala
# delikli pertinaks (TSOP'lar, VL53L0X, şarj pedi) istenen yükseklikte vidalanır.
AYAK_EN = 20.0
AYAK_TABAN_DERIN = 14.0     # arka kenardan delik merkezine 7 mm -> plakada y = 48
AYAK_TABAN_KAL = 4.0
AYAK_DUVAR_KAL = 3.5        # ön yüzü plaka kenarıyla aynı hizada (y = 55)
AYAK_YUK = 40.0             # Kat 2'nin altına 5 mm kalır
AYAK_KANAL = (10.0, 34.0)   # dikey kanalın merkez aralığı (tabandan)
AYAK_DESTEK = 9.0           # yan üçgen destekler
AYAK_DESTEK_KAL = 3.0

# TSOP4038 siperi: gövde 6 x 5,6 x 6,95 mm; siper önden geçirilip yapıştırılır.
SIPER_IC = (6.8, 7.8)       # baskı payıyla
SIPER_DUVAR = 1.2
SIPER_BOY = 20.0

CIKTI = os.path.join(BURADA, "3d")


def ayrik(pts, adim_derece=4.0):
    # bulge'lı konturu çokgene çevirir (saat yönü tersi)
    out = []
    n = len(pts)
    for i in range(n):
        x, y, b = pts[i]
        x2, y2, _ = pts[(i + 1) % n]
        out.append((x, y))
        if abs(b) > 1e-12:
            cx, cy, r, a0, teta = S.bulge_yay((x, y), (x2, y2), b)
            k = max(2, int(math.ceil(abs(math.degrees(teta)) / adim_derece)))
            for j in range(1, k):
                a = a0 + teta * j / k
                out.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return np.array(out)


def daire_cokgen(x, y, r, n=72):
    return np.array([(x + r * math.cos(2 * math.pi * i / n), y + r * math.sin(2 * math.pi * i / n))
                     for i in range(n)])


def kesit(sekiller):
    from manifold3d import CrossSection, FillRule
    konturlar = [ayrik(S.dis_hat())]
    for s in sekiller:
        if s["t"] == "daire":
            konturlar.append(daire_cokgen(s["x"], s["y"], s["d"] / 2))
        elif s["t"] == "kanal":
            konturlar.append(ayrik(S.kanal_noktalari(s)))
        else:
            konturlar.append(ayrik(S.yuvarlak_dikdortgen(s["x"], s["y"], s["w"], s["h"], s["r"])))
    return CrossSection(konturlar, FillRule.EvenOdd)


def plaka(sekiller):
    from manifold3d import Manifold
    return Manifold.extrude(kesit(sekiller), S.KALINLIK)


def kat3_kutu_yuvasi():
    from manifold3d import Manifold, CrossSection, FillRule
    taban = plaka(S.kat3())
    w, h = S.KUTU_PENCERE
    r = S.KUTU_PENCERE_R
    dis = ayrik(S.yuvarlak_dikdortgen(0, 0, w + 2 * DUVAR_KAL, h + 2 * DUVAR_KAL, r + DUVAR_KAL))
    ic = ayrik(S.yuvarlak_dikdortgen(0, 0, w, h, r))
    halka = Manifold.extrude(CrossSection([dis, ic], FillRule.EvenOdd), DUVAR_YUK).translate((0, 0, S.KALINLIK))
    yuva = taban + halka
    # ön ve arka duvarda parmak oyuğu (silindir ekseni y yönünde)
    ust = S.KALINLIK + DUVAR_YUK
    zc = ust - OYUK_DERIN + OYUK_R
    silindir = Manifold.cylinder(h + 4 * DUVAR_KAL + 10, OYUK_R, circular_segments=96, center=True)
    silindir = silindir.rotate((90, 0, 0)).translate((0, 0, zc))
    return yuva - silindir


def ara_boru(boy):
    from manifold3d import Manifold
    dis = Manifold.cylinder(boy, BORU_DIS / 2, circular_segments=96)
    ic = Manifold.cylinder(boy + 2, BORU_IC / 2, circular_segments=72).translate((0, 0, -1))
    return dis - ic


def _ayak_olculeri():
    w, d, tb, td, h = AYAK_EN, AYAK_TABAN_DERIN, AYAK_TABAN_KAL, AYAK_DUVAR_KAL, AYAK_YUK
    # yerel eksen: x sağ-sol (merkez 0), y arka (0) -> ön (d), z yukarı
    delik_y = 7.0   # arka kenar plakada y = 41'e gelir, delik y = 48 sırasına oturur
    return w, d, tb, td, h, delik_y


def sensor_ayagi():
    from manifold3d import Manifold
    w, d, tb, td, h, dy = _ayak_olculeri()
    taban = Manifold.cube((w, d, tb)).translate((-w / 2, 0, 0))
    duvar = Manifold.cube((w, td, h)).translate((-w / 2, d - td, 0))
    govde = taban + duvar
    for sx in (-1, 1):
        x0 = sx * (w / 2) - (AYAK_DESTEK_KAL if sx > 0 else 0)
        pts = []
        for x in (x0, x0 + AYAK_DESTEK_KAL):
            pts += [(x, d - td, tb), (x, d - td - AYAK_DESTEK, tb), (x, d - td, tb + AYAK_DESTEK)]
        govde = govde + Manifold.hull_points(pts)
    delik = Manifold.cylinder(tb + 2, S.M3_D / 2, circular_segments=48).translate((0, dy, -1))
    r = S.M3_KANAL / 2
    z1, z2 = AYAK_KANAL
    kanal = Manifold.hull(Manifold.cylinder(td + 2, r, circular_segments=48).rotate((-90, 0, 0)).translate((0, d - td - 1, z1))
                          + Manifold.cylinder(td + 2, r, circular_segments=48).rotate((-90, 0, 0)).translate((0, d - td - 1, z2)))
    return govde - delik - kanal


def tsop_siperi():
    from manifold3d import Manifold
    iw, ih = SIPER_IC
    t = SIPER_DUVAR
    dis = Manifold.cube((iw + 2 * t, ih + 2 * t, SIPER_BOY)).translate((-(iw + 2 * t) / 2, -(ih + 2 * t) / 2, 0))
    ic = Manifold.cube((iw, ih, SIPER_BOY + 2)).translate((-iw / 2, -ih / 2, -1))
    return dis - ic


def stl_yaz(m, yol):
    mesh = m.to_mesh()
    v = np.asarray(mesh.vert_properties)[:, :3].astype(np.float64)
    t = np.asarray(mesh.tri_verts).astype(np.int64)
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    n = np.cross(b - a, c - a)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    with open(yol, "wb") as fh:
        fh.write(b"HDRG100 sasi".ljust(80, b" "))
        fh.write(struct.pack("<I", len(t)))
        for i in range(len(t)):
            fh.write(struct.pack("<12fH", *n[i], *a[i], *b[i], *c[i], 0))
    return yol


# ---------------- STEP (gmsh + OpenCascade, yaylar gerçek yay) ----------------
def _occ_plaka(occ, sekiller):
    hx, hy = S.PLAKA_EN / 2, S.PLAKA_BOY / 2
    yuz = occ.addRectangle(-hx, -hy, 0, S.PLAKA_EN, S.PLAKA_BOY, roundedRadius=S.PLAKA_KOSE_R)
    govde = occ.extrude([(2, yuz)], 0, 0, S.KALINLIK)
    vol = [d for d in govde if d[0] == 3]
    araclar = []
    z0, z1 = -1.0, S.KALINLIK + 2.0
    for s in sekiller:
        if s["t"] == "daire":
            araclar.append((3, occ.addCylinder(s["x"], s["y"], z0, 0, 0, z1, s["d"] / 2)))
        elif s["t"] == "kanal":
            r = s["w"] / 2
            x1, x2 = sorted((s["x1"], s["x2"]))
            assert abs(s["y1"] - s["y2"]) < 1e-9, "yalnız yatay kanal destekleniyor"
            y = s["y1"]
            parca = [(3, occ.addBox(x1, y - r, z0, x2 - x1, 2 * r, z1)),
                     (3, occ.addCylinder(x1, y, z0, 0, 0, z1, r)),
                     (3, occ.addCylinder(x2, y, z0, 0, 0, z1, r))]
            birlesik, _ = occ.fuse([parca[0]], parca[1:])
            araclar.extend(birlesik)
        else:
            yz = occ.addRectangle(s["x"] - s["w"] / 2, s["y"] - s["h"] / 2, z0, s["w"], s["h"], roundedRadius=s["r"])
            araclar.extend([d for d in occ.extrude([(2, yz)], 0, 0, z1) if d[0] == 3])
    sonuc, _ = occ.cut(vol, araclar)
    return sonuc


def _occ_kat3(occ):
    taban = _occ_plaka(occ, S.kat3())
    w, h = S.KUTU_PENCERE
    r = S.KUTU_PENCERE_R
    t = DUVAR_KAL
    dis = occ.addRectangle(-w / 2 - t, -h / 2 - t, S.KALINLIK, w + 2 * t, h + 2 * t, roundedRadius=r + t)
    ic = occ.addRectangle(-w / 2, -h / 2, S.KALINLIK, w, h, roundedRadius=r)
    halka, _ = occ.cut([(2, dis)], [(2, ic)])
    duvar = [d for d in occ.extrude(halka, 0, 0, DUVAR_YUK) if d[0] == 3]
    yuva, _ = occ.fuse(taban, duvar)
    zc = S.KALINLIK + DUVAR_YUK - OYUK_DERIN + OYUK_R
    L = h + 4 * t + 10
    oyuk = occ.addCylinder(0, -L / 2, zc, 0, L, 0, OYUK_R)
    sonuc, _ = occ.cut(yuva, [(3, oyuk)])
    return sonuc


def _occ_boru(occ, boy):
    dis = occ.addCylinder(0, 0, 0, 0, 0, boy, BORU_DIS / 2)
    ic = occ.addCylinder(0, 0, -1, 0, 0, boy + 2, BORU_IC / 2)
    sonuc, _ = occ.cut([(3, dis)], [(3, ic)])
    return sonuc


def _occ_sensor_ayagi(occ):
    w, d, tb, td, h, dy = _ayak_olculeri()
    taban = occ.addBox(-w / 2, 0, 0, w, d, tb)
    duvar = occ.addBox(-w / 2, d - td, 0, w, td, h)
    parcalar_ = [(3, duvar)]
    for sx in (-1, 1):
        x0 = sx * (w / 2) - (AYAK_DESTEK_KAL if sx > 0 else 0)
        p1 = occ.addPoint(x0, d - td, tb)
        p2 = occ.addPoint(x0, d - td - AYAK_DESTEK, tb)
        p3 = occ.addPoint(x0, d - td, tb + AYAK_DESTEK)
        cl = occ.addCurveLoop([occ.addLine(p1, p2), occ.addLine(p2, p3), occ.addLine(p3, p1)])
        yz = occ.addPlaneSurface([cl])
        parcalar_ += [e for e in occ.extrude([(2, yz)], AYAK_DESTEK_KAL, 0, 0) if e[0] == 3]
    govde, _ = occ.fuse([(3, taban)], parcalar_)
    r = S.M3_KANAL / 2
    z1, z2 = AYAK_KANAL
    k = [(3, occ.addBox(-r, d - td - 1, z1, 2 * r, td + 2, z2 - z1)),
         (3, occ.addCylinder(0, d - td - 1, z1, 0, td + 2, 0, r)),
         (3, occ.addCylinder(0, d - td - 1, z2, 0, td + 2, 0, r))]
    delik = (3, occ.addCylinder(0, dy, -1, 0, 0, tb + 2, S.M3_D / 2))
    sonuc, _ = occ.cut(govde, k + [delik])
    return sonuc


def _occ_tsop_siperi(occ):
    iw, ih = SIPER_IC
    t = SIPER_DUVAR
    dis = occ.addBox(-(iw + 2 * t) / 2, -(ih + 2 * t) / 2, 0, iw + 2 * t, ih + 2 * t, SIPER_BOY)
    ic = occ.addBox(-iw / 2, -ih / 2, -1, iw, ih, SIPER_BOY + 2)
    sonuc, _ = occ.cut([(3, dis)], [(3, ic)])
    return sonuc


def step_yaz():
    import gmsh
    isler = [
        ("HDRG100_kat1.step", lambda o: _occ_plaka(o, S.kat1())),
        ("HDRG100_kat2.step", lambda o: _occ_plaka(o, S.kat2())),
        ("HDRG100_kat3_kutu_yuvasi.step", _occ_kat3),
        ("HDRG100_ara_boru_45.step", lambda o: _occ_boru(o, KAT_ARASI_1)),
        ("HDRG100_ara_boru_55.step", lambda o: _occ_boru(o, KAT_ARASI_2)),
        ("HDRG100_sensor_ayagi.step", _occ_sensor_ayagi),
        ("HDRG100_tsop_siperi.step", _occ_tsop_siperi),
    ]
    yollar = []
    for ad, fn in isler:
        gmsh.initialize()
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.option.setString("Geometry.OCCTargetUnit", "MM")
        gmsh.model.add(ad)
        fn(gmsh.model.occ)
        gmsh.model.occ.synchronize()
        yol = os.path.join(CIKTI, ad)
        gmsh.write(yol)
        gmsh.finalize()
        yollar.append(yol)
    return yollar


def parcalar():
    # (dosya adı, açıklama, model, adet)
    return [
        ("HDRG100_kat1.stl", "Kat 1 (alt)", plaka(S.kat1()), 1),
        ("HDRG100_kat2.stl", "Kat 2 (orta)", plaka(S.kat2()), 1),
        ("HDRG100_kat3_kutu_yuvasi.stl", "Kat 3 + kutu yuvası", kat3_kutu_yuvasi(), 1),
        ("HDRG100_ara_boru_45.stl", "Ara boru 45 mm (Kat 1-2)", ara_boru(KAT_ARASI_1), 4),
        ("HDRG100_ara_boru_55.stl", "Ara boru 55 mm (Kat 2-3)", ara_boru(KAT_ARASI_2), 4),
        ("HDRG100_sensor_ayagi.stl", "Sensör ayağı (ön kenar)", sensor_ayagi(), 4),
        ("HDRG100_tsop_siperi.stl", "TSOP4038 siperi", tsop_siperi(), 4),
    ]


def kontrol_3d():
    from shapely.geometry import Point, box
    S.PARCALAR = [("KAT1", "", S.kat1()), ("KAT2", "", S.kat2()), ("KAT3", "", S.kat3())]
    hatalar = S.kontrol()
    w, h = S.KUTU_PENCERE
    duvar = box(-w / 2 - DUVAR_KAL, -h / 2 - DUVAR_KAL, w / 2 + DUVAR_KAL, h / 2 + DUVAR_KAL)
    for sx in (-1, 1):
        for sy in (-1, 1):
            boru = Point(sx * S.SAPLAMA_X, sy * S.SAPLAMA_Y).buffer(BORU_DIS / 2 + 1.0)
            if boru.intersects(duvar):
                hatalar.append("kutu yuvası duvarı saplama somununa çok yakın")
    if 2 * OYUK_R * 0.6 > w:
        hatalar.append("parmak oyuğu kutu penceresinden geniş")
    return hatalar


if __name__ == "__main__":
    h = kontrol_3d()
    if h:
        print("HATA, STL yazılmadı:")
        for satir in h:
            print("  -", satir)
        sys.exit(1)
    os.makedirs(CIKTI, exist_ok=True)
    for ad, aciklama, m, adet in parcalar():
        yol = stl_yaz(m, os.path.join(CIKTI, ad))
        x0, y0, z0, x1, y1, z1 = m.bounding_box()
        print(f"{ad:32s} {adet} adet  {x1 - x0:.1f} x {y1 - y0:.1f} x {z1 - z0:.1f} mm  "
              f"{m.volume() / 1000:.1f} cm3")
    try:
        import gmsh  # noqa: F401
    except ImportError:
        print("gmsh kurulu değil, STEP yazılmadı (pip3 install gmsh)")
    else:
        for yol in step_yaz():
            print("yazıldı:", os.path.basename(yol))
