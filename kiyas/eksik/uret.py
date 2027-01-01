#!/usr/bin/env python3
"""Kaynak dosyalardan iki metin üretir: tam.md (hatasız) ve metin.md (bilgisi silinmiş, yerleri bozulmuş).

    python kiyas/eksik/uret.py [--denetle]

İşaretler: ⟦S1|silinecek metin⟧ ya da ⟦S1|tam hâli|kalan⟧ (silinen bilgi), ⟦D7|doğrusu|yanlışı⟧ (değiştirilen yer).
Bir örnekte 10 sorun vardır: 6 silinen bilgi (1-6), 4 değiştirilen yer (7-10). Model çağrılmaz."""
import pathlib
import re
import sys

KOK = pathlib.Path(__file__).resolve().parent
ISARET = re.compile(r"⟦([SD])(\d+)\|(.*?)⟧", re.S)


def uret(kaynak: str) -> tuple[str, str]:
    def ikiye(govde: str) -> list[str]:
        # Tablo satırı da "|" içerir; ayırıcı yalnızca S6'daki gibi satır başında olmayan tek "|"dır.
        return [govde] if govde.startswith("|") else govde.split("|", 1)

    def tam(m):
        return ikiye(m[3])[0]

    def bozuk(m):
        p = ikiye(m[3])
        if m[1] == "D" and len(p) != 2:
            raise ValueError(f"{m[1]}{m[2]}: yanlış hâli yok")
        return p[1] if len(p) == 2 else ""

    def temizle(s: str) -> str:
        """Paragrafları tek satıra toplar: satır kırılmaları silinen yeri ele vermesin."""
        cikti, kod = [], False
        for satir in re.sub(r"\n{3,}", "\n\n", s).strip().split("\n"):
            if satir.startswith("```"):
                kod = not kod
            yeni = (kod or not satir.strip() or re.match(r"(```|#|\||- |\d+\. )", satir)
                    or not cikti or not cikti[-1].strip() or re.match(r"(```|#|\|)", cikti[-1]))
            if yeni:
                cikti.append(satir.rstrip())
            else:
                cikti[-1] += " " + satir.strip()
        return "\n".join(cikti) + "\n"
    nolar = sorted(int(m[2]) for m in ISARET.finditer(kaynak))
    if nolar != list(range(1, 11)):
        raise ValueError(f"sorun numaraları 1-10 olmalı: {nolar}")
    return temizle(ISARET.sub(tam, kaynak)), temizle(ISARET.sub(bozuk, kaynak))


def main() -> int:
    farkli = 0
    for p in sorted((KOK / "kaynak").glob("*.md")):
        if p.name.endswith(".brief.md"):
            continue
        tam, bozuk = uret(p.read_text(encoding="utf-8"))
        hedef = KOK / "ornek" / p.stem
        dosyalar = {"tam.md": tam, "metin.md": bozuk,
                    "brief.md": (KOK / "kaynak" / f"{p.stem}.brief.md").read_text(encoding="utf-8")}
        for ad, icerik in dosyalar.items():
            if "⟦" in icerik or "⟧" in icerik:
                raise ValueError(f"{p.stem}/{ad}: işaret kaldı")
            yol = hedef / ad
            if "--denetle" in sys.argv:
                farkli += not yol.is_file() or yol.read_text(encoding="utf-8") != icerik
            else:
                hedef.mkdir(parents=True, exist_ok=True)
                yol.write_text(icerik, encoding="utf-8")
        print(f"{p.stem}: tam {len(tam.split())}, bozuk {len(bozuk.split())} kelime")
    return 1 if farkli else 0


if __name__ == "__main__":
    sys.exit(main())
