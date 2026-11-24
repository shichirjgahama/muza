# Архитектура PyMusic Wave

## Модули
```mermaid
flowchart LR
  main[main.py] --> window[ui/window.py]
  window --> pages[ui/pages.py] & dialogs[ui/dialogs.py] & widgets[ui/widgets.py] & mini[ui/mini.py] & lyricsui[ui/lyrics.py]
  window --> engines[core/engines.py] & rec[core/recommender.py] & prof[core/profile.py] & dl[core/downloader.py]
  pages --> widgets
  rec --> utils[core/utils.py]
  dl --> yt[(yt-dlp)]
  engines --> vlc[(VLC)] & qt[(Qt Multimedia)]
  utils --> deezer[(Deezer API)]
  lyricsui --> lrclib[(LRCLIB)]
```
`config.py` — пути, константы, акцентный цвет; `core/` — данные и логика без интерфейса; `ui/` — всё, что рисуется.

## Путь трека от клика до звука
1. Клик → `Main.play_idx` берёт трек из очереди.
2. Фоновый поток `resolve`: офлайн-файл → кэш → `yt-dlp` (поиск `ytsearch1:Артист Название`, куки браузера, при сбое без них) → запасное превью Deezer.
3. Пока идёт загрузка, в плеере «ПОИСК», затем «ЗАГРУЗКА N%»; следующие два трека предзагружаются.
4. `PlayerRouter` запускает файл в VLC (или Qt), громкость плавно нарастает.
5. По окончании пишутся история и событие `finish` в профиль, играет следующий трек.

## Рекомендации «Моей волны»
Профиль хранит вес `w` для каждого артиста (−10…20). События меняют вес: лайк +3, дизлайк −4, пропуск до середины −1, поздний пропуск −0,2, дослушивание +1; при каждом событии все веса умножаются на 0,99 (вкус дрейфует).

Кандидаты выбираются по режимам: `wave` (с вероятностью `1 − новизна` — любимый артист, выбранный с весом `exp(w/4)`, иначе — похожий артист), `familiar` (только любимое и лайкнутые), `shake` (похожие на два шага, без уже известных), `artist`, `only`, `radio` (Deezer radio), `tag` (подборки Deezer по настроению, ранжируются близостью к вкусу). Затем `_filter` убирает дизлайки, «не сейчас» (24 ч), недавние треки и артистов с весом < −3.

## Данные
`~/.pymusic_wave/`: `profile.json` (+ `profile.bak.json`, запись атомарная, при повреждении восстановление из копии), `pymusic.log`, `downloads/`. Временный кэш треков — в папке temp (`pymusic_cache`), чистится при запуске.

## Тесты и сборка
`run_tests.bat` / `python -m unittest discover -s tests -v`. Сборка: `build_exe.bat` (кладёт VLC внутрь, если найден), установщик: `installer.iss` (Inno Setup).
