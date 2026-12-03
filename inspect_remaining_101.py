import json
from pathlib import Path

reg = json.loads(Path("docs/valves_registry.json").read_text(encoding="utf-8"))
skipped = reg.get("most_common_skipped_words", [])
print(f"Всего пропущено токенов: {reg['skipped_unknown_zones']} (уникальных: {reg['unique_skipped_words']})\n")
print("=== ОСТАВШИЕСЯ НЕРАСПОЗНАННЫЕ СЛОВА (ТОП-50) ===")
for item in skipped:
    print(f"  {item['word']:22s} : {item['count']}x")
