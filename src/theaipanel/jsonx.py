"""Model çıktısından ilk geçerli JSON nesnesini ayıklama ve şema doğrulama."""
from __future__ import annotations

import json
import os
import pathlib

import jsonschema

from .config import SCHEMAS_DIR as SCHEMA_DIR


def write_json(p: pathlib.Path, obj) -> None:
    """Geçici dosyaya yazar, sonra atomik olarak yerine koyar: kesintide eski içerik bozulmaz."""
    tmp = p.with_name(f".{p.name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, p)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def load_schema(name: str) -> dict:
    return json.loads((SCHEMA_DIR / f"{name}.json").read_text(encoding="utf-8"))


def extract_first_json_object(text: str) -> dict | None:
    """Metindeki (kod çiti içinde olsa bile) ilk geçerli JSON nesnesini döndürür."""
    decoder = json.JSONDecoder()
    i = text.find("{")
    while i != -1:
        try:
            obj, _ = decoder.raw_decode(text, i)
        except json.JSONDecodeError:
            obj = None
        if isinstance(obj, dict):
            return obj
        i = text.find("{", i + 1)
    return None


def _outer_json_error(text: str) -> str | None:
    """Metindeki ilk `{` geçerli JSON başlatmıyorsa hatası. Bu durumda extract_first_json_object iç
    nesnelere iner; şema hatası gerçek sorunu (ör. kaçırılmamış çift tırnak) gizler."""
    i = text.find("{")
    if i == -1:
        return None
    try:
        json.JSONDecoder().raw_decode(text, i)
    except json.JSONDecodeError as e:
        return f"satir {e.lineno}, sutun {e.colno}: {e.msg}"
    return None


def parse_and_validate(text: str, schema: dict) -> tuple[dict | None, str | None]:
    """(nesne, hata). Başarılıysa hata None."""
    obj = extract_first_json_object(text)
    if obj is None:
        return None, "JSON nesnesi bulunamadi"
    # Model, istemde gördüğü şemanın üst bilgisini yanıta kopyalayabiliyor; içerik değildir, rapor geçerlidir.
    for key in ("$schema", "title"):
        if key in schema and key not in schema.get("properties", {}):
            obj.pop(key, None)
    try:
        jsonschema.validate(obj, schema)
    except jsonschema.ValidationError as e:
        outer = _outer_json_error(text)
        if outer:
            return None, (f"JSON bozuk ({outer}); metin icindeki cift tirnaklari kacirin (\\\")")
        path = "/".join(str(p) for p in e.absolute_path) or "<kok>"
        return None, f"sema hatasi ({path}): {e.message}"
    return obj, None
