"""LimitNotch high-quality 3× supersampling rendering engine.

Using Pillow (PIL) + Windows TrueType Segoe UI + LANCZOS anti-aliasing, renders the
notch, expanded panel, detail card and floating toast images
with zero jagged edges, glass-sharp, in an eye-friendly dark theme.

External dependencies: only Pillow (PIL) and the Python standard library.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from functools import lru_cache
import math
import os
import time
from typing import Any

from PIL import Image, ImageDraw, ImageFont

import i18n

# ---------------------------------------------------------------- constants & palette
S = 3  # 3× supersampling factor
_RESAMPLE = getattr(Image, "Resampling", Image).LANCZOS

# Eye-friendly deep navy-anthracite palette
ZEMIN_UST = "#121C32"
ZEMIN_ORTA = "#0D1424"
ZEMIN_ALT = "#090F1D"
YUZEY = "#152036"
YUZEY_AKTIF = "#1B2A47"
YUZEY_HOVER = "#213254"
IZ = "#1C2944"
IZ_KOYU = "#0B1120"
KENAR = "#24324D"
KENAR_PARLAK = "#33476B"

YAZI = "#F8FAFC"
IKINCIL = "#CBD5E1"
SOLUK = "#94A3B8"

YESIL = "#34D399"
AMBER = "#FBBF24"
KIRMIZI = "#F87171"
VURGU = "#38BDF8"
GRI = "#94A3B8"

ARAC_SIRA = ("claude", "codex", "antigravity")
ARAC_BILGI = {
    "claude": {"ad": "Claude", "renk": "#D97757"},
    "codex": {"ad": "Codex", "renk": "#10B981"},
    "antigravity": {"ad": "Antigravity", "renk": "#38BDF8"},
}

GUNLER = ("Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz")

_FONT_DIZIN = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
_FONT_ADAYLARI = {
    "bold": ("segoeuib.ttf", "seguisb.ttf", "SegoeUIVF.ttf", "segoeui.ttf"),
    "semibold": ("seguisb.ttf", "segoeuib.ttf", "SegoeUIVF.ttf", "segoeui.ttf"),
    "regular": ("segoeui.ttf", "seguisb.ttf", "SegoeUIVF.ttf"),
}


# ---------------------------------------------------------------- color & text helpers
@lru_cache(maxsize=256)
def _hex_rgba(renk: str, alpha: int = 255) -> tuple[int, int, int, int]:
    """Converts a '#RRGGBB' or '#RRGGBBAA' string to an (r, g, b, a) tuple."""
    varsayilan = (203, 213, 225, max(0, min(255, int(alpha))))
    if not isinstance(renk, str):
        return varsayilan
    h = renk.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    try:
        if len(h) == 6:
            return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), varsayilan[3])
        if len(h) == 8:
            return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), int(h[6:8], 16))
    except ValueError:
        return varsayilan
    return varsayilan


def _karistir_rgba(
    a: str | tuple[int, int, int, int],
    b: str | tuple[int, int, int, int],
    t: float,
    alpha: int = 255,
) -> tuple[int, int, int, int]:
    """Blends two colors by ratio into opaque RGBA (alpha=255); draws cleanly on Pillow RGBA."""
    ca = _hex_rgba(a) if isinstance(a, str) else a
    cb = _hex_rgba(b) if isinstance(b, str) else b
    t = max(0.0, min(1.0, float(t)))
    r = round(ca[0] * (1.0 - t) + cb[0] * t)
    g = round(ca[1] * (1.0 - t) + cb[1] * t)
    bl = round(ca[2] * (1.0 - t) + cb[2] * t)
    return (r, g, bl, max(0, min(255, int(alpha))))


def durum_rengi(kalan: float | None) -> str:
    if kalan is None:
        return GRI
    try:
        v = float(kalan)
    except (TypeError, ValueError):
        return GRI
    if not math.isfinite(v):
        return GRI
    if v >= 50.0:
        return YESIL
    if v >= 20.0:
        return AMBER
    return KIRMIZI


def _oran_kirp(deger: Any) -> float | None:
    if deger is None:
        return None
    try:
        v = float(deger)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(v):
        return None
    return max(0.0, min(100.0, v))


def _sure_metni(saniye: float) -> str:
    sn = max(0, int(saniye))
    gun, k = divmod(sn, 86400)
    sa, k = divmod(k, 3600)
    dk = k // 60
    if gun:
        return i18n.t("sure_g_sa", g=gun, sa=sa)
    if sa:
        return i18n.t("sure_sa_dk", sa=sa, dk=dk)
    if dk:
        return i18n.t("sure_dk", dk=dk)
    return i18n.t("sure_az")


def _tarih_metni(epoch: float) -> str:
    d = datetime.fromtimestamp(epoch)
    bugun = datetime.now().date()
    if d.date() == bugun:
        gun = i18n.t("bugun")
    elif d.date() == bugun + timedelta(days=1):
        gun = i18n.t("yarin")
    else:
        gun_adi = i18n.t(f"gun_{d.weekday()}")
        gun = f"{gun_adi} {d.day:02d}.{d.month:02d}"
    return f"{gun} {d.hour:02d}:{d.minute:02d}"


# ---------------------------------------------------------------- font cache
@lru_cache(maxsize=16)
def _font_yolu_bul(agirlik: str) -> str | None:
    adaylar = _FONT_ADAYLARI.get(agirlik, _FONT_ADAYLARI["regular"])
    for dosya in adaylar:
        yol = os.path.join(_FONT_DIZIN, dosya)
        if os.path.isfile(yol):
            return yol
    return None


@lru_cache(maxsize=128)
def _font_al(px_boyut: int, agirlik: str = "semibold") -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    boyut = max(8, int(px_boyut))
    yol = _font_yolu_bul(agirlik)
    if yol:
        try:
            return ImageFont.truetype(yol, boyut)
        except OSError:
            pass
    return ImageFont.load_default()


def _metin_boyut(draw: ImageDraw.ImageDraw, metin: str, font: ImageFont.ImageFont) -> tuple[float, float]:
    if not metin:
        return (0.0, 0.0)
    return _metin_olc(metin, font)


@lru_cache(maxsize=512)
def _metin_olc(metin, font):
    bbox = font.getbbox(metin)
    return (float(bbox[2] - bbox[0]), float(bbox[3] - bbox[1]))


def _metin_sigdir_font(
    draw: ImageDraw.ImageDraw,
    metin: str,
    max_g: float,
    bas_px: int,
    min_px: int,
    agirlik: str = "semibold",
) -> ImageFont.ImageFont:
    """Shrinks the font step by step until the text fits the given width."""
    px = max(min_px, int(bas_px))
    while px > min_px:
        f = _font_al(px, agirlik)
        tw, _ = _metin_boyut(draw, metin, f)
        if tw <= max_g:
            return f
        px = max(min_px, px - S)
    return _font_al(min_px, agirlik)


def _metin_kirp(draw: ImageDraw.ImageDraw, metin: str, font: ImageFont.ImageFont, max_g: float) -> str:
    if not metin:
        return ""
    tw, _ = _metin_boyut(draw, metin, font)
    if tw <= max_g:
        return metin
    parca = metin
    while len(parca) > 1:
        parca = parca[:-1]
        tw, _ = _metin_boyut(draw, parca.rstrip() + "…", font)
        if tw <= max_g:
            return parca.rstrip() + "…"
    return "…"


def _metin_sar(
    draw: ImageDraw.ImageDraw,
    metin: str,
    font: ImageFont.ImageFont,
    max_g: float,
    max_satir: int = 2,
) -> list[str]:
    """Wraps text by pixel width into at most `max_satir` lines; prevents overflow."""
    if not metin:
        return []
    kelimeler = str(metin).replace("\r", " ").replace("\n", " ").split()
    if not kelimeler:
        return []
    satirlar: list[str] = []
    aktif = ""
    for k in kelimeler:
        aday = f"{aktif} {k}".strip() if aktif else k
        tw, _ = _metin_boyut(draw, aday, font)
        if tw <= max_g:
            aktif = aday
        else:
            if aktif:
                satirlar.append(aktif)
                if len(satirlar) >= max_satir:
                    satirlar[-1] = _metin_kirp(draw, satirlar[-1] + " " + k, font, max_g)
                    return satirlar
                aktif = k
            else:
                satirlar.append(_metin_kirp(draw, k, font, max_g))
                if len(satirlar) >= max_satir:
                    return satirlar
                aktif = ""
    if aktif and len(satirlar) < max_satir:
        satirlar.append(_metin_kirp(draw, aktif, font, max_g))
    return satirlar


# ---------------------------------------------------------------- background & shell cache
@lru_cache(maxsize=2)
def _kabuk_olustur(
    w_s: int,
    h_s: int,
    yaricap_s: int,
    ust_duz: bool,
    kenar_renk: str,
    kenar_kalinlik_s: int,
    ic_ton_renk: str = "",
    ic_ton_oran: float = 0.0,
) -> Image.Image:
    """Builds a shell at 3× resolution: vertical gradient + rounded mask + subtle border."""
    serit = Image.new("RGBA", (1, max(1, h_s)))
    pix = serit.load()
    c_ust = _karistir_rgba(ZEMIN_UST, ic_ton_renk, ic_ton_oran) if ic_ton_renk and ic_ton_oran > 0 else _hex_rgba(ZEMIN_UST)
    c_orta = _karistir_rgba(ZEMIN_ORTA, ic_ton_renk, ic_ton_oran) if ic_ton_renk and ic_ton_oran > 0 else _hex_rgba(ZEMIN_ORTA)
    c_alt = _karistir_rgba(ZEMIN_ALT, ic_ton_renk, ic_ton_oran) if ic_ton_renk and ic_ton_oran > 0 else _hex_rgba(ZEMIN_ALT)
    payda = max(1, h_s - 1)
    for y in range(h_s):
        t = y / payda
        if t < 0.45:
            renk = _karistir_rgba(c_ust, c_orta, t / 0.45)
        else:
            renk = _karistir_rgba(c_orta, c_alt, (t - 0.45) / 0.55)
        pix[0, y] = renk
    degrade = serit.resize((w_s, h_s), getattr(Image, "Resampling", Image).NEAREST)

    maske = Image.new("L", (w_s, h_s), 0)
    md = ImageDraw.Draw(maske)
    r = max(0, min(yaricap_s, w_s // 2, h_s // 2 if not ust_duz else h_s))
    if ust_duz:
        md.rounded_rectangle((0, -r, w_s - 1, h_s - 1), radius=r, fill=255)
    else:
        md.rounded_rectangle((0, 0, w_s - 1, h_s - 1), radius=r, fill=255)

    kabuk = Image.new("RGBA", (w_s, h_s), (0, 0, 0, 0))
    kabuk.paste(degrade, (0, 0), maske)

    d = ImageDraw.Draw(kabuk)
    # Soft inner top light (opaque, pre-blended: leaves no transparent holes)
    if not ust_duz and h_s > kenar_kalinlik_s * 4:
        ic_isik_opak = _karistir_rgba(c_ust, "#FFFFFF", 0.08)
        d.rounded_rectangle(
            (kenar_kalinlik_s, kenar_kalinlik_s, w_s - 1 - kenar_kalinlik_s, h_s - 1 - kenar_kalinlik_s),
            radius=max(0, r - kenar_kalinlik_s),
            outline=ic_isik_opak,
            width=max(1, kenar_kalinlik_s),
        )

    # Subtle outer frame
    if ust_duz:
        d.rounded_rectangle(
            (0, -r, w_s - 1, h_s - 1),
            radius=r,
            outline=_hex_rgba(kenar_renk, 255),
            width=max(1, kenar_kalinlik_s),
        )
    else:
        d.rounded_rectangle(
            (0, 0, w_s - 1, h_s - 1),
            radius=r,
            outline=_hex_rgba(kenar_renk, 255),
            width=max(1, kenar_kalinlik_s),
        )
    return kabuk


def _kucult(img_s: Image.Image, w: int, h: int) -> Image.Image:
    return img_s.resize((max(1, int(w)), max(1, int(h))), _RESAMPLE)


# ---------------------------------------------------------------- vector drawing helpers (3×)
def _cizgi_yuvarlak(
    d: ImageDraw.ImageDraw,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    renk: tuple[int, int, int, int],
    kalinlik: float,
) -> None:
    w = max(1, round(kalinlik))
    d.line((x1, y1, x2, y2), fill=renk, width=w)
    r = kalinlik / 2.0
    if r >= 1.2:
        d.ellipse((x1 - r, y1 - r, x1 + r, y1 + r), fill=renk)
        d.ellipse((x2 - r, y2 - r, x2 + r, y2 + r), fill=renk)


def _coklu_cizgi_yuvarlak(
    d: ImageDraw.ImageDraw,
    noktalar: list[tuple[float, float]],
    renk: tuple[int, int, int, int],
    kalinlik: float,
) -> None:
    w = max(1, round(kalinlik))
    r = kalinlik / 2.0
    for i in range(len(noktalar) - 1):
        p1, p2 = noktalar[i], noktalar[i + 1]
        d.line((p1[0], p1[1], p2[0], p2[1]), fill=renk, width=w)
    if r >= 1.2:
        for px, py in noktalar:
            d.ellipse((px - r, py - r, px + r, py + r), fill=renk)


def _tarama_seridi_ciz(d: ImageDraw.ImageDraw, w_s: int, faz: float, o: float) -> None:
    """Soft blue scan light sliding along the top edge."""
    sol = 18.0 * o * S
    sag = w_s - 18.0 * o * S
    if sag <= sol:
        return
    uzunluk = min(66.0 * o * S, (sag - sol) * 0.55)
    faz = float(faz) % 1.0
    merkez = sol + faz * (sag - sol)
    y = 2.0 * o * S
    kalin = max(2, round(2.6 * o * S))
    adim = 14
    for i in range(adim):
        x1 = max(sol, merkez - uzunluk / 2 + i * uzunluk / adim)
        x2 = min(sag, merkez - uzunluk / 2 + (i + 1) * uzunluk / adim)
        if x2 > x1:
            oran = 1.0 - abs(i - (adim - 1) / 2.0) / (adim / 2.0)
            parlak = _karistir_rgba("#2563EB", "#BAE6FD", oran)
            col = _karistir_rgba(ZEMIN_UST, parlak, 0.35 + 0.65 * oran)
            d.line((x1, y, x2, y), fill=col, width=kalin)


def _halka_ciz(
    d: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    r: float,
    kalinlik: float,
    kalan: float | None,
    iz_renk: str = IZ,
    soluk: bool = False,
) -> None:
    """Circular progress ring (round caps, sharp at 3×)."""
    w = max(2, round(kalinlik))
    kutu = (cx - r, cy - r, cx + r, cy + r)
    d.ellipse(kutu, outline=_hex_rgba(iz_renk), width=w)
    oran = _oran_kirp(kalan)
    if oran is None or oran <= 0.0:
        return
    renk = _karistir_rgba(ZEMIN_ORTA, GRI, 0.55) if soluk else _hex_rgba(durum_rengi(oran))
    if oran >= 99.6:
        d.ellipse(kutu, outline=renk, width=w)
        return
    bas = -90.0
    bit = -90.0 + 3.6 * oran
    d.arc(kutu, start=bas, end=bit, fill=renk, width=w)
    r_orta = r - w / 2.0
    cap_r = max(1.0, w / 2.0 - 0.3)
    for aci in (bas, bit):
        rad = math.radians(aci)
        px = cx + r_orta * math.cos(rad)
        py = cy + r_orta * math.sin(rad)
        d.ellipse((px - cap_r, py - cap_r, px + cap_r, py + cap_r), fill=renk)


def _marka_simgesi_ciz(
    d: ImageDraw.ImageDraw,
    arac: str,
    cx: float,
    cy: float,
    r: float,
    marka_renk: str | None = None,
    harf: str | None = None,
) -> None:
    renk = _hex_rgba(marka_renk or ARAC_BILGI.get(arac, {}).get("renk", VURGU))
    if arac == "claude":
        kalin = max(2.2, r * 0.23)
        for k in range(8):
            a = math.radians(k * 45.0 + 22.5)
            uz = r * (1.0 if k % 2 == 0 else 0.72)
            _cizgi_yuvarlak(
                d,
                cx + math.cos(a) * r * 0.22,
                cy + math.sin(a) * r * 0.22,
                cx + math.cos(a) * uz,
                cy + math.sin(a) * uz,
                renk,
                kalin,
            )
    elif arac == "codex":
        kalin = max(2.2, r * 0.22)
        _coklu_cizgi_yuvarlak(
            d,
            [
                (cx - r * 0.72, cy - r * 0.52),
                (cx - r * 0.12, cy),
                (cx - r * 0.72, cy + r * 0.52),
            ],
            renk,
            kalin,
        )
        _cizgi_yuvarlak(d, cx + r * 0.14, cy + r * 0.56, cx + r * 0.82, cy + r * 0.56, renk, kalin)
    elif arac == "antigravity":
        # Antigravity: double chevron floating upward
        kalin = max(2.2, r * 0.22)
        _coklu_cizgi_yuvarlak(
            d,
            [
                (cx - r * 0.76, cy + r * 0.12),
                (cx, cy - r * 0.64),
                (cx + r * 0.76, cy + r * 0.12),
            ],
            renk,
            kalin,
        )
        _coklu_cizgi_yuvarlak(
            d,
            [
                (cx - r * 0.52, cy + r * 0.68),
                (cx, cy + r * 0.16),
                (cx + r * 0.52, cy + r * 0.68),
            ],
            _hex_rgba("#A78BFA"),
            kalin,
        )
    elif arac == "copilot":
        # Copilot: plain visor frame + two bright eye capsules
        v_renk = _hex_rgba(marka_renk or "#A78BFA")
        kalin = max(2, int(round(max(2.0, r * 0.19))))
        d.rounded_rectangle(
            (cx - r * 0.88, cy - r * 0.46, cx + r * 0.88, cy + r * 0.52),
            radius=max(2, round(r * 0.42)),
            outline=v_renk,
            width=kalin,
        )
        # Upper head arch
        d.arc(
            (cx - r * 0.64, cy - r * 0.82, cx + r * 0.64, cy - r * 0.10),
            start=195,
            end=345,
            fill=v_renk,
            width=max(2, int(round(kalin * 0.85))),
        )
        # Two eye capsules
        goz_r_x = max(1.4, r * 0.14)
        goz_r_y = max(2.2, r * 0.24)
        for gx in (cx - r * 0.34, cx + r * 0.34):
            d.rounded_rectangle(
                (gx - goz_r_x, cy + r * 0.03 - goz_r_y, gx + goz_r_x, cy + r * 0.03 + goz_r_y),
                radius=max(1, round(goz_r_x)),
                fill=v_renk,
            )
    else:
        # Generic tool icon: thin ring + initial letter in the center
        kalin = max(2, int(round(max(2.2, r * 0.16))))
        d.ellipse(
            (cx - r, cy - r, cx + r, cy + r),
            outline=renk,
            width=kalin,
        )
        simge_harf = (arac or "?")[:1].upper() if harf is None else (str(harf)[:1].upper() if harf else "?")
        font = _font_al(round(r * 1.1), "semibold")
        tw, th = _metin_boyut(d, simge_harf, font)
        bbox = d.textbbox((0, 0), simge_harf, font=font)
        d.text(
            (cx - tw / 2.0 - bbox[0], cy - th / 2.0 - bbox[1]),
            simge_harf,
            fill=renk,
            font=font,
        )


def _yenile_ikonu_ciz(
    d: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    r: float,
    renk: tuple[int, int, int, int],
    aci_deg: float = 0.0,
) -> None:
    """Sharp, rotatable vector refresh (↻) icon."""
    kalin = max(2.0, r * 0.27)
    w = max(2, round(kalin))
    bas = -60.0 + aci_deg
    bit = 225.0 + aci_deg
    d.arc((cx - r, cy - r, cx + r, cy + r), start=bas, end=bit, fill=renk, width=w)
    r_orta = r - w / 2.0
    rad = math.radians(bas)
    tx = cx + r_orta * math.cos(rad)
    ty = cy + r_orta * math.sin(rad)
    ok_uz = r * 0.46
    for sapma in (-145.0, -55.0):
        krad = math.radians(bas + sapma)
        _cizgi_yuvarlak(d, tx, ty, tx + ok_uz * math.cos(krad), ty + ok_uz * math.sin(krad), renk, kalin * 0.9)


def _igne_ikonu_ciz(d: ImageDraw.ImageDraw, cx: float, cy: float, r: float, renk: tuple[int, int, int, int]) -> None:
    kalin = max(2.0, r * 0.27)
    w = max(2, round(kalin))
    d.ellipse((cx - r * 0.55, cy - r * 0.95, cx + r * 0.55, cy - r * 0.05), outline=renk, width=w)
    _cizgi_yuvarlak(d, cx - r * 0.85, cy - r * 0.05, cx + r * 0.85, cy - r * 0.05, renk, kalin)
    _cizgi_yuvarlak(d, cx, cy - r * 0.05, cx, cy + r * 0.95, renk, kalin)


def _ekran_ikonu_ciz(d: ImageDraw.ImageDraw, cx: float, cy: float, r: float, renk: tuple[int, int, int, int]) -> None:
    kalin = max(2.0, r * 0.25)
    w = max(2, round(kalin))
    d.rounded_rectangle(
        (cx - r * 0.98, cy - r * 0.72, cx + r * 0.98, cy + r * 0.42),
        radius=max(2, round(r * 0.22)),
        outline=renk,
        width=w,
    )
    _cizgi_yuvarlak(d, cx, cy + r * 0.42, cx, cy + r * 0.88, renk, kalin)
    _cizgi_yuvarlak(d, cx - r * 0.54, cy + r * 0.88, cx + r * 0.54, cy + r * 0.88, renk, kalin)


def _cikis_ikonu_ciz(d: ImageDraw.ImageDraw, cx: float, cy: float, r: float, renk: tuple[int, int, int, int]) -> None:
    kalin = max(2.0, r * 0.28)
    d_r = r * 0.68
    _cizgi_yuvarlak(d, cx - d_r, cy - d_r, cx + d_r, cy + d_r, renk, kalin)
    _cizgi_yuvarlak(d, cx - d_r, cy + d_r, cx + d_r, cy - d_r, renk, kalin)


def _onay_ikonu_ciz(d: ImageDraw.ImageDraw, cx: float, cy: float, r: float, renk: tuple[int, int, int, int]) -> None:
    """Sharp vector check (✓) icon for toast notifications."""
    kalin = max(2.2, r * 0.28)
    _coklu_cizgi_yuvarlak(
        d,
        [
            (cx - r * 0.56, cy + r * 0.04),
            (cx - r * 0.14, cy + r * 0.50),
            (cx + r * 0.62, cy - r * 0.42),
        ],
        renk,
        kalin,
    )


def _uyari_ikonu_ciz(d: ImageDraw.ImageDraw, cx: float, cy: float, r: float, renk: tuple[int, int, int, int]) -> None:
    """Sharp vector warning (⚠) triangle for toast notifications."""
    kalin = max(2.0, r * 0.24)
    ust = (cx, cy - r * 0.82)
    sol = (cx - r * 0.86, cy + r * 0.72)
    sag = (cx + r * 0.86, cy + r * 0.72)
    _coklu_cizgi_yuvarlak(d, [ust, sag, sol, ust], renk, kalin)
    _cizgi_yuvarlak(d, cx, cy - r * 0.24, cx, cy + r * 0.22, renk, kalin)
    nokta_r = max(1.4, kalin * 0.55)
    d.ellipse((cx - nokta_r, cy + r * 0.48 - nokta_r, cx + nokta_r, cy + r * 0.48 + nokta_r), fill=renk)


# ================================================================ 1. NOTCH
def _centik_metin_katmani_birlestir(
    img: Image.Image,
    metin: str,
    metin_sol: float,
    metin_sag: float,
    cy_metin: float,
    clip_x0: int,
    clip_y0: int,
    clip_w: int,
    clip_h: int,
    o: float,
    alpha: float,
) -> None:
    """Composites a single notch text layer with alpha blending at 3× resolution."""
    etiket = str(metin or "").strip()
    a = max(0, min(255, round(255.0 * alpha)))
    if not etiket or a <= 0 or clip_w <= 0 or clip_h <= 0:
        return
    max_metin_g = max(20.0, metin_sag - metin_sol)
    katman = Image.new("RGBA", (clip_w, clip_h), (0, 0, 0, 0))
    kd = ImageDraw.Draw(katman)
    font = _metin_sigdir_font(kd, etiket, max_metin_g, round(11.5 * o * S), round(8.5 * o * S), "semibold")
    etiket = _metin_kirp(kd, etiket, font, max_metin_g)
    cx = (metin_sol + metin_sag) / 2.0 - clip_x0
    cy = cy_metin - clip_y0
    kd.text((cx, cy), etiket, fill=_hex_rgba(YAZI, a), font=font, anchor="mm")
    img.alpha_composite(katman, dest=(clip_x0, clip_y0))


def centik_gorseli(
    w: int,
    h: int,
    noktalar: list[str] | tuple[str, ...],
    metin: str,
    vurgu_renk: str = VURGU,
    nefes: float = 0.0,
    tarama_faz: float | None = None,
    aktif_nokta: int | None = None,
    onceki_metin: str | None = None,
    gecis_t: float = 1.0,
) -> Image.Image:
    """Renders the collapsed top-center notch (Dynamic Island) image with 3× supersampling."""
    w = max(48, int(round(w)))
    h = max(16, int(round(h)))
    w_s, h_s = w * S, h * S
    o = h / 24.0
    yaricap_s = round(min(11.0 * o, h * 0.46) * S)


    # Bright breathing accent bar at the bottom + soft opaque aura
    try:
        nefes_t = float(nefes)
        if not math.isfinite(nefes_t):
            nefes_t = 0.0
    except (TypeError, ValueError):
        nefes_t = 0.0
    nefes_t = max(0.0, min(1.0, nefes_t))
    cizgi_renk = _karistir_rgba(_karistir_rgba(ZEMIN_ORTA, vurgu_renk, 0.50), vurgu_renk, nefes_t)
    aura_renk = _karistir_rgba(ZEMIN_ALT, vurgu_renk, 0.20 + 0.22 * nefes_t)
    cx1, cx2 = 15.0 * o * S, w_s - 15.0 * o * S
    cy_bar = h_s - 2.3 * o * S
    sabit = onceki_metin is None and tarama_faz is None and h >= 24
    if sabit:
        anahtar = (w, h, tuple(noktalar or ()), metin, aktif_nokta)
        kayit = getattr(centik_gorseli, "_son", None)
        if kayit and kayit[0] == anahtar:
            return kayit[1].kare(aura_renk, cizgi_renk)[0]

    img = _kabuk_olustur(w_s, h_s, yaricap_s, True, KENAR, max(2, round(1.0 * o * S))).copy()
    d = ImageDraw.Draw(img)
    if not sabit:
        _nefes_ciz(d, cx1, cx2, cy_bar, o, aura_renk, cizgi_renk)

    if tarama_faz is not None:
        _tarama_seridi_ciz(d, w_s, tarama_faz, o)

    # Status dots on the left (highlighting the active tool is optional)
    cy = (h_s - 2.5 * o * S) / 2.0
    r_nokta = max(2.8, 3.1 * o) * S
    bas_x = 16.0 * o * S
    adim = 10.5 * o * S
    nokta_list = list(noktalar or ())

    aktif_idx: int | None = None
    if aktif_nokta is not None and not isinstance(aktif_nokta, bool):
        try:
            idx = int(aktif_nokta)
            if 0 <= idx < len(nokta_list):
                aktif_idx = idx
        except (TypeError, ValueError):
            aktif_idx = None

    if aktif_idx is None:
        for i, renk in enumerate(nokta_list):
            nx = bas_x + i * adim
            # Soft opaque LED glow ring
            d.ellipse(
                (nx - r_nokta * 1.48, cy - r_nokta * 1.48, nx + r_nokta * 1.48, cy + r_nokta * 1.48),
                fill=_karistir_rgba(ZEMIN_ORTA, renk, 0.26),
            )
            d.ellipse(
                (nx - r_nokta, cy - r_nokta, nx + r_nokta, cy + r_nokta),
                fill=_hex_rgba(renk),
            )
    else:
        # Draw inactive dots first in a slightly muted tone, then place the active dot on top
        r_pasif = r_nokta * 0.86
        for i, renk in enumerate(nokta_list):
            if i == aktif_idx:
                continue
            nx = bas_x + i * adim
            d.ellipse(
                (nx - r_pasif * 1.28, cy - r_pasif * 1.28, nx + r_pasif * 1.28, cy + r_pasif * 1.28),
                fill=_karistir_rgba(ZEMIN_ORTA, renk, 0.12),
            )
            d.ellipse(
                (nx - r_pasif, cy - r_pasif, nx + r_pasif, cy + r_pasif),
                fill=_karistir_rgba(ZEMIN_ORTA, renk, 0.58),
            )

        nx = bas_x + aktif_idx * adim
        renk = nokta_list[aktif_idx]
        # Soft outer ambient glow
        r_dis = r_nokta * 1.72
        d.ellipse(
            (nx - r_dis, cy - r_dis, nx + r_dis, cy + r_dis),
            fill=_karistir_rgba(ZEMIN_ORTA, renk, 0.24),
        )
        # Thin accented outer ring + dark breathing gap
        r_halka = r_nokta * 1.52
        halka_renk = _karistir_rgba(ZEMIN_ORTA, _karistir_rgba(renk, "#FFFFFF", 0.32), 0.82)
        d.ellipse(
            (nx - r_halka, cy - r_halka, nx + r_halka, cy + r_halka),
            outline=halka_renk,
            width=max(2, round(0.75 * o * S)),
        )
        r_bosluk = r_nokta * 1.26
        d.ellipse(
            (nx - r_bosluk, cy - r_bosluk, nx + r_bosluk, cy + r_bosluk),
            fill=_karistir_rgba(ZEMIN_ORTA, renk, 0.14),
        )
        # Vivid, saturated active LED core
        r_aktif = r_nokta * 1.02
        d.ellipse(
            (nx - r_aktif, cy - r_aktif, nx + r_aktif, cy + r_aktif),
            fill=_hex_rgba(renk),
        )
        # Small optical highlight at the center
        r_ic = r_aktif * 0.34
        ix = nx - r_aktif * 0.22
        iy = cy - r_aktif * 0.22
        d.ellipse(
            (ix - r_ic, iy - r_ic, ix + r_ic, iy + r_ic),
            fill=_karistir_rgba(renk, "#FFFFFF", 0.38),
        )

    # Thin vertical separator
    if nokta_list:
        ax = bas_x + (len(nokta_list) - 1) * adim + 9.0 * o * S
        d.line(
            (ax, 5.5 * o * S, ax, h_s - 6.5 * o * S),
            fill=_karistir_rgba(ZEMIN_ORTA, KENAR_PARLAK, 0.72),
            width=max(2, round(1.0 * o * S)),
        )
        metin_sol = ax + 6.0 * o * S
    else:
        metin_sol = 10.0 * o * S

    metin_sag = w_s - 10.0 * o * S
    max_metin_g = max(20.0, metin_sag - metin_sol)

    try:
        t_val = float(gecis_t)
        if not math.isfinite(t_val):
            t_val = 1.0
    except (TypeError, ValueError):
        t_val = 1.0
    t_val = max(0.0, min(1.0, t_val))

    etiket = str(metin or "").strip()
    onceki_etiket = str(onceki_metin or "").strip() if onceki_metin is not None else None

    if onceki_etiket is None or t_val >= 1.0 or onceki_etiket == etiket:
        if etiket:
            font = _metin_sigdir_font(d, etiket, max_metin_g, round(11.5 * o * S), round(8.5 * o * S), "semibold")
            etiket = _metin_kirp(d, etiket, font, max_metin_g)
            d.text(((metin_sol + metin_sag) / 2.0, cy), etiket, fill=_hex_rgba(YAZI), font=font, anchor="mm")
    elif t_val <= 0.0:
        if onceki_etiket:
            font = _metin_sigdir_font(d, onceki_etiket, max_metin_g, round(11.5 * o * S), round(8.5 * o * S), "semibold")
            onceki_etiket = _metin_kirp(d, onceki_etiket, font, max_metin_g)
            d.text(((metin_sol + metin_sag) / 2.0, cy), onceki_etiket, fill=_hex_rgba(YAZI), font=font, anchor="mm")
    else:
        clip_x0 = max(0, int(math.floor(metin_sol - 2.0 * o * S)))
        clip_x1 = min(w_s, int(math.ceil(metin_sag + 2.0 * o * S)))
        clip_y0 = max(0, round(1.5 * o * S))
        clip_y1 = min(h_s, round(h_s - 4.5 * o * S))
        clip_w = clip_x1 - clip_x0
        clip_h = clip_y1 - clip_y0
        kayma = 2.0 * o * S
        alpha_eski = (1.0 - t_val) ** 1.2
        alpha_yeni = t_val ** 1.2
        if onceki_etiket:
            _centik_metin_katmani_birlestir(
                img,
                onceki_etiket,
                metin_sol,
                metin_sag,
                cy - kayma * t_val,
                clip_x0,
                clip_y0,
                clip_w,
                clip_h,
                o,
                alpha_eski,
            )
        if etiket:
            _centik_metin_katmani_birlestir(
                img,
                etiket,
                metin_sol,
                metin_sag,
                cy + kayma * (1.0 - t_val),
                clip_x0,
                clip_y0,
                clip_w,
                clip_h,
                o,
                alpha_yeni,
            )

    if sabit:
        alan = ("nefes", 0, h_s-5*o*S, w_s, 5*o*S, (cx1, cx2, cy_bar, o))
        katman = _Katman(img, {}, [alan])
        centik_gorseli._son = anahtar, katman
        return katman.kare(aura_renk, cizgi_renk)[0]
    return _kucult(img, w, h)


def _nefes_ciz(d, cx1, cx2, cy_bar, o, aura_renk, cizgi_renk):
    _cizgi_yuvarlak(d, cx1, cy_bar, cx2, cy_bar, aura_renk, max(4.0, 4.4 * o * S))
    _cizgi_yuvarlak(d, cx1, cy_bar, cx2, cy_bar, cizgi_renk, max(2.0, 2.0 * o * S))



# ================================================================ 2. TRANSITION SHELL
def gecis_gorseli(w: int, h: int, vurgu_renk: str = VURGU) -> Image.Image:
    """Renders a smooth empty transition shell for the island open/close animation."""
    w = max(32, int(round(w)))
    h = max(16, int(round(h)))
    w_s, h_s = w * S, h * S
    o = max(0.8, min(w / 168.0, h / 24.0))
    yaricap_s = round(min(18.0 * o, h * 0.45) * S)
    # The flat middle columns are identical. Downscale both edges together with the Lanczos margin.
    kenar = max(24, math.ceil(yaricap_s / S) + 5)
    dar = min(w, 2 * kenar + 2)
    w_s = dar * S
    img = _kabuk_olustur(w_s, h_s, yaricap_s, True, KENAR, max(2, round(1.1 * S))).copy()
    d = ImageDraw.Draw(img)
    pad = min(w * S * 0.12, 18.0 * S)
    _cizgi_yuvarlak(d, pad, h_s - 2.2 * S, w_s - pad, h_s - 2.2 * S, _hex_rgba(vurgu_renk), max(2.0, 2.0 * S))
    kucuk = _kucult(img, dar, h)
    if dar == w:
        return kucuk
    sonuc = Image.new("RGBA", (w, h))
    sonuc.paste(kucuk.crop((0, 0, kenar, h)))
    orta = kucuk.crop((kenar, 0, kenar+1, h))
    sonuc.paste(orta.resize((w-2*kenar, h), getattr(Image, "Resampling", Image).NEAREST), (kenar, 0))
    sonuc.paste(kucuk.crop((dar-kenar, 0, dar, h)), (w-kenar, 0))
    return sonuc


# ================================================================ 3. EXPANDED PANEL
def _arac_durumu_coz(araclar_durum: Any, arac: str) -> tuple[float | None, float | None, str]:
    """Extracts (bes_kalan, hft_kalan, marka_renk) from a flexible dict/list structure."""
    varsayilan_renk = ARAC_BILGI.get(arac, {}).get("renk", VURGU)
    veri = None
    if isinstance(araclar_durum, dict):
        veri = araclar_durum.get(arac)
    elif isinstance(araclar_durum, (list, tuple)):
        for oge in araclar_durum:
            if isinstance(oge, dict) and oge.get("id") == arac:
                veri = oge
                break
    if not isinstance(veri, dict):
        return (None, None, varsayilan_renk)

    def _al(anahtarlar: tuple[str, ...]) -> float | None:
        for k in anahtarlar:
            if k in veri:
                val = veri[k]
                if isinstance(val, (tuple, list)) and val:
                    val = val[0]
                elif isinstance(val, dict):
                    val = val.get("kalan")
                return _oran_kirp(val)
        return None

    bes = _al(("bes_kalan", "bes", "bes_saat"))
    hft = _al(("hft_kalan", "hft", "haftalik"))
    ham_renk = veri.get("renk")
    if not (isinstance(ham_renk, str) and len(ham_renk) == 7 and ham_renk.startswith("#")):
        ham_renk = veri.get("marka_renk")
    if isinstance(ham_renk, str) and len(ham_renk) == 7 and ham_renk.startswith("#"):
        renk = ham_renk
    else:
        renk = varsayilan_renk
    return (bes, hft, renk)


class _Katman:
    """Static image and the 3× backgrounds of the animated regions."""

    def __init__(self, img, kutular, alanlar):
        w, h = img.width // S, img.height // S
        self.taban = _kucult(img, w, h)
        self.kutular = kutular
        self.parcalar = []
        self._dolgular = {}
        for tur, x, y, g, yuk, veri in alanlar:
            # Leave three pixels inside and outside for the Lanczos neighborhood.
            sol = max(0, math.floor(x / S) - 6)
            ust = max(0, math.floor(y / S) - 6)
            # Keep round-half-to-even behavior unchanged at half coordinates.
            sol -= sol % 2
            ust -= ust % 2
            sag = min(w, math.ceil((x + g) / S) + 6)
            alt = min(h, math.ceil((y + yuk) / S) + 6)
            parca = img.crop((sol*S, ust*S, sag*S, alt*S))
            ic = (3 if sol else 0, 3 if ust else 0,
                  sag-sol-(3 if sag < w else 0), alt-ust-(3 if alt < h else 0))
            self.parcalar.append((tur, sol, ust, parca, ic, veri))

    def kare(self, faz, aci, oranlar=()):
        sonuc = self.taban.copy()
        for tur, sol, ust, zemin, ic, veri in self.parcalar:
            # Do not downscale the same two bars again while the scan is running.
            if isinstance(tur, int):
                onceki = self._dolgular.get(tur)
                if onceki and onceki[0] == oranlar[tur]:
                    sonuc.paste(onceki[1], (sol+ic[0], ust+ic[1]))
                    continue
            parca = zemin.copy()
            d = ImageDraw.Draw(parca)
            if tur == "nefes":
                x1, x2, y, o = veri
                _nefes_ciz(d, x1, x2, y-ust*S, o, faz, aci)
            elif tur == "tarama":
                _tarama_seridi_ciz(d, parca.width, faz, veri)
            elif tur == "ikon":
                x, y, r, renk = veri
                _yenile_ikonu_ciz(d, x-sol*S, y-ust*S, r, renk, aci_deg=float(aci))
            else:
                x, y, g, r, renk, kalan = veri
                _dolgu_ciz(d, x-sol*S, y-ust*S, g, r, renk, kalan, oranlar[tur])
            kucuk = _kucult(parca, parca.width // S, parca.height // S)
            kesit = kucuk.crop(ic)
            if isinstance(tur, int):
                self._dolgular[tur] = (oranlar[tur], kesit)
            sonuc.paste(kesit, (sol+ic[0], ust+ic[1]))
        return sonuc, self.kutular.copy()


def panel_gorseli(
    w: int,
    h: int,
    araclar_durum: Any,
    secili_arac: str | None = None,
    hover_arac: str | None = None,
    hover_dugme: str | None = None,
    sabit: bool = False,
    yenileniyor: bool | set[str] | list[str] = False,
    tarama_faz: float = 0.0,
    donus_aci: float = 0.0,
    durum_metni: str | None = None,
    coklu_monitor: bool = False,
    araclar: list[str] | tuple[str, ...] | None = None,
) -> tuple[Image.Image, dict[str, tuple[int, int, int, int]]]:
    """Renders the expanded horizontal control panel and all interaction boxes (hitboxes).

    Optional in a tool dict: "bayat" (rings and percentage dimmed), "etiket" (text written
    instead of the percentage), "etiket_renk".
    """
    sira = tuple(araclar) if araclar else ARAC_SIRA
    n = len(sira)
    w = max(240, int(round(w)))
    h = max(64, int(round(h)))
    w_s, h_s = w * S, h * S
    o = h / 86.0
    yaricap_s = round(20.0 * o * S)

    anahtar = (w, h, repr(araclar_durum), secili_arac, hover_arac, hover_dugme,
               sabit, bool(yenileniyor), durum_metni, coklu_monitor, sira, i18n.etkin_dil())
    kayit = getattr(panel_gorseli, "_son", None)
    if kayit and kayit[0] == anahtar:
        return kayit[1].kare(tarama_faz, donus_aci)
    alanlar = []
    img = _kabuk_olustur(w_s, h_s, yaricap_s, True, KENAR, max(2, round(1.1 * o * S))).copy()
    d = ImageDraw.Draw(img)

    # Thin bottom accent bar
    _cizgi_yuvarlak(
        d,
        24.0 * o * S,
        h_s - 2.0 * o * S,
        w_s - 24.0 * o * S,
        h_s - 2.0 * o * S,
        _karistir_rgba(ZEMIN_ALT, VURGU, 0.85),
        max(2.0, 1.8 * o * S),
    )

    mesgul = bool(yenileniyor)
    if mesgul:
        alanlar.append(("tarama", 0, 0, w_s, 5*o*S, o))

    # Proportional horizontal layout (matches the limitnotch.pyw dimensions)
    baz_sol, baz_simge, baz_ayrac, baz_dugme, baz_sag = 12.0, 76.0, 12.0, 42.0, 10.0
    baz_toplam = baz_sol + baz_simge * n + baz_ayrac + baz_dugme * 4 + baz_sag
    kx = w / baz_toplam

    panel_sol = baz_sol * kx
    simge_adim = baz_simge * kx
    ayrac_g = baz_ayrac * kx
    dugme_adim = baz_dugme * kx

    hitboxes: dict[str, tuple[int, int, int, int]] = {}
    cy_simge = 32.5 * o

    # Tool rings + brand icon + percentage label
    yuzde_font = _font_al(round(12.0 * o * S), "bold")
    for i, arac in enumerate(sira):
        sol = panel_sol + simge_adim * i
        sag = sol + simge_adim
        cx = (sol + sag) / 2.0
        hitboxes[arac] = (int(round(sol)), 0, int(round(sag)), h)

        bes_kalan, hft_kalan, marka_renk = _arac_durumu_coz(araclar_durum, arac)
        secili = arac == secili_arac
        hover = arac == hover_arac
        ek = araclar_durum.get(arac) if isinstance(araclar_durum, dict) else None
        ek = ek if isinstance(ek, dict) else {}
        bayat = bool(ek.get("bayat"))

        kutu_s = ((sol + 3.0 * o) * S, 5.0 * o * S, (sag - 3.0 * o) * S, (h - 7.5 * o) * S)
        r_kutu = round(14.0 * o * S)
        if hover:
            # Soft dark glass hover fill + brand glow frame (fully opaque, no halo artifacts)
            ic_dolgu = _karistir_rgba(YUZEY_AKTIF if secili else ZEMIN_ORTA, marka_renk, 0.13)
            dis_parilti = _karistir_rgba(ZEMIN_ORTA, marka_renk, 0.34)
            d.rounded_rectangle(
                ((sol + 1.5 * o) * S, 3.5 * o * S, (sag - 1.5 * o) * S, (h - 6.0 * o) * S),
                radius=round(15.0 * o * S),
                outline=dis_parilti,
                width=max(4, round(3.4 * o * S)),
            )
            d.rounded_rectangle(
                kutu_s,
                radius=r_kutu,
                fill=ic_dolgu,
                outline=_hex_rgba(marka_renk),
                width=max(2, round(1.35 * o * S)),
            )
        elif secili:
            d.rounded_rectangle(
                kutu_s,
                radius=r_kutu,
                fill=_hex_rgba(YUZEY_AKTIF),
                outline=_hex_rgba(KENAR_PARLAK),
                width=max(2, round(1.0 * o * S)),
            )

        _halka_ciz(d, cx * S, cy_simge * S, 21.5 * o * S, 3.2 * o * S, bes_kalan, iz_renk=IZ, soluk=bayat)
        _halka_ciz(d, cx * S, cy_simge * S, 15.6 * o * S, 2.3 * o * S, hft_kalan, iz_renk="#162138", soluk=bayat)
        _marka_simgesi_ciz(d, arac, cx * S, cy_simge * S, 9.4 * o * S, marka_renk=marka_renk)

        metin = "—" if bes_kalan is None else (f"{bes_kalan:.0f}%" if i18n.etkin_dil() == "en" else f"%{bes_kalan:.0f}")
        metin_renk = _hex_rgba(durum_rengi(bes_kalan) if bes_kalan is not None else IKINCIL)
        if bayat:
            metin_renk = _hex_rgba(GRI)
        yazi_font = yuzde_font
        if ek.get("etiket"):
            # A long label must not spill into the next tool: shrink to fit the box, clip if necessary.
            metin = str(ek["etiket"])
            metin_renk = _hex_rgba(ek.get("etiket_renk") or GRI)
            max_g = (simge_adim - 6.0 * o) * S
            yazi_font = _metin_sigdir_font(d, metin, max_g, round(12.0 * o * S), round(8.0 * o * S), "bold")
            metin = _metin_kirp(d, metin, yazi_font, max_g)
        d.text((cx * S, (cy_simge + 33.5 * o) * S), metin, fill=metin_renk, font=yazi_font, anchor="mm")

    # Vertical separator
    ax = (panel_sol + simge_adim * n + ayrac_g / 2.0) * S
    d.line((ax, 15.0 * o * S, ax, h_s - 15.0 * o * S), fill=_karistir_rgba(ZEMIN_ORTA, KENAR_PARLAK, 0.72), width=max(2, round(1.0 * o * S)))

    # 4 action buttons: refresh, pin, screen, exit
    dugme_bas = panel_sol + simge_adim * n + ayrac_g
    cy_dugme = 32.5 * o
    r_dugme = 13.0 * o
    etiket_font = _font_al(round(10.5 * o * S), "semibold")

    dugme_tanimlari = [
        ("yenile", i18n.t("panel_yenile"), mesgul),
        ("sabit", i18n.t("panel_sabit"), bool(sabit)),
        ("ekran", i18n.t("panel_ekran"), bool(coklu_monitor)),
        ("cikis", i18n.t("panel_cikis"), False),
    ]

    dugme_merkez_x: list[float] = []
    for idx, (kimlik, etiket, aktif) in enumerate(dugme_tanimlari):
        sol = dugme_bas + dugme_adim * idx
        sag = sol + dugme_adim
        bx = (sol + sag) / 2.0
        dugme_merkez_x.append(bx)
        hitboxes[kimlik] = (int(round(sol)), int(round(6 * o)), int(round(sag)), int(round(h - 6 * o)))

        is_hover = hover_dugme == kimlik
        if kimlik == "cikis" and is_hover:
            dolgu = _karistir_rgba(YUZEY, KIRMIZI, 0.22)
            kenar = _hex_rgba(KIRMIZI)
            ikon_renk = _hex_rgba(KIRMIZI)
            yazi_renk = _hex_rgba(KIRMIZI)
        elif aktif:
            dolgu = _hex_rgba("#163254")
            kenar = _hex_rgba(VURGU)
            ikon_renk = _hex_rgba(VURGU)
            yazi_renk = _hex_rgba(VURGU)
        elif is_hover:
            dolgu = _hex_rgba(YUZEY_HOVER)
            kenar = _karistir_rgba(KENAR_PARLAK, VURGU, 0.72)
            ikon_renk = _hex_rgba(YAZI)
            yazi_renk = _hex_rgba(YAZI)
        else:
            dolgu = _hex_rgba(YUZEY)
            kenar = _hex_rgba(KENAR_PARLAK)
            ikon_renk = _hex_rgba(YAZI if kimlik == "yenile" else IKINCIL)
            yazi_renk = _hex_rgba(IKINCIL)

        bx_s, by_s, r_s = bx * S, cy_dugme * S, r_dugme * S
        d.ellipse(
            (bx_s - r_s, by_s - r_s, bx_s + r_s, by_s + r_s),
            fill=dolgu,
            outline=kenar,
            width=max(2, round(1.2 * o * S)),
        )

        ir = 5.6 * o * S
        if kimlik == "yenile":
            if mesgul:
                alanlar.append(("ikon", bx_s-2*ir, by_s-2*ir, 4*ir, 4*ir,
                                (bx_s, by_s, ir, ikon_renk)))
            else:
                _yenile_ikonu_ciz(d, bx_s, by_s, ir, ikon_renk)
        elif kimlik == "sabit":
            _igne_ikonu_ciz(d, bx_s, by_s, ir, ikon_renk)
        elif kimlik == "ekran":
            _ekran_ikonu_ciz(d, bx_s, by_s, ir, ikon_renk)
        else:
            _cikis_ikonu_ciz(d, bx_s, by_s, ir, ikon_renk)

        d.text((bx_s, (cy_dugme + 24.5 * o) * S), etiket, fill=yazi_renk, font=etiket_font, anchor="mm")

    # Refreshing / status text pill
    goster_durum = (durum_metni or "").strip() if durum_metni else (i18n.t("yenileniyor_ucnokta") if mesgul else "")
    if goster_durum:
        sx1 = (dugme_merkez_x[0] - r_dugme - 3.0 * o) * S
        sx2 = (dugme_merkez_x[-1] + r_dugme + 3.0 * o) * S
        sy1 = (cy_dugme + 17.0 * o) * S
        sy2 = (cy_dugme + 32.0 * o) * S
        d.rounded_rectangle(
            (sx1, sy1, sx2, sy2),
            radius=round(7.5 * o * S),
            fill=_hex_rgba("#122642"),
            outline=_karistir_rgba("#122642", VURGU, 0.65),
            width=max(2, round(1.0 * o * S)),
        )
        max_dg = max(20.0, sx2 - sx1 - 12.0 * o * S)
        dfont = _metin_sigdir_font(d, goster_durum, max_dg, round(10.5 * o * S), round(8.5 * o * S), "semibold")
        goster_durum = _metin_kirp(d, goster_durum, dfont, max_dg)
        d.text(((sx1 + sx2) / 2.0, (sy1 + sy2) / 2.0), goster_durum, fill=_hex_rgba(VURGU), font=dfont, anchor="mm")

    katman = _Katman(img, hitboxes, alanlar)
    panel_gorseli._son = anahtar, katman
    return katman.kare(tarama_faz, donus_aci)


# ================================================================ 4. DETAIL CARD
def _pencere_durumu_coz(durum: Any, haftalik: bool) -> tuple[float | None, str, str, bool]:
    """Dict or (kalan, reset_epoch, yenilendi) tuple -> (kalan, deger_metni, alt_metin, yenilendi)."""
    simdi = time.time()
    kalan: float | None = None
    reset: float | None = None
    yenilendi = False
    deger_ozel = None
    alt_ozel = None

    if isinstance(durum, dict):
        kalan = _oran_kirp(durum.get("kalan"))
        reset = durum.get("resets_at") if durum.get("resets_at") is not None else durum.get("reset")
        yenilendi = bool(durum.get("yenilendi", False))
        deger_ozel = durum.get("deger_metni")
        alt_ozel = durum.get("alt_metin")
    elif isinstance(durum, (tuple, list)):
        if len(durum) >= 1:
            kalan = _oran_kirp(durum[0])
        if len(durum) >= 2:
            reset = durum[1]
        if len(durum) >= 3:
            yenilendi = bool(durum[2])

    if deger_ozel is not None:
        deger_metni = str(deger_ozel)
    elif kalan is None:
        deger_metni = i18n.t("veri_yok_kucuk")
    elif yenilendi:
        deger_metni = i18n.t("yuzde_kaldi_yenilendi")
    else:
        deger_metni = i18n.t("yuzde_kaldi", yuzde=f"{kalan:.0f}")

    if alt_ozel is not None:
        alt_metin = str(alt_ozel)
    elif yenilendi:
        alt_metin = i18n.t("yeni_pencere_sure_bilinmiyor")
    elif reset:
        try:
            r_epoch = float(reset)
            if haftalik:
                alt_metin = i18n.t("yenilenme_tarih_sure", tarih=_tarih_metni(r_epoch), sure=_sure_metni(r_epoch - simdi))
            else:
                alt_metin = i18n.t("yenilenir_sure", sure=_sure_metni(r_epoch - simdi))
        except (TypeError, ValueError):
            alt_metin = i18n.t("yenilenme_bilinmiyor")
    else:
        alt_metin = i18n.t("yenilenme_bilinmiyor")

    return (kalan, deger_metni, alt_metin, yenilendi)


def _kaynak_etiketi_coz(kaynak_etiketi: Any) -> tuple[str, str]:
    if isinstance(kaynak_etiketi, (tuple, list)) and len(kaynak_etiketi) >= 2:
        return (str(kaynak_etiketi[0]), str(kaynak_etiketi[1]))
    metin = str(kaynak_etiketi or i18n.t("veri_yok")).strip()
    kucuk = metin.lower()
    if any(k in kucuk for k in ("otomatik", "canlı", "canli", "statusline", "auto", "live")):
        return (metin, YESIL)
    if any(k in kucuk for k in ("elle", "geri sayım", "geri sayim", "manual", "countdown")):
        return (metin, AMBER)
    return (metin, GRI)


def _kart_pencere_blogu_ciz(
    d: ImageDraw.ImageDraw,
    x_s: float,
    y_s: float,
    g_s: float,
    h_s: float,
    baslik: str,
    cozum: tuple,
    alanlar: list,
    haftalik: bool,
    o: float,
) -> None:
    kalan, deger_metni, alt_metin, _ = cozum
    renk = durum_rengi(kalan)

    d.rounded_rectangle(
        (x_s, y_s, x_s + g_s, y_s + h_s),
        radius=round(11.0 * o * S),
        fill=_hex_rgba(YUZEY),
        outline=_hex_rgba(KENAR),
        width=max(2, round(1.0 * o * S)),
    )

    pad_x = 12.0 * o * S
    ic_sol = x_s + pad_x
    ic_sag = x_s + g_s - pad_x
    ic_g = ic_sag - ic_sol

    baslik_font = _font_al(round(12.5 * o * S), "semibold")
    deger_font = _font_al(round(13.0 * o * S), "bold")

    ust_y = y_s + 17.0 * o * S
    d.text((ic_sol, ust_y), baslik, fill=_hex_rgba(IKINCIL), font=baslik_font, anchor="lm")

    bw, _ = _metin_boyut(d, baslik, baslik_font)
    max_deger_g = max(40.0, ic_g - bw - 10.0 * o * S)
    deger_font = _metin_sigdir_font(d, deger_metni, max_deger_g, round(13.0 * o * S), round(10.0 * o * S), "bold")
    deger_metni = _metin_kirp(d, deger_metni, deger_font, max_deger_g)
    d.text(
        (ic_sag, ust_y),
        deger_metni,
        fill=_hex_rgba(renk if kalan is not None else SOLUK),
        font=deger_font,
        anchor="rm",
    )

    # Progress bar (smooth pill)
    bar_y = y_s + 37.0 * o * S
    bar_h = 7.0 * o * S
    bar_r = bar_h / 2.0
    d.rounded_rectangle(
        (ic_sol, bar_y - bar_r, ic_sag, bar_y + bar_r),
        radius=bar_r,
        fill=_hex_rgba(IZ_KOYU),
        outline=_karistir_rgba(IZ_KOYU, KENAR, 0.75),
        width=max(1, round(0.8 * o * S)),
    )

    alanlar.append((int(haftalik), ic_sol, bar_y-bar_r, ic_g, 2*bar_r,
                    (ic_sol, bar_y, ic_g, bar_r, renk, kalan)))

    alt_y = y_s + 57.0 * o * S
    alt_font = _metin_sigdir_font(d, alt_metin, ic_g, round(11.0 * o * S), round(9.2 * o * S), "regular")
    alt_metin = _metin_kirp(d, alt_metin, alt_font, ic_g)
    d.text((ic_sol, alt_y), alt_metin, fill=_hex_rgba(SOLUK), font=alt_font, anchor="lm")


def _dolgu_ciz(d, ic_sol, bar_y, ic_g, bar_r, renk, kalan, anim_oran):
    if anim_oran is None:
        dolum = (kalan / 100.0) if kalan is not None else 0.0
    else:
        try:
            dolum = float(anim_oran)
            if not math.isfinite(dolum):
                dolum = 0.0
        except (TypeError, ValueError):
            dolum = 0.0
        dolum = max(0.0, min(1.0, dolum))

    dolu_g = ic_g * dolum
    if dolu_g >= 2.0:
        r_dolu = min(bar_r, dolu_g / 2.0)
        d.rounded_rectangle(
            (ic_sol, bar_y - bar_r, ic_sol + dolu_g, bar_y + bar_r),
            radius=r_dolu,
            fill=_hex_rgba(renk),
        )


def kart_gorseli(
    w: int,
    h: int,
    arac_ad: str,
    marka_renk: str,
    kaynak_etiketi: str | tuple[str, str],
    bes_durum: Any,
    hft_durum: Any,
    bes_anim_oran: float | None = None,
    hft_anim_oran: float | None = None,
    son_guncelleme: str = "",
    not_metni: str = "",
    not_renk: str | None = None,
    hover_dugme: str | None = None,
    yenileniyor: bool = False,
    donus_aci: float = 0.0,
    tarama_faz: float = 0.0,
    bes_baslik: str | None = None,
    hft_baslik: str | None = None,
) -> tuple[Image.Image, dict[str, tuple[int, int, int, int]]]:
    """Renders the tool detail card and the button interaction box (`yenile`)."""
    if bes_baslik is None:
        bes_baslik = i18n.t("kart_5s_baslik")
    if hft_baslik is None:
        hft_baslik = i18n.t("kart_hft_baslik")
    w = max(280, int(round(w)))
    h = max(280, int(round(h)))
    w_s, h_s = w * S, h * S
    o = min(w / 368.0, h / 356.0)
    yaricap_s = round(16.0 * o * S)

    bes = _pencere_durumu_coz(bes_durum, False)
    hft = _pencere_durumu_coz(hft_durum, True)
    anahtar = (w, h, arac_ad, marka_renk, kaynak_etiketi, bes, hft, son_guncelleme,
               not_metni, not_renk, hover_dugme, yenileniyor, bes_baslik, hft_baslik, i18n.etkin_dil())
    kayit = getattr(kart_gorseli, "_son", None)
    if kayit and kayit[0] == anahtar:
        return kayit[1].kare(tarama_faz, donus_aci, (bes_anim_oran, hft_anim_oran))
    alanlar = []
    img = _kabuk_olustur(w_s, h_s, yaricap_s, False, KENAR, max(2, round(1.1 * o * S))).copy()
    d = ImageDraw.Draw(img)

    # Top brand accent bar + soft opaque glow (inset from the rounded corners)
    _cizgi_yuvarlak(
        d,
        24.0 * o * S,
        2.6 * o * S,
        w_s - 24.0 * o * S,
        2.6 * o * S,
        _karistir_rgba(ZEMIN_UST, marka_renk, 0.32),
        max(4.0, 4.6 * o * S),
    )
    _cizgi_yuvarlak(
        d,
        24.0 * o * S,
        2.2 * o * S,
        w_s - 24.0 * o * S,
        2.2 * o * S,
        _hex_rgba(marka_renk),
        max(2.0, 2.2 * o * S),
    )

    if yenileniyor:
        alanlar.append(("tarama", 0, 0, w_s, 5*o*S, o))

    p = 16.0 * o
    p_s = p * S
    ic_g_s = w_s - 2.0 * p_s

    # Top header: brand dot + tool name + source badge on the right
    baslik_y_s = 29.0 * o * S
    nokta_r = 4.2 * o * S
    d.ellipse(
        (p_s, baslik_y_s - nokta_r, p_s + nokta_r * 2.0, baslik_y_s + nokta_r),
        fill=_hex_rgba(marka_renk),
    )
    ad_font = _font_al(round(16.5 * o * S), "bold")
    ad_metin = str(arac_ad or "")
    d.text((p_s + nokta_r * 2.0 + 8.0 * o * S, baslik_y_s), ad_metin, fill=_hex_rgba(YAZI), font=ad_font, anchor="lm")

    etiket, erenk = _kaynak_etiketi_coz(kaynak_etiketi)
    ad_w, _ = _metin_boyut(d, ad_metin, ad_font)
    max_rozet_g = max(60.0, ic_g_s - ad_w - 28.0 * o * S)
    rozet_font = _metin_sigdir_font(d, etiket, max_rozet_g - 16.0 * o * S, round(10.5 * o * S), round(8.5 * o * S), "semibold")
    etiket = _metin_kirp(d, etiket, rozet_font, max_rozet_g - 16.0 * o * S)
    rw, rh = _metin_boyut(d, etiket, rozet_font)
    pad_rx, pad_ry = 9.0 * o * S, 4.5 * o * S
    rx2 = w_s - p_s
    rx1 = rx2 - rw - pad_rx * 2.0
    ry1 = baslik_y_s - rh / 2.0 - pad_ry
    ry2 = baslik_y_s + rh / 2.0 + pad_ry
    d.rounded_rectangle(
        (rx1, ry1, rx2, ry2),
        radius=(ry2 - ry1) / 2.0,
        fill=_karistir_rgba(ZEMIN_UST, erenk, 0.14),
        outline=_karistir_rgba(ZEMIN_UST, erenk, 0.55),
        width=max(2, round(1.0 * o * S)),
    )
    d.text(((rx1 + rx2) / 2.0, baslik_y_s), etiket, fill=_hex_rgba(erenk), font=rozet_font, anchor="mm")

    # 5-hour and weekly quota blocks
    blok_h_s = 74.0 * o * S
    _kart_pencere_blogu_ciz(d, p_s, 52.0 * o * S, ic_g_s, blok_h_s, bes_baslik, bes, alanlar, False, o)
    _kart_pencere_blogu_ciz(d, p_s, 136.0 * o * S, ic_g_s, blok_h_s, hft_baslik, hft, alanlar, True, o)

    # Separator line
    ayrac_y_s = 224.0 * o * S
    d.line((p_s, ayrac_y_s, w_s - p_s, ayrac_y_s), fill=_karistir_rgba(ZEMIN_ORTA, KENAR, 0.85), width=max(2, round(1.0 * o * S)))

    # Last update line
    sg_metin = str(son_guncelleme or "").strip()
    if sg_metin and not sg_metin.lower().startswith(("son güncelleme", "last updated")):
        sg_metin = i18n.t("son_guncelleme_on", deger=sg_metin)
    elif not sg_metin:
        sg_metin = i18n.t("son_guncelleme_hic")
    sg_font = _font_al(round(11.0 * o * S), "semibold")
    sg_metin = _metin_kirp(d, sg_metin, sg_font, ic_g_s)
    d.text((p_s, 240.0 * o * S), sg_metin, fill=_hex_rgba(SOLUK), font=sg_font, anchor="lm")

    # Optional status/refresh note (at most 2 lines)
    temiz_not = str(not_metni or "").strip()
    if temiz_not:
        not_font = _font_al(round(11.0 * o * S), "semibold")
        satirlar = _metin_sar(d, temiz_not, not_font, ic_g_s, max_satir=2)
        nrenk = _hex_rgba(not_renk or IKINCIL)
        for idx, satir in enumerate(satirlar):
            d.text((p_s, (259.0 + idx * 17.0) * o * S), satir, fill=nrenk, font=not_font, anchor="lm")

    # Bottom action button: Refresh (existing button size is kept, centered in the row)
    dy = h - 28.0 * o
    dh_yari = 15.0 * o
    ara = 8.0 * o
    dugme_g = (w - 2.0 * p - 2.0 * ara) / 3.0

    hitboxes: dict[str, tuple[int, int, int, int]] = {}
    dugmeler = [
        ("yenile", i18n.t("yenileniyor") if yenileniyor else i18n.t("panel_yenile")),
    ]
    toplam_dugme_g = len(dugmeler) * dugme_g + max(0, len(dugmeler) - 1) * ara
    baslangic_x = (w - toplam_dugme_g) / 2.0
    for idx, (kimlik, metin_d) in enumerate(dugmeler):
        x1 = baslangic_x + idx * (dugme_g + ara)
        x2 = x1 + dugme_g
        y1 = dy - dh_yari
        y2 = dy + dh_yari
        hitboxes[kimlik] = (int(round(x1)), int(round(y1)), int(round(x2)), int(round(y2)))

        is_hover = hover_dugme == kimlik
        mesgul_bu = kimlik == "yenile" and yenileniyor
        if mesgul_bu:
            dolgu = _hex_rgba("#162B47")
            kenar = _karistir_rgba("#162B47", VURGU, 0.78)
            yazi_c = _hex_rgba(IKINCIL)
            ikon_c = _hex_rgba(VURGU)
        elif is_hover:
            dolgu = _karistir_rgba(YUZEY_HOVER, marka_renk, 0.16)
            kenar = _hex_rgba(marka_renk)
            yazi_c = _hex_rgba(YAZI)
            ikon_c = _hex_rgba(marka_renk)
        else:
            dolgu = _hex_rgba(YUZEY)
            kenar = _karistir_rgba(KENAR_PARLAK, marka_renk, 0.42)
            yazi_c = _hex_rgba(YAZI)
            ikon_c = _hex_rgba(marka_renk)

        d.rounded_rectangle(
            (x1 * S, y1 * S, x2 * S, y2 * S),
            radius=round(10.0 * o * S),
            fill=dolgu,
            outline=kenar,
            width=max(2, round(1.15 * o * S)),
        )

        ikon_r = 5.0 * o * S
        bosluk = 6.0 * o * S
        max_ty = (x2 - x1) * S - (ikon_r * 2.0 + bosluk + 12.0 * o * S)
        f_d = _metin_sigdir_font(d, metin_d, max_ty, round(11.5 * o * S), round(9.0 * o * S), "semibold")
        metin_d = _metin_kirp(d, metin_d, f_d, max_ty)
        tw, _ = _metin_boyut(d, metin_d, f_d)
        toplam_g = ikon_r * 2.0 + bosluk + tw
        bas_x = (x1 + x2) * S / 2.0 - toplam_g / 2.0
        icx = bas_x + ikon_r
        icy = dy * S

        if mesgul_bu:
            alanlar.append(("ikon", icx-2*ikon_r, icy-2*ikon_r, 4*ikon_r, 4*ikon_r,
                            (icx, icy, ikon_r, ikon_c)))
        else:
            _yenile_ikonu_ciz(d, icx, icy, ikon_r, ikon_c)

        d.text((bas_x + ikon_r * 2.0 + bosluk, icy), metin_d, fill=yazi_c, font=f_d, anchor="lm")

    katman = _Katman(img, hitboxes, alanlar)
    kart_gorseli._son = anahtar, katman
    return katman.kare(tarama_faz, donus_aci, (bes_anim_oran, hft_anim_oran))


# ================================================================ 5. TOAST (FLOATING NOTIFICATION)
def toast_boyut_hesapla(metin: str, olcek: float = 1.0) -> tuple[int, int]:
    """Returns the ideal overflow-free (width, height) for the notification text."""
    o = max(0.75, float(olcek))
    yuk = int(round(34 * o))
    gecici = Image.new("RGBA", (1, 1))
    d = ImageDraw.Draw(gecici)
    temiz = str(metin or "").strip()
    ikon_pay = 22.0 * o if temiz.startswith(("✓", "⚠")) else 0.0
    if temiz.startswith(("✓", "⚠")):
        temiz = temiz[1:].strip()
    font = _font_al(round(12.0 * o * S), "semibold")
    tw_s, _ = _metin_boyut(d, temiz, font)
    gen = max(int(round(184 * o)), int(math.ceil(tw_s / S + ikon_pay + 36.0 * o)))
    return (gen, yuk)


def toast_gorseli(w: int, h: int, metin: str, vurgu_renk: str = YESIL) -> Image.Image:
    """Renders a sleek floating toast below the top notch that does not steal focus."""
    w = max(120, int(round(w)))
    h = max(24, int(round(h)))
    w_s, h_s = w * S, h * S
    o = h / 34.0
    yaricap_s = round(min(13.0 * o, h * 0.45) * S)

    # Dark glass shell with a light accent tint (fully opaque interior, clear contrast)
    img = _kabuk_olustur(
        w_s,
        h_s,
        yaricap_s,
        False,
        vurgu_renk,
        max(2, round(1.4 * o * S)),
        ic_ton_renk=vurgu_renk,
        ic_ton_oran=0.08,
    ).copy()
    d = ImageDraw.Draw(img)

    ham = str(metin or "").strip()
    ikon_tur: str | None = None
    if ham.startswith("✓"):
        ikon_tur = "onay"
        temiz = ham[1:].strip()
    elif ham.startswith("⚠"):
        ikon_tur = "uyari"
        temiz = ham[1:].strip()
    else:
        temiz = ham

    cy = h_s / 2.0
    pad_x = 14.0 * o * S
    ikon_r = 6.2 * o * S
    ikon_blok = (ikon_r * 2.0 + 8.0 * o * S) if ikon_tur else 0.0
    max_metin_g = max(30.0, w_s - 2.0 * pad_x - ikon_blok)
    font = _metin_sigdir_font(d, temiz, max_metin_g, round(12.0 * o * S), round(9.0 * o * S), "semibold")
    temiz = _metin_kirp(d, temiz, font, max_metin_g)
    tw, _ = _metin_boyut(d, temiz, font)

    toplam_g = ikon_blok + tw
    bas_x = (w_s - toplam_g) / 2.0
    v_rgba = _hex_rgba(vurgu_renk)

    if ikon_tur == "onay":
        icx = bas_x + ikon_r
        d.ellipse(
            (icx - ikon_r * 1.22, cy - ikon_r * 1.22, icx + ikon_r * 1.22, cy + ikon_r * 1.22),
            fill=_karistir_rgba(ZEMIN_ORTA, vurgu_renk, 0.24),
        )
        _onay_ikonu_ciz(d, icx, cy, ikon_r * 0.85, v_rgba)
        metin_x = bas_x + ikon_blok
    elif ikon_tur == "uyari":
        icx = bas_x + ikon_r
        _uyari_ikonu_ciz(d, icx, cy, ikon_r * 0.95, v_rgba)
        metin_x = bas_x + ikon_blok
    else:
        metin_x = bas_x

    d.text((metin_x, cy), temiz, fill=_hex_rgba(YAZI), font=font, anchor="lm")
    return _kucult(img, w, h)
