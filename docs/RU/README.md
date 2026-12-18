 <div align="center">

**🇷🇺 Русский • [🇬🇧 English](../README.md)**

</div>

<div align="center">
  <br />
  <p>
    <img width="1729" height="910" alt="tgwsproxy" src="../images/workflow.png" />
  </p>
</div>

> [!NOTE]
> Это форк оригинального проекта [Flowseal/tg-ws-proxy](https://github.com/Flowseal/tg-ws-proxy).
> В нём сохранена исходная функциональность MTProto-прокси и добавлена поддержка HTTP CONNECT для работы с Telegram Bot API.
>
> Подробнее: [Изменения форка](#изменения-форка).

# TG WS Proxy

**Локальный MTProto-прокси** для Telegram Desktop, который **ускоряет работу Telegram**, перенаправляя трафик через WebSocket-соединения. Данные передаются в том же зашифрованном виде, а для работы не нужны сторонние серверы.

<picture>
  <source srcset="../images/preview-dark.png" media="(prefers-color-scheme: dark)">
  <img src="../images/preview-white.png">
</picture>

## Изменения форка

В этом форке добавлена дополнительная функциональность для работы с Telegram-ботами:

- **Поддержка Telegram Bot API** — HTTP CONNECT-прокси для `api.telegram.org:443`.
- **Транспорт через Cloudflare Worker** — передача зашифрованного TLS-трафика через существующий WebSocket-транспорт.
- **Ограничение назначения** — Bot API-прокси разрешает подключения только к `api.telegram.org:443`.

Исходная функциональность MTProto-прокси сохранена и не требуется для работы с Bot API.

Инструкции по настройке: [Прокси для Telegram Bot API](./README.docker.md#telegram-bot-api-через-worker).

## Навигация

- **🚀 Быстрый старт**
  - **[Windows](./README.windows.md)**
  - **[macOS](./README.macos.md)**
  - **[Linux](./README.linux.md)**
  - **[Docker](./README.docker.md)**
- [Настройка Cloudflare Worker'а (бесплатный аналог CF-прокси)](./CfWorker.md)
- [Настройка Cloudflare-домена (CF-прокси)](./CfProxy.md)
- [Тестовое окружение Telegram (тестовые DC)](./TestDc.md)
- [Fake TLS + upstream в Nginx](./FakeTlsNginx.md)
- [Файлы конфигурации Tray-приложения](./TrayConfig.md)
- [Установка из исходников](./BuildFromSource.md)
- [Руководство для контрибьюторов](../CONTRIBUTING.md)

## Windows: быстрый старт

Перейдите на [страницу релизов](https://github.com/Flowseal/tg-ws-proxy/releases) и скачайте:

- `TgWsProxy_windows.exe` (Windows 10+ x64)
- `TgWsProxy_windows_arm64.exe` (Windows 10+ ARM64)
- `TgWsProxy_windows_7_64bit.exe` (Windows 7 x64)
- `TgWsProxy_windows_7_32bit.exe` (Windows 7 x32)

При первом запуске откроется окно с инструкцией по подключению Telegram Desktop. **Приложение сворачивается в системный трей.**

### Меню трея

- **Открыть в Telegram** — автоматически настроить прокси через ссылку `tg://proxy`
- **Скопировать ссылку** — скопировать ссылку для подключения
- **Перезапустить прокси** — перезапуск без выхода из приложения
- **Настройки...** — GUI-редактор конфигурации (версия приложения, опциональная проверка обновлений с GitHub)
- **Открыть логи** — открыть файл логов
- **Выход** — остановить прокси и закрыть приложение

### Настройка Telegram Desktop

**Автоматическая настройка**

Щёлкните правой кнопкой мыши по значку в трее и выберите **«Открыть в Telegram»**.

Если это не сработало (Telegram не открылся с подключением), выполните следующие действия:

1. Щёлкните правой кнопкой мыши по значку в трее и выберите **«Скопировать ссылку»**.
2. Отправьте ссылку в «Избранное» в Telegram и нажмите на неё.
3. Подключитесь.

**Ручная настройка**

1. Telegram → **Настройки** → **Продвинутые настройки** → **Тип подключения** → **Прокси**.
2. Добавьте прокси:
   - **Тип:** MTProto
   - **Сервер:** `127.0.0.1` (или указанный вами адрес)
   - **Порт:** `1443` (или указанный вами порт)
   - **Secret:** из настроек или логов.

## Как это работает

```text
Telegram Desktop → MTProto Proxy (127.0.0.1:1443) → WebSocket → Telegram DC
```

1. Приложение запускает MTProto-прокси на `127.0.0.1:1443`.
2. Перехватывает подключения к IP-адресам Telegram.
3. Извлекает DC ID из MTProto obfuscation init-пакета.
4. Устанавливает WebSocket-соединение (TLS) с соответствующим DC через домены Telegram.
5. Если WS недоступен (302 redirect), автоматически переключается на CfProxy или прямое TCP-соединение.

> [!IMPORTANT]
> ### Не загружаются фото или видео?
>
> **В настройках прокси в разделе DC → IP оставьте только `4:149.154.167.220`.**
>
> **Если это не помогло, полностью очистите поле.**
>
> Подобная проблема встречается на аккаунтах без Premium.
>
> Если проблема сохраняется, настройте собственный домен по инструкции: [CfProxy.md](./CfProxy.md).

## Прокси для Telegram Bot API

В этом форке также реализован HTTP CONNECT-прокси для приложений, использующих Telegram Bot API через HTTPS.

В отличие от Telegram Desktop, библиотеки для работы с Bot API, например `python-telegram-bot`, обращаются к `api.telegram.org` по HTTPS. Напрямую использовать для этого MTProto-прослушиватель нельзя.

HTTP CONNECT-прокси решает эту проблему: он передаёт зашифрованное TLS-соединение через существующий транспорт Cloudflare Worker.

```text
Клиент Bot API
      |
      | HTTP CONNECT
      v
TG WS Proxy
      |
      | WebSocket
      v
Cloudflare Worker
      |
      | TCP + TLS
      v
api.telegram.org:443
```

Особенности Bot API-прокси:

- Принимает HTTP CONNECT-запросы на отдельном локальном порту.
- Разрешает подключения только к `api.telegram.org:443`.
- Использует существующий транспорт Cloudflare Worker.
- Не требует изменений исходного MTProto-прослушивателя.
- Не публикует Bot API-прокси во внешнюю сеть без соответствующей настройки.

Инструкции по настройке:

- [Настройка Docker](./README.docker.md#прокси-для-telegram-bot-api-через-worker).
- [Сборка из исходников](./BuildFromSource.md).

## Автоматическая сборка

Проект содержит спецификации PyInstaller ([`packaging/windows.spec`](../../packaging/windows.spec), [`packaging/macos.spec`](../../packaging/macos.spec), [`packaging/linux.spec`](../../packaging/linux.spec)) и GitHub Actions workflow ([`.github/workflows/build.yml`](../../.github/workflows/build.yml)) для автоматической сборки.

Минимально поддерживаемые версии ОС для текущих бинарных сборок:

- Windows 10+ x64 для `TgWsProxy_windows.exe`
- Windows 10+ ARM64 для `TgWsProxy_windows_arm64.exe`
- Windows 7 (x64) для `TgWsProxy_windows_7_64bit.exe`
- Windows 7 (x32) для `TgWsProxy_windows_7_32bit.exe`
- Intel macOS 10.15+
- Apple Silicon macOS 11.0+
- Linux x86_64 (требуется AppIndicator для системного трея)

## Контрибьюторы

Этот форк основан на оригинальном проекте [Flowseal/tg-ws-proxy](https://github.com/Flowseal/tg-ws-proxy).

Спасибо Flowseal и всем, кто участвует в развитии оригинального проекта ❤️

Список участников оригинального проекта доступен на [странице контрибьюторов upstream-репозитория](https://github.com/Flowseal/tg-ws-proxy/graphs/contributors).

## Лицензия

[MIT License](../../LICENSE)
