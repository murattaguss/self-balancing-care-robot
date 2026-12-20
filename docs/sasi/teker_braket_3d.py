#!/usr/bin/env python3
"""HDRG100 tekerlek + motor braketi: 3D baskı için STL ve STEP üretir.

Kullanım:
    pip3 install manifold3d gmsh numpy shapely ezdxf
    python3 docs/sasi/teker_braket_3d.py

Çıktı (docs/sasi/3d_teker/):
    HDRG100_tekerlek.stl / .step   2 adet basılacak
    HDRG100_motor_braketi.stl / .step   2 adet basılacak

Parçalar baskı yönünde kaydedilir:
    tekerlek: iç yüzü (motora bakan) tablada
    braket:   yan yüzü tablada (taban ve dik yüz katmanlara paralel, en sağlam yön)

Motor JGB37-520: dişli kutusu Ø37, 6 adet M3 delik Ø31 daire üstünde,
mil 6 mm D profilli ve dişli kutusu merkezinden 7 mm kaçık.
Braket Kat 1'in altına, kanallara M3 x 16 ile bağlanır (sasi_ciz.py, y = ±15,3).
"""
import math
import os
import sys

import numpy as np

BURADA = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BURADA)
import sasi_ciz as S  # noqa: E402

CIKTI = os.path.join(BURADA, "3d_teker")
SEG = 128

# ---------------- motor (JGB37-520) ----------------
KUTU_R = 18.5            # dişli kutusu yarıçapı
KUTU_BOY = 21.5
MOTOR_R = 17.5
MOTOR_BOY = 30.7
ENK_R = 17.0
ENK_BOY = 14.0
MIL_KACIK = 7.0          # mil, kutu merkezinden bu kadar kaçık
MIL_BOY = 14.0           # kutu yüzünden itibaren (ölçüp kontrol edin)
DELIK_DAIRE_R = 15.5     # 6 x M3, Ø31
MOTOR_DELIK_ACI = (30, 90, 150, 210, 270, 330)   # mil yönünden ölçülür

# ---------------- braket ----------------
# yerel eksen: x = plaka kenarından içeri, y = ön-arka, z = yukarı (plaka alt yüzü z = 0)
TABAN_BOY = 44.0
TABAN_EN = 44.0          # y yönünde (±22)
TABAN_KAL = 5.0
AYAK_KAL = 4.0
KUTU_MERKEZ_Z = -24.5    # dişli kutusu merkezi (taban altıyla 1 mm boşluk)
AYAK_DISK_R = 22.0
KABURGA = 16.0           # yan üçgen destek boyu
KABURGA_KAL = 3.0
TABAN_DELIK_D = 3.5
TABAN_DELIK_X = (11.0, 35.0)      # dış yüzden; Kat 1 kanalları 7-16 ve 31-40
TABAN_DELIK_Y = S.BRAKET_DELIK_Y  # ±15,3
MOTOR_DELIK_D = 3.4
HAVSA_D = 6.5            # silindir baş cebi
HAVSA_DERIN = 2.0        # cebin altında 2 mm et kalır; M3 x 5 vida 3 mm tutar
OVAL_R = 6.8             # mil burcu için (Pololu 13,2 mm; baskı payıyla 13,6)

# ---------------- tekerlek ----------------
# yerel eksen: z = tekerlek ekseni, z = 0 motora bakan iç yüz
JANT_R = 35.0
JANT_IC_R = 30.0
GENISLIK = 25.0
GOVDE_KAL = 4.0
GOBEK_R = 10.0
GOBEK_BOY = 16.0
MIL_DELIK_R = 3.1        # 6 mm mil + baskı payı
MIL_DUZ = 2.6            # D düzlüğü merkezden (mil 5,5 mm; 0,2 pay)
SETSKUR_Z = 4.5
SETSKUR_D = 3.3
SOMUN_EN = 5.9           # M3 somun 5,5 + pay
SOMUN_KAL = 2.8
SOMUN_MERKEZ = 6.0       # milden uzaklık
KANAL_Z = (5.5, 16.5)    # O-ring kanallarının alt kenarı
KANAL_DERIN = 2.2
KANAL_GEN = 3.0
ORING_KESIT = 3.0
HAFIF_DELIK_R = 6.0
HAFIF_DELIK_YER = 20.0
TEKER_BOSLUK = 2.5       # braket dış yüzü ile teker iç yüzü arası

ETKIN_R = JANT_R - KANAL_DERIN + ORING_KESIT   # O-ring takılınca: 35,8


def mil_z():
    return KUTU_MERKEZ_Z - MIL_KACIK


def motor_delikleri():
    # (y, z) braket yerel ekseninde; mil yönü -z
    out = []
    for a in MOTOR_DELIK_ACI:
        r = math.radians(a)
        out.append((DELIK_DAIRE_R * math.sin(r), KUTU_MERKEZ_Z - DELIK_DAIRE_R * math.cos(r)))
    return out


# ================= manifold (STL) =================
def _m():
    import manifold3d as m
    return m


def silindir_x(r, x0, x1, y, z):
    m = _m()
    c = m.Manifold.cylinder(x1 - x0, r, r, SEG)          # z ekseni boyunca
    return c.rotate([0, 90, 0]).translate([x0, y, z])     # x ekseni boyunca


def silindir_z(r, z0, z1, x, y, seg=SEG):
    m = _m()
    return m.Manifold.cylinder(z1 - z0, r, r, seg).translate([x, y, z0])


def kutu(x0, x1, y0, y1, z0, z1):
    m = _m()
    return m.Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


def braket_yerel():
    m = _m()
    h = TABAN_EN / 2
    taban = kutu(0, TABAN_BOY, -h, h, -TABAN_KAL, 0)
    ayak = kutu(0, AYAK_KAL, -h, h, KUTU_MERKEZ_Z, 0) + silindir_x(AYAK_DISK_R, 0, AYAK_KAL, 0, KUTU_MERKEZ_Z)
    ucgen = m.CrossSection([[(AYAK_KAL, -TABAN_KAL), (AYAK_KAL, -TABAN_KAL - KABURGA), (AYAK_KAL + KABURGA, -TABAN_KAL)]])  # saat yönü tersi
    kab = m.Manifold.extrude(ucgen, KABURGA_KAL).rotate([90, 0, 0])   # (u, v, h) -> (u, -h, v)
    govde = taban + ayak + kab.translate([0, h, 0]) + kab.translate([0, -h + KABURGA_KAL, 0])
    kes = []
    for x in TABAN_DELIK_X:
        for sy in (-1, 1):
            kes.append(silindir_z(TABAN_DELIK_D / 2, -TABAN_KAL - 1, 1, x, sy * TABAN_DELIK_Y, 48))
    for y, z in motor_delikleri():
        kes.append(silindir_x(MOTOR_DELIK_D / 2, -1, AYAK_KAL + 1, y, z))
        kes.append(silindir_x(HAVSA_D / 2, -1, HAVSA_DERIN, y, z))
    ov = (silindir_x(OVAL_R, -1, AYAK_KAL + 1, 0, KUTU_MERKEZ_Z + MIL_KACIK)
          + silindir_x(OVAL_R, -1, AYAK_KAL + 1, 0, KUTU_MERKEZ_Z - MIL_KACIK)
          + kutu(-1, AYAK_KAL + 1, -OVAL_R, OVAL_R, KUTU_MERKEZ_Z - MIL_KACIK, KUTU_MERKEZ_Z + MIL_KACIK))
    kes.append(ov)
    for k in kes:
        govde = govde - k
    return govde


def braket_baski(b):
    # yan yüzü tablaya: (x, y, z) -> (x, -z, y), sonra y = -22 yüzü z = 0'a
    return b.rotate([90, 0, 0]).translate([0, 0, TABAN_EN / 2])


def tekerlek_profil():
    k = [(0, 0), (JANT_R - 0.8, 0), (JANT_R, 0.8)]
    for z0 in KANAL_Z:
        z1 = z0 + KANAL_GEN
        k += [(JANT_R, z0), (JANT_R - KANAL_DERIN, z0), (JANT_R - KANAL_DERIN, z1), (JANT_R, z1 + KANAL_DERIN)]
    k += [(JANT_R, GENISLIK - 0.8), (JANT_R - 0.8, GENISLIK), (JANT_IC_R, GENISLIK),
          (JANT_IC_R, GOVDE_KAL + 1.5), (JANT_IC_R - 1.5, GOVDE_KAL),     # iç köşe pahı (baskıda sarkma olmasın)
          (GOBEK_R + 1.5, GOVDE_KAL), (GOBEK_R, GOVDE_KAL + 1.5),
          (GOBEK_R, GOBEK_BOY), (0, GOBEK_BOY)]
    return k


def tekerlek_yerel():
    m = _m()
    t = m.Manifold.revolve(m.CrossSection([tekerlek_profil()]), 192)
    # D delik
    mil = silindir_z(MIL_DELIK_R, -1, GOBEK_BOY + 1, 0, 0, 64) ^ kutu(-5, 5, -5, MIL_DUZ, -2, GOBEK_BOY + 2)
    t = t - mil
    # hafifletme delikleri
    for i in range(6):
        a = math.radians(60 * i + 30)
        t = t - silindir_z(HAFIF_DELIK_R, -1, GOVDE_KAL + 1, HAFIF_DELIK_YER * math.cos(a), HAFIF_DELIK_YER * math.sin(a), 64)
    # set vidası (düz yüze dik, +y) ve somun cebi (üstten açık)
    vida = m.Manifold.cylinder(GOBEK_R + 2, SETSKUR_D / 2, SETSKUR_D / 2, 48).rotate([-90, 0, 0]).translate([0, 0, SETSKUR_Z])
    somun = kutu(-SOMUN_EN / 2, SOMUN_EN / 2, SOMUN_MERKEZ - SOMUN_KAL / 2, SOMUN_MERKEZ + SOMUN_KAL / 2,
                 1.0, GOBEK_BOY + 1)
    return t - vida - somun


# ================= montaj yerleşimi (önizleme ve kontrol) =================
def montaj():
    """[(ad, manifold, renk)] ; plaka alt yüzü Z = 0, sağ taraf +X."""
    m = _m()
    hx = S.PLAKA_EN / 2
    parca = []
    # Kat 1 (önizleme için yalnız dış hat + kesimler)
    from shapely.geometry import box
    from shapely.ops import unary_union
    pl = box(-hx + S.PLAKA_KOSE_R, -S.PLAKA_BOY / 2 + S.PLAKA_KOSE_R,
             hx - S.PLAKA_KOSE_R, S.PLAKA_BOY / 2 - S.PLAKA_KOSE_R).buffer(S.PLAKA_KOSE_R, 32)
    from shapely.geometry.polygon import orient
    pl = orient(pl.difference(unary_union([S.sekil_poligon(s) for s in S.kat1()])), 1.0)
    halkalar = [list(pl.exterior.coords)[:-1]] + [list(i.coords)[:-1] for i in pl.interiors]
    kat1 = m.Manifold.extrude(m.CrossSection(halkalar), S.KALINLIK)
    parca.append(("kat1", kat1, (205, 214, 224)))
    b = braket_yerel()
    t = tekerlek_yerel()
    for sx in (1, -1):
        if sx == 1:
            bb = b.rotate([0, 0, 180]).translate([hx, 0, 0])
        else:
            bb = b.translate([-hx, 0, 0])
        parca.append((f"braket{sx}", bb, (236, 140, 64)))
        x_ic = sx * (hx - AYAK_KAL)         # ayağın iç yüzü (motor yüzü buraya dayanır)
        def xs(a0, a1):
            # x_ic'den içeri doğru a0..a1
            return (x_ic - a1, x_ic - a0) if sx == 1 else (x_ic + a0, x_ic + a1)
        x0, x1 = xs(0, KUTU_BOY)
        kut = silindir_x(KUTU_R, x0, x1, 0, KUTU_MERKEZ_Z)
        x0, x1 = xs(KUTU_BOY, KUTU_BOY + MOTOR_BOY)
        mot = silindir_x(MOTOR_R, x0, x1, 0, KUTU_MERKEZ_Z)
        x0, x1 = xs(KUTU_BOY + MOTOR_BOY, KUTU_BOY + MOTOR_BOY + ENK_BOY)
        enk = silindir_x(ENK_R, x0, x1, 0, KUTU_MERKEZ_Z)
        parca.append((f"motor{sx}", kut + mot + enk, (150, 150, 156)))
        mx0 = x_ic if sx == 1 else x_ic - MIL_BOY
        mil = silindir_x(3.0, mx0, mx0 + MIL_BOY, 0, mil_z()) ^ kutu(-200, 200, -5, 2.5, -200, 200)   # D mil
        parca.append((f"mil{sx}", mil, (120, 120, 126)))
        x_t = sx * (hx + TEKER_BOSLUK)
        tt = (t.rotate([0, 90, 0]) if sx == 1 else t.rotate([0, -90, 0])).translate([x_t, 0, mil_z()])
        parca.append((f"teker{sx}", tt, (238, 238, 232)))
        for z0 in KANAL_Z:
            tor = m.Manifold.revolve(m.CrossSection.circle(ORING_KESIT / 2, 24).translate([JANT_R - KANAL_DERIN + ORING_KESIT / 2, z0 + KANAL_GEN / 2]), 128)
            tor = (tor.rotate([0, 90, 0]) if sx == 1 else tor.rotate([0, -90, 0])).translate([x_t, 0, mil_z()])
            parca.append((f"oring{sx}", tor, (40, 40, 44)))
    return parca


# ================= kontroller =================
def kontrol():
    from shapely.geometry import Point
    from shapely.ops import unary_union
    hata = []
    hx = S.PLAKA_EN / 2
    kanallar = unary_union([S.sekil_poligon(s) for s in S.kat1() if s["ad"] == "braket"])
    for sx in (1, -1):
        for x in TABAN_DELIK_X:
            for sy in (1, -1):
                p = Point(sx * (hx - x), sy * TABAN_DELIK_Y).buffer(1.55, 32)
                if not kanallar.contains(p):
                    hata.append(f"taban deliği ({sx * (hx - x)}, {sy * TABAN_DELIK_Y}) Kat 1 kanalına düşmüyor")
    if KUTU_MERKEZ_Z + KUTU_R > -TABAN_KAL - 0.5:
        hata.append("dişli kutusu tabana değiyor")
    if -KUTU_MERKEZ_Z + AYAK_DISK_R < 0:
        pass
    for y, z in motor_delikleri():
        d = math.hypot(y, z - KUTU_MERKEZ_Z)
        if AYAK_DISK_R - d < HAVSA_D / 2 + 0.5 and z < KUTU_MERKEZ_Z:
            hata.append("motor deliği ayak kenarına çok yakın")
        for oz in (KUTU_MERKEZ_Z + MIL_KACIK, KUTU_MERKEZ_Z - MIL_KACIK):
            if math.hypot(y, z - oz) < OVAL_R + MOTOR_DELIK_D / 2 + 0.8:
                hata.append("motor deliği mil ovaline çok yakın")
        if abs(y) + HAVSA_D / 2 > TABAN_EN / 2 - 0.5:
            hata.append("motor deliği ayak yan kenarına çok yakın")
    # kaburga dişli kutusuna değmesin
    if TABAN_EN / 2 - KABURGA_KAL < KUTU_R + 0.3:
        hata.append("kaburga dişli kutusuna değiyor")
    # taban delikleri ile kaburga ve dişli kutusu
    if TABAN_DELIK_Y + TABAN_DELIK_D / 2 + 1 > TABAN_EN / 2 - KABURGA_KAL:
        hata.append("taban deliği kaburgaya çok yakın")
    # tekerlek
    if SOMUN_MERKEZ - SOMUN_KAL / 2 - MIL_DUZ < 1.5:
        hata.append("somun cebi mil deliğine çok yakın")
    if math.hypot(SOMUN_EN / 2, SOMUN_MERKEZ + SOMUN_KAL / 2) > GOBEK_R - 1.5:
        hata.append("somun cebi göbek dışına çok yakın")
    if SETSKUR_Z - 3.2 < 1.0 - 1e-9:
        hata.append("somun cebi tabanı set vidasının altında kalıyor")
    # mil uzunluğu: set vidası milin üstüne basmalı
    gerek = AYAK_KAL + TEKER_BOSLUK + SETSKUR_Z + SETSKUR_D / 2
    if MIL_BOY < gerek:
        hata.append(f"mil {MIL_BOY} mm, set vidasına ulaşmak için en az {gerek:.1f} mm gerekli")
    # yerden yükseklik
    zemin = mil_z() - ETKIN_R
    en_alt = KUTU_MERKEZ_Z - max(KUTU_R, AYAK_DISK_R)
    if en_alt - zemin < 15:
        hata.append("braket/motor yere çok yakın")
    return hata


def ozet():
    zemin = mil_z() - ETKIN_R
    return {
        "teker_cap": 2 * ETKIN_R,
        "kat1_alt_yerden": -zemin,
        "braket_yerden": KUTU_MERKEZ_Z - AYAK_DISK_R - zemin,
        "kutu_yerden": KUTU_MERKEZ_Z - KUTU_R - zemin,
        "iz_genisligi": 2 * (S.PLAKA_EN / 2 + TEKER_BOSLUK + GENISLIK / 2),
        "toplam_genislik": 2 * (S.PLAKA_EN / 2 + TEKER_BOSLUK + GENISLIK),
        "mil_en_az": AYAK_KAL + TEKER_BOSLUK + SETSKUR_Z + SETSKUR_D / 2,
    }


# ================= STEP (gmsh OCC) =================
def _occ_silindir_x(occ, r, x0, x1, y, z):
    return occ.addCylinder(x0, y, z, x1 - x0, 0, 0, r)


def step_braket(yol):
    import gmsh
    gmsh.initialize(); gmsh.option.setNumber("General.Terminal", 0)
    gmsh.model.add("braket"); occ = gmsh.model.occ
    h = TABAN_EN / 2
    govde = [(3, occ.addBox(0, -h, -TABAN_KAL, TABAN_BOY, TABAN_EN, TABAN_KAL)),
             (3, occ.addBox(0, -h, KUTU_MERKEZ_Z, AYAK_KAL, TABAN_EN, -KUTU_MERKEZ_Z)),
             (3, _occ_silindir_x(occ, AYAK_DISK_R, 0, AYAK_KAL, 0, KUTU_MERKEZ_Z))]
    for y0 in (h - KABURGA_KAL, -h):
        p = [occ.addPoint(AYAK_KAL, y0, -TABAN_KAL), occ.addPoint(AYAK_KAL + KABURGA, y0, -TABAN_KAL),
             occ.addPoint(AYAK_KAL, y0, -TABAN_KAL - KABURGA)]
        l = [occ.addLine(p[0], p[1]), occ.addLine(p[1], p[2]), occ.addLine(p[2], p[0])]
        s = occ.addPlaneSurface([occ.addCurveLoop(l)])
        ex = occ.extrude([(2, s)], 0, KABURGA_KAL, 0)
        govde.append([e for e in ex if e[0] == 3][0])
    g, _ = occ.fuse([govde[0]], govde[1:])
    kes = []
    for x in TABAN_DELIK_X:
        for sy in (-1, 1):
            kes.append((3, occ.addCylinder(x, sy * TABAN_DELIK_Y, -TABAN_KAL - 1, 0, 0, TABAN_KAL + 2, TABAN_DELIK_D / 2)))
    for y, z in motor_delikleri():
        kes.append((3, _occ_silindir_x(occ, MOTOR_DELIK_D / 2, -1, AYAK_KAL + 1, y, z)))
        kes.append((3, _occ_silindir_x(occ, HAVSA_D / 2, -1, HAVSA_DERIN, y, z)))
    for oz in (KUTU_MERKEZ_Z + MIL_KACIK, KUTU_MERKEZ_Z - MIL_KACIK):
        kes.append((3, _occ_silindir_x(occ, OVAL_R, -1, AYAK_KAL + 1, 0, oz)))
    kes.append((3, occ.addBox(-1, -OVAL_R, KUTU_MERKEZ_Z - MIL_KACIK, AYAK_KAL + 2, 2 * OVAL_R, 2 * MIL_KACIK)))
    g, _ = occ.cut(g, kes)
    occ.rotate(g, 0, 0, 0, 1, 0, 0, math.pi / 2)
    occ.translate(g, 0, 0, TABAN_EN / 2)
    occ.synchronize()
    hacim = sum(occ.getMass(3, t) for d, t in occ.getEntities(3))
    n = len(occ.getEntities(3))
    gmsh.write(yol); gmsh.finalize()
    return hacim, n


def step_tekerlek(yol):
    import gmsh
    gmsh.initialize(); gmsh.option.setNumber("General.Terminal", 0)
    gmsh.model.add("tekerlek"); occ = gmsh.model.occ
    pr = tekerlek_profil()
    p = [occ.addPoint(r, 0, z) for r, z in pr]
    l = [occ.addLine(p[i], p[(i + 1) % len(p)]) for i in range(len(p))]
    s = occ.addPlaneSurface([occ.addCurveLoop(l)])
    ex = occ.revolve([(2, s)], 0, 0, 0, 0, 0, 1, 2 * math.pi)
    t = [e for e in ex if e[0] == 3]
    mil = occ.intersect([(3, occ.addCylinder(0, 0, -1, 0, 0, GOBEK_BOY + 2, MIL_DELIK_R))],
                        [(3, occ.addBox(-5, -5, -2, 10, 5 + MIL_DUZ, GOBEK_BOY + 4))])[0]
    kes = list(mil)
    for i in range(6):
        a = math.radians(60 * i + 30)
        kes.append((3, occ.addCylinder(HAFIF_DELIK_YER * math.cos(a), HAFIF_DELIK_YER * math.sin(a), -1, 0, 0, GOVDE_KAL + 2, HAFIF_DELIK_R)))
    kes.append((3, occ.addCylinder(0, 0, SETSKUR_Z, 0, GOBEK_R + 2, 0, SETSKUR_D / 2)))
    kes.append((3, occ.addBox(-SOMUN_EN / 2, SOMUN_MERKEZ - SOMUN_KAL / 2, 1.0, SOMUN_EN, SOMUN_KAL, GOBEK_BOY)))
    g, _ = occ.cut(t, kes)
    occ.synchronize()
    hacim = sum(occ.getMass(3, tt) for d, tt in occ.getEntities(3))
    n = len(occ.getEntities(3))
    gmsh.write(yol); gmsh.finalize()
    return hacim, n


def stl_yaz(man, yol):
    mesh = man.to_mesh()
    v = np.asarray(mesh.vert_properties)[:, :3]
    f = np.asarray(mesh.tri_verts)
    with open(yol, "wb") as fh:
        fh.write(b"HDRG100".ljust(80, b" "))
        fh.write(np.uint32(len(f)).tobytes())
        rec = np.zeros(len(f), dtype=[("n", "<f4", 3), ("v", "<f4", 9), ("a", "<u2")])
        a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
        n = np.cross(b - a, c - a)
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
        rec["n"] = n
        rec["v"] = np.hstack([a, b, c])
        fh.write(rec.tobytes())
    return len(f)


if __name__ == "__main__":
    h = kontrol()
    if h:
        print("HATA, dosyalar yazılmadı:")
        for s in h:
            print("  -", s)
        sys.exit(1)
    os.makedirs(CIKTI, exist_ok=True)
    b = braket_baski(braket_yerel())
    t = tekerlek_yerel()
    for ad, man in (("HDRG100_motor_braketi", b), ("HDRG100_tekerlek", t)):
        n = stl_yaz(man, os.path.join(CIKTI, ad + ".stl"))
        print(f"{ad}.stl: {n} üçgen, {man.volume() / 1000:.1f} cm³, cins {man.genus()}")
    hv, n = step_braket(os.path.join(CIKTI, "HDRG100_motor_braketi.step"))
    print(f"HDRG100_motor_braketi.step: {n} katı, {hv / 1000:.1f} cm³")
    hv, n = step_tekerlek(os.path.join(CIKTI, "HDRG100_tekerlek.step"))
    print(f"HDRG100_tekerlek.step: {n} katı, {hv / 1000:.1f} cm³")
    for k, v in ozet().items():
        print(f"  {k}: {v:.1f}")
