// Küçük DOM yardımcıları: metin yalnızca textContent ile yazılır (HTML olarak yorumlanmaz).
import { T } from "./metinler.js";

export const dil = "tr";

export function yazi(anahtar) {
  return T[dil][anahtar];
}

export function oge(tur, metin, sinif) {
  const dugum = document.createElement(tur);
  if (metin != null) dugum.textContent = metin;
  if (sinif) dugum.className = sinif;
  return dugum;
}

export function dugme(anahtar, eylem, sinif) {
  const sonuc = oge("button", yazi(anahtar), sinif);
  sonuc.type = "button";
  if (eylem) sonuc.addEventListener("click", eylem);
  return sonuc;
}

export function dugmeBekliyor(tus, anahtar) {
  const onceki = tus.textContent;
  tus.textContent = yazi(anahtar);
  tus.setAttribute("aria-busy", "true");
  return () => {
    tus.textContent = onceki;
    tus.removeAttribute("aria-busy");
  };
}

export function baglanti(metin, hedef, sinif) {
  const sonuc = oge("a", metin, sinif);
  sonuc.href = hedef;
  return sonuc;
}

export function bildirim(rol = "alert") {
  const sonuc = oge("p", null, rol === "alert" ? "hata" : "bildirim");
  sonuc.setAttribute("role", rol);
  return sonuc;
}
