"""Hizmet katmanı: komut satırı, web arayüzü ve MCP sunucusunun ortak kullanım durumları.

- calismalar: çalışma oluşturma, başlatma, kararlar, devam, bitirme, son taslak, arşiv (kilit ve onay kurallarıyla)
- durum: çalışmanın aşaması ve kullanıcıya gösterilen ileti
- isler: arka plan işleri (web ve MCP)
- hatalar: HizmetHatasi; arayüz kendi biçimine çevirir (web: HTTP yanıtı, MCP: araç hatası, CLI: ileti)

Arayüz katmanları (cli, ui, mcp_sunucu) çekirdeğe (loop, round ...) doğrudan değil, mümkün olduğunca buradan
ulaşır; böylece aynı kural (ör. ilk turda asgari hakem sayısı, gönderim onayı) her girişte aynı işler.
"""
