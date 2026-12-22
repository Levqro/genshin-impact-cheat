# Чит для Genshin Impact

Файлы:
- `config.json` — конфигурация (сервер: EU, функции, античит, смещения/offsets)
- `genshin_cheat.py` — основной скрипт-чит с реальной реализацией
- `README.md` — это файл

## Функции (6 переключателей в GUI)
1. **Damage Boost** — множитель урона (100x к ATK и крит), запись через offset.
2. **Auto-Collect** — радиус сканирования (1500) и сбор целей.
3. **Object Highlight** — подсветка объектов (NPC, предметы, враги) с цветом (cyan).
4. **Flight** — усиленный прыжок (jump_power 5.0x).
5. **Free Skins** — разблокировка всех платных скинов бесплатно.
6. **Anti-Cheat Bypass** — сглаживание движения, троттлинг телепортов (10.0), ограничение скорости (50.0) для сервера EU.

## Реальная реализация
- **Windows API** через `ctypes`: `CreateToolhelp32Snapshot` для поиска PID процесса GenshinImpact.exe, `OpenProcess` для хэнда, `ReadProcessMemory` / `WriteProcessMemory` для чтения/записи памяти.
- **tkinter GUI** с 6 переключателями (toggle/Checkbutton), кнопкой "Apply Cheat".
- **Offset** из `config.json`: каждый функция имеет смещение (`offsets`), вычисляется как `module_base + offset`.
- **dry-run** — если процесс игры не запущен, скрипт работает в симляционном режиме.

## New Features (additions)
- **Save Config** — при нажатии "APPLY FEATURES" изменения из GUI сохраняются в config.json автоматически.
- **Highlight Color Selection** — Combobox для выбора цвета подсветки (cyan/red/yellow).
- **Logging** — все действия логируются в файл `genshin_cheat.log` для отладки.
- **Process Cleanup** — хэнда процесса закрывается при закрытии GUI, чтобы избежать утечки ресурсов.
- **Dry Run Toggle** — переключатель в GUI для управления симляционным режимом (`dry_run` в config.json).
- **Config Validation** — при загрузке config.json проверяются server, process_name, module_base, offsets, диапазоны значений, movement_smoothing (bool) и enabled флаги (bool); выводится список ошибок при невалидности.
- **Reset Config** — кнопка "RESET CONFIG" в GUI сбрасывает значения и переменные к дефолтам и сохраняет config.json.
- **Robust Write Handling** — `write_memory` возвращает `None` при ошибке, а `describe_write` выводит понятный текст ("wrote N bytes" или "write FAILED").

## Запуск
```
python genshin_cheat.py
```
Скрипт проверяет запущен ли процесс GenshinImpact.exe. Если config.json отсутствует, используется default_config() с дефолтными значениями.
- если запущен — real attach + GUI с реальными записями в память
- если не запущен — dry-run simulation с GUI и логированием

## Конфигурация (config.json)
```json
{
  "server": "eu",
  "process_name": "GenshinImpact.exe",
  "module_base": "0x140000000",
  "dry_run": false,
  "offsets": {
    "damage_boost": "0x1A8B3F0",
    "auto_collect": "0x1C2D4A0",
    "highlight": "0x1E5F6B8",
    "flight": "0x1F7A8C6",
    "free_skins": "0x209B8E4",
    "anti_cheat": "0x21BC9D2"
  },
  "features": {
    "damage_boost": { "enabled": true, "multiplier": 100.0 },
    "auto_collect": { "enabled": true, "radius": 1500.0 },
    "highlight": { "enabled": true, "color": "cyan" },
    "flight": { "enabled": true, "jump_power": 5.0 },
    "free_skins": { "enabled": true },
    "anti_cheat": { "enabled": true, "movement_smoothing": true, "teleport_throttle": 10.0, "speed_cap": 50.0 }
  }
}
```