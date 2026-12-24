// Sayfaların ortak parçaları: durum rozetleri, form alanları, onay penceresi, onaylı gönderim.
import { T } from "./metinler.js";
import { dil, dugme, dugmeBekliyor, oge, yazi } from "./dom.js";

export const durumlar = [
  "hazirlik", "kapida", "hakem_eksik", "karar_bekliyor", "yazar_bilgisi", "brief_bekliyor",
  "kisaltma", "son_denetim", "son_kabul", "bitti", "calisiyor", "hata", "bilinmiyor",
];
export const onemler = ["kritik", "major", "minor"];

export function calismaYolu(ad) {
  return "#/calisma/" + encodeURIComponent(ad);
}

export function durumAnahtari(durum) {
  return durumlar.includes(durum) ? durum : "bilinmiyor";
}

export function durumRozeti(durum) {
  const anahtar = durumAnahtari(durum);
  return oge("span", yazi(anahtar), "rozet durum-" + anahtar);
}

export function turBilgisi({tur, max_tur}) {
  return yazi("tur") + " " + (tur ?? "—") + " / " + (max_tur ?? "—");
}

export function tarih(iso) {
  const tarih = new Date(iso);
  if (!iso || Number.isNaN(tarih.getTime())) return oge("span", "—");
  const bicim = new Intl.DateTimeFormat(dil, {dateStyle: "medium", timeStyle: "short"});
  const sonuc = oge("time", bicim.format(tarih));
  sonuc.dateTime = iso;
  return sonuc;
}

// Doğrulama turu düzenlenen son taslağı modellere gönderir: sunucu yeniden tarar; korunan desen bulursa satırları
// gösterip kullanıcıya sorulur, onaylanırsa aynı istek onayla yeniden gönderilir.
export async function veriKorumaliBasla(iseBasla, eylem, body) {
  try {
    return await iseBasla(eylem, body);
  } catch (hata) {
    if (hata.durum !== 422 || hata.kod !== "veri_koruma_onay" || body.onay) throw hata;
    const satirlar = Object.entries(hata.satirlar ?? {})
      .filter(([, numaralar]) => Array.isArray(numaralar) && numaralar.length)
      .map(([ad, numaralar]) => ad + " — " + numaralar.join(", "));
    const secim = await onayPenceresi([hata.message, ...satirlar, "", yazi("veri_onay_soru")].join("\n"),
      [["veri_onay", "birincil"], ["vazgec"]]);
    if (secim !== "veri_onay") return;
    return await iseBasla(eylem, {...body, onay: true});
  }
}

// Kullanıcıdan karar isteyen açılır pencere (modal). Seçilen düğmenin anahtarını döndürür; Esc: null.
export function onayPenceresi(mesaj, secenekler, baslik) {
  return new Promise((coz) => {
    const onceki = document.activeElement;
    const arka = oge("div", null, "pencere-arkasi");
    const pencere = oge("div", null, "pencere");
    pencere.setAttribute("role", "dialog");
    pencere.setAttribute("aria-modal", "true");
    const metin = oge("p", mesaj, "pencere-metni");
    metin.id = "pencere-metni";
    pencere.setAttribute("aria-describedby", metin.id);
    if (baslik) {
      const h = oge("h2", baslik);
      h.id = "pencere-basligi";
      pencere.setAttribute("aria-labelledby", h.id);
      pencere.append(h);
    } else {
      pencere.setAttribute("aria-labelledby", metin.id);
    }
    const tuslar = oge("div", null, "eylemler");
    const dugmeler = secenekler.map(([anahtar, sinif], sira) => dugme(anahtar, () => bitir(anahtar),
      sinif ?? (sira === 0 ? "birincil" : null)));
    tuslar.append(...dugmeler);
    pencere.append(metin, tuslar);
    arka.append(pencere);
    function bitir(sonuc) {
      document.removeEventListener("keydown", tus, true);
      arka.remove();
      onceki?.focus?.();
      coz(sonuc);
    }
    function tus(olay) {
      if (olay.key === "Escape") {
        olay.preventDefault();
        bitir(null);
      } else if (olay.key === "Tab") {         // odak pencerede kalır
        const i = dugmeler.indexOf(document.activeElement);
        const sonraki = olay.shiftKey ? (i <= 0 ? dugmeler.length - 1 : i - 1) : (i + 1) % dugmeler.length;
        olay.preventDefault();
        dugmeler[sonraki].focus();
      }
    }
    document.addEventListener("keydown", tus, true);
    document.body.append(arka);
    dugmeler[0].focus();
  });
}

export async function panoyaKopyala(metin) {
  try {
    await navigator.clipboard.writeText(metin);
    return true;
  } catch {
    const alan = oge("textarea");
    alan.value = metin;
    alan.setAttribute("readonly", "");
    alan.style.position = "fixed";
    alan.style.opacity = "0";
    document.body.append(alan);
    alan.select();
    let tamam = false;
    try {
      tamam = document.execCommand("copy");
    } catch {
      tamam = false;
    }
    alan.remove();
    return tamam;
  }
}

export function alan(anahtar, kontrol, sinif) {
  const etiket = oge("label", null, sinif);
  etiket.append(oge("span", yazi(anahtar)), kontrol);
  kontrol.name = anahtar;
  return etiket;
}

export function secici(degerler, deger, etiketle = (v) => v) {
  const giris = oge("select");
  for (const v of degerler) {
    const secenek = oge("option", etiketle(v));
    secenek.value = v;
    giris.append(secenek);
  }
  if (deger != null) giris.value = deger;
  return giris;
}

export function olcutSecici(olcutler) {
  const varsayilan = "genel";
  const olcut = secici(olcutler, olcutler.includes(varsayilan) ? varsayilan : olcutler[0]);
  olcut.required = true;
  return olcut;
}

// Çok satırlı alan için satır sayısı: kabaca 80 karakterlik satırlar, en az 2, en çok 30.
export function metinSatiri(metin) {
  const satirlar = String(metin ?? "").split("\n").reduce((top, s) => top + Math.max(1, Math.ceil(s.length / 80)), 0);
  return Math.min(30, Math.max(2, satirlar));
}

export function gbYaz(bayt) {
  if (bayt == null) return yazi("bilinmiyor_boyut");
  return (bayt / 1e9).toFixed(1).replace(".", ",") + " GB";
}

export function metinDoldur(anahtar, degerler) {
  return Object.entries(degerler).reduce((m, [k, v]) => m.replaceAll("{" + k + "}", v ?? ""), yazi(anahtar));
}

export async function eylemCalistir(alanlar, hataKutusu, tus, bekleme, eylem) {
  if (alanlar.disabled) return;
  alanlar.disabled = true;
  const dugmeyiGeriAl = dugmeBekliyor(tus, bekleme);
  hataKutusu.textContent = "";
  try {
    await eylem();
  } catch (hata) {
    hataKutusu.textContent = hata.message;
  } finally {
    dugmeyiGeriAl();
    alanlar.disabled = false;
  }
}

export function onayliGonderim(form, alanlar, hataKutusu) {
  const panel = oge("div", null, "uyari veri-onayi");
  const mesaj = oge("p");
  mesaj.setAttribute("role", "alert");
  const onay = oge("input");
  onay.type = "checkbox";
  const etiket = alan("veri_onay", onay, "onay-kutusu");
  etiket.prepend(onay);
  const soru = oge("p");
  panel.append(mesaj, soru, etiket);
  form.append(panel);
  // Bekleyen onay: hangi düğmeyle gönderildi, onay verilince isteğe eklenecek alan ve (yedek olarak) eski gövde.
  // Onay verilince eski gövde gönderilmez; form güncel hâliyle yeniden gönderilir. Böylece onaydan sonra eklenen
  // ya da silinen hakem, değişen metin, görev tanımı, ölçüt ya da rol isteğe girer; sunucu alıcı listesi onaya
  // sunulandan farklıysa güncel listeyi yeniden gösterir.
  let bekleyenOnay;
  let verilenOnay = null;
  // Aynı işlem için verilen onaylar birikir (ör. önce alıcılar, sonra veri koruma): ikinci soru onaylanınca
  // birincisi de istekte kalır. Kullanıcı formda bir şey değiştirirse ya da sunucu durumun değiştiğini söylerse
  // (409) birikenler silinir ve hepsi yeniden sorulur. Onaylar sunucunun verdiği içerik imzasına bağlıdır.
  let biriken = {};

  function onayiKaldir() {
    panel.hidden = true;
    onay.checked = false;
    bekleyenOnay = null;
  }

  function onaylariSil() {
    onayiKaldir();
    biriken = {};
  }

  function onayla() {
    const bekleyen = bekleyenOnay;
    onayiKaldir();
    if (!bekleyen) return;
    biriken = {...biriken, ...bekleyen.ek};
    const hedef = bekleyen.tus?.form;
    if (typeof hedef?.requestSubmit === "function") {
      verilenOnay = biriken;
      try {
        hedef.requestSubmit(bekleyen.tus);
      } finally {
        verilenOnay = null;                 // gönderim olmadıysa (ör. form geçersiz) onay sonraki basışa taşınmaz
      }
      return;
    }
    gonder({...bekleyen.govde, ...biriken}, bekleyen.tus, bekleyen.bekleme, bekleyen.eylem);
  }

  function imzali(hata, ek) {
    return hata.imza ? {...ek, imza: hata.imza} : ek;
  }

  async function gonder(govde, tus, bekleme, eylem) {
    if (alanlar.disabled) return;
    const body = verilenOnay ? {...govde, ...verilenOnay} : govde;
    verilenOnay = null;
    onayiKaldir();
    await eylemCalistir(alanlar, hataKutusu, tus, bekleme, async () => {
      try {
        await eylem(body);
        biriken = {};
      } catch (hata) {
        if (hata.durum === 409) biriken = {};
        if (hata.durum === 422 && hata.kod === "gonderim_onayi") {
          // İlk gönderimden önce: metnin gideceği sağlayıcılar gösterilir, kullanıcı kutuyu işaretleyince gider.
          // Onay gösterilen listeye bağlıdır: sunucu liste değiştiyse yine sorar.
          const alicilar = (Array.isArray(hata.alicilar) ? hata.alicilar : []).map((a) =>
            "• " + [a.rol, a.adapter, a.model].filter(Boolean).join(" / ") + (a.veri ? " — " + a.veri : ""));
          bekleyenOnay = {tus, bekleme, eylem, govde: body,
            ek: imzali(hata, {gonderim_onayi: hata.alicilarIzi ?? true})};
          mesaj.textContent = [hata.message, ...alicilar].join("\n");
          soru.textContent = yazi("gonderim_soru");
          etiket.firstElementChild.nextSibling.textContent = yazi("gonderim_onay");
          panel.hidden = false;
          return;
        }
        const onaylanabilir = hata.kod === "veri_koruma_onay";
        if (hata.durum !== 422 || (!onaylanabilir && hata.kod !== "veri_koruma_engel")) throw hata;
        const satirlar = [];
        for (const [ad, numaralar] of Object.entries(hata.satirlar ?? {})) {
          if (!Array.isArray(numaralar) || !numaralar.length) continue;
          const baslik = Object.hasOwn(T[dil], ad) ? yazi(ad) : ad;
          satirlar.push(baslik + " — " + numaralar.join(", "));
        }
        const aciklama = [hata.message, ...satirlar].join("\n");
        if (!onaylanabilir || body.onay) throw new Error(aciklama);
        bekleyenOnay = {tus, bekleme, eylem, govde: body, ek: imzali(hata, {onay: true})};
        mesaj.textContent = aciklama;
        soru.textContent = yazi("veri_onay_soru");
        etiket.firstElementChild.nextSibling.textContent = yazi("veri_onay");
        panel.hidden = false;
      }
    });
    if (!panel.hidden) onay.focus();
  }

  onayiKaldir();
  // Onaydan sonra metin, görev tanımı ya da ayarlar değişirse eski onay (ve eski gövde) geçersizdir: yeniden sorulur.
  // Hakem ekleme ve silme düğme tıklamasıdır (input olayı yoktur): formdaki her düğme de bekleyen onayı kapatır.
  const degisince = (olay) => { if (olay?.target !== onay) onaylariSil(); };
  form.addEventListener("input", degisince);
  form.addEventListener("change", degisince);
  form.addEventListener("click", (olay) => {
    if (olay?.target?.closest?.("button") && !panel.contains?.(olay.target)) onaylariSil();
  });
  alanlar.addEventListener("input", onaylariSil);
  alanlar.addEventListener("click", (olay) => {
    if (olay.target.closest("button")) onaylariSil();
  });
  onay.addEventListener("change", () => {
    if (onay.checked) onayla();
  });
  gonder.iptal = onaylariSil;
  return gonder;
}
