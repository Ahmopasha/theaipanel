# TheAIWorkers eklentisi

Bu klasör TheAIWorkers'ı Claude Code, Codex, Antigravity ve Kimi Code'a bağlar: MCP sunucusunu (`theaiworkers mcp`) başlatır
ve ajana akışı anlatan beceriyi verir. Komutun kurulu olması gerekir:

```bash
pipx install theaiworkers
```

Sonra eklentiyi kurun (Claude Code): `/plugin marketplace add Ahmopasha/theaipanel` ve
`/plugin install theaiworkers@ahmopasha`. Codex: `codex plugin add theaiworkers@ahmopasha`. Kimi Code (bir oturumda):
`/plugins install https://github.com/Ahmopasha/theaipanel/tree/main/plugin-workers`. Antigravity (Gemini masaüstü
uygulamasının Antigravity bölümü): `agy plugin install https://github.com/Ahmopasha/theaipanel/tree/main/plugin-workers`.
Claude masaüstü uygulamasında terminal gerekmez: **Plugins** sayfası → **Add** → **Add marketplace** →
`Ahmopasha/theaipanel` → TheAIWorkers'ın yanındaki **+**.

TheAIWorkers bir kod görevini bölümlere ayırır; her bölümü yalıtılmış bir işçi model yapar, isteğe bağlı bir danışman
model yamayı risk açısından okur. Ekip planını ve yamayı siz onaylarsınız. Hiçbir kod ya da test çalıştırılmaz;
commit ve push yapılmaz.

Ayrıntı: [workers/README.md](../workers/README.md).
