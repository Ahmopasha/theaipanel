# TheAIWorkers eklentisi

Bu klasör TheAIWorkers'ı Claude Code, Codex ve Antigravity'ye bağlar: MCP sunucusunu (`theaiworkers mcp`) başlatır
ve ajana akışı anlatan beceriyi verir. Komutun kurulu olması gerekir:

```bash
pipx install theaiworkers
```

Sonra eklentiyi kurun (Claude Code): `/plugin marketplace add Ahmopasha/theaipanel` ve
`/plugin install theaiworkers@ahmopasha`. Codex: `codex plugin add theaiworkers@ahmopasha`.

TheAIWorkers bir kod görevini bölümlere ayırır; her bölümü yalıtılmış bir işçi model yapar, isteğe bağlı bir danışman
model yamayı risk açısından okur. Ekip planını ve yamayı siz onaylarsınız. Hiçbir kod ya da test çalıştırılmaz;
commit ve push yapılmaz.

Ayrıntı: [workers/README.md](../workers/README.md).
