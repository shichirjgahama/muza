# Инструкция по установке и запуску muza

Название продукта: muza
Версия: 1.0.0
Дата: 08.12.2026
Тип установки: из исходного кода в виртуальное окружение Python

## 1. Системные требования

| Параметр | Минимум | Рекомендуется |
|---|---|---|
| Операционная система | Windows 10, Ubuntu 22.04, macOS 13 | Windows 11, Ubuntu 24.04, macOS 14 |
| Процессор | 2 ядра | 4 ядра |
| Оперативная память | 4 ГБ | 8 ГБ |
| Свободное место | 500 МБ без музыки | 2 ГБ и больше |
| Python | 3.10 | 3.14 |
| Сеть | нужна для поиска и загрузки | широкополосное подключение |
| Права | пользовательские | без прав администратора |

Проверенная конфигурация: Windows 11, Python 3.14.4, 16 ГБ ОЗУ, SSD.

## 2. Необходимые программы и компоненты

Обязательные компоненты:

- Python 3.10 или выше.
- pip.
- модуль venv.
- Git для получения исходного кода.
- SQLite входит в стандартную библиотеку Python.

Зависимости проекта:

| Компонент | Версия | Назначение |
|---|---|---|
| requests | 2.31 и выше | HTTP-запросы к API |
| mutagen | 1.47 и выше | теги и обложки |
| rich | 13.7 и выше | таблицы в CLI |
| python-dotenv | 1.0 и выше | чтение `.env` |
| fastapi | 0.110 и выше | веб-панель |
| uvicorn | 0.27 и выше | запуск веб-панели |
| PySide6 | 6.6 и выше | десктопный менеджер |
| cryptography | 42 и выше | HLS AES-128 |
| yt-dlp | 2024.1 и выше | необязательный YouTube |

## 3. Требования к операционной системе

### 3.1. Windows

- Windows 10 или 11, 64 бита.
- Python из официального установщика или Microsoft Store.
- PowerShell 5.1 или новее.
- Разрешённая запись в папку пользователя.

### 3.2. Linux

- Python 3.10 и выше.
- Пакеты `python3-venv` и `python3-pip`.
- Для PySide6 может понадобиться графическое окружение.

### 3.3. macOS

- macOS 13 и выше.
- Python 3.10 и выше, например из Homebrew.
- Xcode Command Line Tools для сборки отдельных зависимостей.

## 4. Получение исходного кода

### 4.1. Через Git

```bash
git clone https://github.com/shichirjgahama/muza.git
cd muza
```

### 4.2. Через архив

1. Откройте https://github.com/shichirjgahama/muza.
2. Нажмите Code, затем Download ZIP.
3. Распакуйте архив.
4. Перейдите в папку проекта в терминале.

## 5. Установка зависимостей

### 5.1. Windows PowerShell

```powershell
cd C:\Users\<пользователь>\muza
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[web,hls,desktop]"
```

Если PowerShell запрещает запуск скриптов:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

### 5.2. Linux и macOS

```bash
cd ~/muza
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[web,hls,desktop]"
```

### 5.3. Необязательный YouTube

```bash
pip install -e ".[youtube]"
```

Источник включается переменной `MUZA_YOUTUBE_ENABLED=1` и только для аудиодорожки.

### 5.4. Проверка установки пакета

```bash
python -m pip show muza
python -m muza --version
```

Ожидаемый результат: версия `1.0.0`, расположение указывает на папку проекта.

## 6. Настройка конфигурационных файлов

1. Скопируйте пример:

```powershell
copy .env.example .env
```

Для Linux и macOS:

```bash
cp .env.example .env
```

2. Откройте `.env` и заполните нужные значения.

| Переменная | Обязательна | Назначение |
|---|---|---|
| `MUZA_MUSIC_DIR` | нет | папка загрузок, по умолчанию `~/Music/muza` |
| `MUZA_TEMPLATE` | нет | шаблон пути |
| `MUZA_WORKERS` | нет | число параллельных загрузок |
| `MUZA_RETRIES` | нет | число повторов |
| `VK_TOKEN` | для VK | личный токен VK Музыки |
| `YANDEX_TOKEN` | для Яндекс Музыки | OAuth-токен |
| `JAMENDO_CLIENT_ID` | для Jamendo | ключ API |
| `AUDIUS_APP_NAME` | нет | имя приложения для Audius |
| `MUZA_SOUNDCLOUD_CLIENT_ID` | нет | свой client_id SoundCloud |
| `MUZA_LOG_LEVEL` | нет | уровень журнала |
| `MUZA_YOUTUBE_ENABLED` | нет | включает YouTube |
| `MUZA_YOUTUBE_COOKIES` | для YouTube | браузер с локальными куками |

3. Не публикуйте `.env` и не добавляйте его в Git. Файл уже исключён через `.gitignore`.

4. Токены можно сохранить и через десктопное приложение. Они записываются в `~/.muza/desktop.json` и применяются при следующем запуске.

## 7. Настройка базы данных

Отдельный сервер базы данных не нужен. Используется SQLite.

- История CLI и веб-панели: `~/.muza/muza.db`.
- История десктопного менеджера: `~/.muza/desktop.db`.
- Файлы создаются автоматически при первом запуске.
- Схема создаётся кодом, миграции не требуются.
- Для резервной копии достаточно скопировать файлы `.db`.
- Для сброса истории удалите файл при закрытом приложении.

Если нужен другой каталог, задайте `MUZA_HOME` или `MUZA_DB` до запуска.

## 8. Порядок запуска приложения

### 8.1. Проверка версии и источников

```bash
python -m muza --version
python -m muza providers
```

### 8.2. Командная строка

```bash
python -m muza search "lofi" -p archive -n 5
python -m muza get "lofi" -p archive -n 5
python -m muza history -n 10
```

### 8.3. Веб-панель

```bash
python -m muza web
```

Откройте http://127.0.0.1:8000. Сервер слушает только локальный интерфейс.

### 8.4. Десктопный менеджер

```bash
python -m muza desktop
```

Или запустите `desktop/start.bat` на Windows.

## 9. Проверка успешности установки

1. Версия выводится без ошибок:

```bash
python -m muza --version
```

Ожидается `muza 1.0.0`.

2. Список источников открывается:

```bash
python -m muza providers
```

Ожидается таблица с источниками и статусами.

3. История доступна:

```bash
python -m muza history -n 2
```

Ожидается сообщение «История пуста» или таблица записей.

4. Десктоп открывается и показывает три вкладки.

5. Тесты проходят:

```bash
python -m unittest discover -s tests
```

Ожидается `OK` и число тестов.

6. Проверка стиля:

```bash
python -m ruff check muza desktop tests
```

Ожидается `All checks passed!`.

## 10. Порядок обновления приложения

1. Закройте приложение.
2. Получите новую версию:

```bash
git pull origin main
```

3. Активируйте виртуальное окружение.
4. Обновите зависимости:

```bash
pip install -e ".[web,hls,desktop]"
```

5. Проверьте версию и тесты:

```bash
python -m muza --version
python -m unittest discover -s tests
```

6. Запустите приложение.

База данных и настройки в `~/.muza` сохраняются при обновлении.

## 11. Порядок удаления приложения

1. Закройте приложение.
2. Удалите пакет:

```bash
pip uninstall muza
```

3. Удалите папку проекта.
4. При необходимости удалите данные:

```powershell
Remove-Item -Recurse -Force $HOME\.muza
```

5. Скачанную музыку удалите отдельно, если она больше не нужна.

## 12. Возможные проблемы при установке

| Проблема | Решение |
|---|---|
| `python` не найден | Установите Python и добавьте его в PATH |
| `ModuleNotFoundError: muza` | Активируйте venv и выполните `pip install -e .` |
| Нет модуля PySide6 | Выполните `pip install -e ".[desktop]"` |
| Нет модуля fastapi | Выполните `pip install -e ".[web]"` |
| Ошибка прав на папку | Выберите папку в профиле пользователя |
| Токен не принимается | Проверьте срок действия и тип токена |

Полный список проблем и шагов диагностики находится в `docs/TROUBLESHOOTING.md`.
