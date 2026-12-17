// VS Code sekmesindeki (webview) köprü: arayüzün /api isteklerini eklentiye iletir. Arayüzün kendisi değişmez.
//
// - Sekme ağa doğrudan istek atamaz (CSP connect-src yalnız blob:). fetch("/api/...") çağrıları VS Code iletisine
//   çevrilir; eklenti isteği 127.0.0.1'e oturum anahtarıyla gönderir. Anahtar bu sayfaya hiç gelmez.
// - Arayüz anahtarı adresin # parçasında arar; burada yer tutucu "vscode" verilir (sunucuya gitmez, eklenti yok sayar).
// - Panoya kopyalama ve dosya indirme VS Code'un kendi olanaklarıyla yapılır (sekmede ikisi de çalışmaz).
(function () {
  "use strict";
  const vscode = acquireVsCodeApi();
  const betik = document.currentScript;
  let ayarlar = {};
  try {
    ayarlar = JSON.parse((betik && betik.dataset.ayarlar) || "{}");
  } catch (e) {
    ayarlar = {};
  }

  // Başlangıç adresi: arayüzün kendi kuralıyla (#t=...&git=/yol) istenen sayfa açılır.
  const yol = typeof ayarlar.yol === "string" && /^\/[A-Za-z0-9%._~/-]*$/.test(ayarlar.yol) ? ayarlar.yol : "/";
  if (!location.hash.startsWith("#t=")) {
    history.replaceState(null, "", "#t=vscode" + (yol !== "/" ? "&git=" + yol : ""));
  }
  // Sayfa içinde adres değişince de arayüz yer tutucuyu oturum belleğinde bulsun.
  try {
    sessionStorage.setItem("theaipanel-belirtec", "vscode");
    sessionStorage.setItem("theaiworkers-belirtec", "vscode");
  } catch (e) {
    /* yok sayılır */
  }

  const bekleyenler = new Map();
  let sayac = 0;
  const asilFetch = window.fetch.bind(window);

  function iptalHatasi() {
    return new DOMException("İstek iptal edildi", "AbortError");
  }

  window.fetch = function (girdi, secenek) {
    secenek = secenek || {};
    const url = typeof girdi === "string" ? girdi : girdi && girdi.url;
    if (typeof url === "string" && url.startsWith("blob:")) return asilFetch(girdi, secenek);
    if (typeof url !== "string" || !url.startsWith("/api")) {
      return Promise.reject(new TypeError("Bu sekmeden yalnız panelin kendi adreslerine istek gider."));
    }
    const sinyal = secenek.signal;
    if (sinyal && sinyal.aborted) return Promise.reject(iptalHatasi());
    const no = ++sayac;
    const yontem = String(secenek.method || "GET").toUpperCase();
    const govde = typeof secenek.body === "string" ? secenek.body : undefined;
    return new Promise(function (coz, reddet) {
      bekleyenler.set(no, {coz: coz, reddet: reddet});
      if (sinyal) {
        sinyal.addEventListener("abort", function () {
          if (bekleyenler.delete(no)) reddet(iptalHatasi());
        }, {once: true});
      }
      vscode.postMessage({tur: "istek", no: no, yontem: yontem, yol: url, govde: govde});
    });
  };

  // Pano: arayüz navigator.clipboard.writeText kullanır.
  try {
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: {
        writeText: function (metin) {
          vscode.postMessage({tur: "pano", metin: String(metin)});
          return Promise.resolve();
        },
      },
    });
  } catch (e) {
    /* tarayıcı izin vermezse kopyalama düğmesi kendi hatasını gösterir */
  }

  // İndirme: <a download href="blob:..."> tıklaması VS Code'un kaydetme penceresine gider.
  const asilTik = HTMLAnchorElement.prototype.click;
  HTMLAnchorElement.prototype.click = function () {
    if (this.download && this.href && this.href.startsWith("blob:")) {
      const ad = this.download;
      asilFetch(this.href)
        .then(function (y) { return y.arrayBuffer(); })
        .then(function (tampon) {
          const baytlar = new Uint8Array(tampon);
          let ikili = "";
          for (let i = 0; i < baytlar.length; i += 0x8000) {
            ikili += String.fromCharCode.apply(null, baytlar.subarray(i, i + 0x8000));
          }
          vscode.postMessage({tur: "indir", ad: ad, veri: btoa(ikili)});
        })
        .catch(function () { /* yok sayılır */ });
      return;
    }
    return asilTik.call(this);
  };

  window.addEventListener("message", function (olay) {
    const m = olay.data;
    if (!m || typeof m !== "object") return;
    if (m.tur === "yanit" || m.tur === "hata") {
      const b = bekleyenler.get(m.no);
      if (!b) return;
      bekleyenler.delete(m.no);
      if (m.tur === "hata") {
        b.reddet(new TypeError(typeof m.mesaj === "string" ? m.mesaj : "bağlantı hatası"));
      } else {
        b.coz(new Response(m.govde, {status: m.durum, headers: {"Content-Type": "application/json; charset=utf-8"}}));
      }
      return;
    }
    if (m.tur === "git" && typeof m.yol === "string" && /^\/[A-Za-z0-9%._~/-]*$/.test(m.yol)) {
      if (location.hash === "#" + m.yol) window.dispatchEvent(new HashChangeEvent("hashchange"));
      else location.hash = m.yol;
      return;
    }
    if (m.tur === "taslak" && m.veri && typeof m.anahtar === "string" && m.anahtar.startsWith("theaipanel-taslak:")) {
      try {
        localStorage.setItem(m.anahtar, JSON.stringify(m.veri));
      } catch (e) {
        /* depolama kapalıysa taslak gelmez; kullanıcı dosyayı formdan seçer */
      }
      if (location.hash === "#/yeni") window.dispatchEvent(new HashChangeEvent("hashchange"));
      else location.hash = "/yeni";
    }
  });

  vscode.postMessage({tur: "hazir"});
})();
