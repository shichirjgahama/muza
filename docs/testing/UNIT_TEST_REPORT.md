# Отчёт о модульном тестировании

Дата: 03.12.2026. Проект: muza. Инструмент: unittest (стандартная библиотека Python 3.11+).
Набор: tests/test_day10_automated.py, 33 автоматических теста для 8 функций и методов.

## 1. Выбранные функции

| ID | Функция | Модуль | Назначение | Причина автоматизации |
|---|---|---|---|---|
| UT-01 | require_int | muza/validation.py | Проверяет целое число в допустимом диапазоне | Много граничных случаев, ошибка приводит к неверному лимиту |
| UT-02 | validate_search | muza/validation.py | Проверяет поисковый запрос и лимит | Критична для API и CLI, легко получить пустой запрос |
| UT-03 | sanitize | muza/audio/paths.py | Очищает имя файла от запрещённых символов | Влияет на сохранение файлов в Windows |
| UT-04 | build_path | muza/audio/paths.py | Собирает путь по шаблону | Ошибка ломает всю загрузку и структуру папок |
| UT-05 | set_duration | muza/audio/mp4.py | Правит длительность в MP4-боксах | Работа с бинарным форматом, высокий риск регрессии |
| UT-06 | parse | muza/vk_links.py | Разбирает ссылки VK | Определяет, какой источник загружать |
| UT-07 | History.mark, is_done, recent | muza/storage/db.py | Ведёт историю загрузок в SQLite | Ошибка теряет путь к файлу и статус |
| UT-08 | Track.key, artist, duration_str | muza/core/models.py | Свойства модели трека | Используются во всех слоях приложения |

## 2. Тестовые данные и изоляция

Тесты не обращаются к сети. Для файловых операций используется tempfile.TemporaryDirectory,
для базы данных SQLite создаётся временный файл history.db. MP4-файл собирается из
синтетических боксов ftyp, moov, mvhd, tkhd и mdhd. Внешние зависимости не требуются.

## 3. Результаты выполнения

Команда запуска:

    python -X utf8 -m unittest tests.test_day10_automated -v

| ID | Проверяемая функция | Ожидаемый результат | Фактический результат | Статус |
|---|---|---|---|---|
| UT-01 | require_int | 1 при минимуме 1 | 1 | Passed |
| UT-02 | require_int | 500 при максимуме 500 | 500 | Passed |
| UT-03 | require_int | ValidationError при 0 | ValidationError | Passed |
| UT-04 | require_int | ValidationError при 501 | ValidationError | Passed |
| UT-05 | require_int | ValidationError при строке | ValidationError | Passed |
| UT-06 | require_int | ValidationError при bool | ValidationError | Passed |
| UT-07 | validate_search | Пара ("lofi", 10) | ("lofi", 10) | Passed |
| UT-08 | validate_search | Обрезка пробелов | ("lofi", 5) | Passed |
| UT-09 | validate_search | ValidationError при пустой строке | ValidationError | Passed |
| UT-10 | validate_search | ValidationError при 201 символе | ValidationError | Passed |
| UT-11 | validate_search | ValidationError при лимите 0 | ValidationError | Passed |
| UT-12 | sanitize | Замена запрещённых символов | AC_DC_ Live_ | Passed |
| UT-13 | sanitize | Пустая строка даёт Unknown | Unknown | Passed |
| UT-14 | sanitize | Префикс для CON и con.txt | _CON, _con.txt | Passed |
| UT-15 | sanitize | Обрезка до 10 символов | 10 символов | Passed |
| UT-16 | build_path | Вложенный путь artist/album/track | Artist/Album/03 - Song.mp3 | Passed |
| UT-17 | build_path | Без номера трека | Song.mp3 | Passed |
| UT-18 | build_path | Добавление расширения m4a | Song.m4a | Passed |
| UT-19 | build_path | Откат при битом шаблоне | Artist/Album/03 - Song.mp3 | Passed |
| UT-20 | set_duration | Правка mvhd, tkhd и mdhd | 245000, 245000, 245*44100 | Passed |
| UT-21 | set_duration | False при нуле секунд | False | Passed |
| UT-22 | set_duration | False для отсутствующего файла | False | Passed |
| UT-23 | set_duration | False для повреждённых данных | False | Passed |
| UT-24 | vk_links.parse | Разбор ссылки на трек | kind=track, owner=331822730 | Passed |
| UT-25 | vk_links.parse | Разбор ссылки на плейлист | kind=playlist, item=109 | Passed |
| UT-26 | vk_links.parse | Разбор раздела «Моя музыка» | kind=my | Passed |
| UT-27 | vk_links.parse | None для чужого домена | None | Passed после исправления |
| UT-28 | History.mark | Запись done видна в истории | is_done=True, stats done=1 | Passed |
| UT-29 | History.mark | Ошибка не стирает прошлый путь | path сохранён, status=failed | Passed |
| UT-30 | History.recent | Сначала последняя запись | provider_id=t2 | Passed |
| UT-31 | Track.key | Ключ provider:id | demo:track-1 | Passed |
| UT-32 | Track.artist | Подстановка при пустом списке | Unknown artist | Passed |
| UT-33 | Track.duration_str | Формат mm:ss и заглушка | 2:05 и --:-- | Passed |

## 4. Найденный дефект и исправление

При первом запуске тест UT-27 завершился ошибкой: функция parse принимала ссылку
https://example.com/audio331822730_456244856 за трек VK, потому что регулярное
выражение искало только часть пути и не проверяло домен.

Исправление в muza/vk_links.py:

- добавлена проверка хоста через urllib.parse.urlparse;
- разрешены только vk.com, vk.ru и их поддомены;
- строка без схемы, начинающаяся с чужого домена, отклоняется;
- для обычных ссылок VK поведение не изменилось.

После исправления повторный запуск дал 33 успешных теста из 33.

## 5. Итоговый вывод

    ----------------------------------------------------------------------
    Ran 33 tests in 0.084s

    OK

Все 33 теста проходят. Покрыты корректные, некорректные, граничные значения
и исключительные ситуации. Найден и исправлен один реальный дефект разбора ссылок.
