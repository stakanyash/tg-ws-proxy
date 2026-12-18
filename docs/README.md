 <div align="center">

**[🇷🇺 Русский](./RU/README.md) • 🇬🇧 English**

</div>

<div align="center">
  <br />
  <p>
    <img width="1729" height="910" alt="tgwsproxy" src="./images/workflow.png" />
  </p>
</div>

> [!NOTE]
> This is a fork of [Flowseal/tg-ws-proxy](https://github.com/Flowseal/tg-ws-proxy).
> It retains the original MTProto proxy functionality and adds an HTTP CONNECT proxy for Telegram Bot API traffic.
>
> See [Fork Changes](#fork-changes) for details.

# TG WS Proxy

**Local MTProto proxy** for Telegram Desktop that **speeds up Telegram**, redirecting traffic through WebSocket connections. Data is transmitted in the same encrypted form, and no external servers are needed.

<picture>
  <source srcset="./images/preview-dark.png" media="(prefers-color-scheme: dark)">
  <img src="./images/preview-white.png">
</picture>

## Fork Changes

This fork extends the original project with additional functionality for Telegram bots:

- **Telegram Bot API support** - an HTTP CONNECT proxy for `api.telegram.org:443`.
- **Cloudflare Worker transport** - forwards encrypted TLS traffic through the existing WebSocket transport.
- **Destination restriction** - the Bot API proxy only allows connections to `api.telegram.org:443`.

The original MTProto proxy functionality remains available and is not required for Bot API usage.

See [Bot API Proxy Setup](./EN/README.docker.md#telegram-bot-api-through-the-worker) for configuration details.

## Navigation

- **🚀 Quick Start**
  - **[Windows](./EN/README.windows.md)**
  - **[macOS](./EN/README.macos.md)**
  - **[Linux](./EN/README.linux.md)**
  - **[Docker](./EN/README.docker.md)**
- [Cloudflare Worker Setup (free alternative to CF proxy)](./EN/CfWorker.md)
- [Cloudflare Domain Setup (CF proxy)](./EN/CfProxy.md)
- [Telegram Test Environment (Test DCs)](./EN/TestDc.md)
- [Fake TLS + upstream in Nginx](./EN/FakeTlsNginx.md)
- [Tray Application Configuration Files](./EN/TrayConfig.md)
- [Building from Source](./EN/BuildFromSource.md)
- [Contributor Guide](./EN/CONTRIBUTING.md)

## Windows: Quick Start

Go to the [releases page](https://github.com/Flowseal/tg-ws-proxy/releases) and download:

- `TgWsProxy_windows.exe` (Windows 10+ x64)
- `TgWsProxy_windows_arm64.exe` (Windows 10+ ARM64)
- `TgWsProxy_windows_7_64bit.exe` (Windows 7 x64)
- `TgWsProxy_windows_7_32bit.exe` (Windows 7 x32)

On first launch, a window will open with instructions for connecting Telegram Desktop. **The application minimizes to system tray.**

### Tray Menu

- **Open in Telegram** - automatically configure proxy via `tg://proxy` link
- **Copy Link** - copy the proxy connection link
- **Restart Proxy** - restart without exiting the application
- **Settings...** - GUI configuration editor (app version, optional GitHub update checks)
- **Open Logs** - open log file
- **Exit** - stop proxy and close application

### Configuring Telegram Desktop

**Automatic Setup**

Right-click the tray icon and select **"Open in Telegram"**.

If it doesn't work (Telegram doesn't open with proxy), follow these steps:

1. Right-click the tray icon and select **"Copy Link"**
2. Send the link to "Saved Messages" in Telegram and click it
3. Connect

**Manual Setup**

1. Telegram → **Settings** → **Advanced** → **Connection type** → **Proxy**
2. Add proxy:
   - **Type:** MTProto
   - **Server:** `127.0.0.1` (or your custom address)
   - **Port:** `1443` (or your custom port)
   - **Secret:** from settings or logs

## How It Works

```text
Telegram Desktop → MTProto Proxy (127.0.0.1:1443) → WebSocket → Telegram DC
```

1. Application starts MTProto proxy on `127.0.0.1:1443`
2. Intercepts connections to Telegram IP addresses
3. Extracts DC ID from MTProto obfuscation init packet
4. Establishes WebSocket connection (TLS) to corresponding DC via Telegram domains
5. If WS unavailable (302 redirect) - automatically switches to CfProxy / direct TCP connection

> [!IMPORTANT]
> ### Photos/Videos Not Loading?
> **In proxy settings, leave only `4:149.154.167.220` in DC → IP**
>
> **If that doesn't work, clear the field completely**
>
> This issue occurs on non-Premium accounts.
>
> If still not working, set up your own domain following: [CfProxy.md](./EN/CfProxy.md)

## Telegram Bot API Proxy

This fork also includes an HTTP CONNECT proxy for applications that use the Telegram Bot API over HTTPS.

Unlike Telegram Desktop, Bot API clients such as `python-telegram-bot` communicate with `api.telegram.org` using HTTPS. They cannot use the MTProto listener directly.

The additional HTTP CONNECT proxy solves this by forwarding the encrypted TLS connection through the existing Cloudflare Worker transport.

```text
Bot API client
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

The Bot API proxy:

- Accepts HTTP CONNECT requests on a separate local port.
- Allows connections to `api.telegram.org:443` only.
- Uses the existing Cloudflare Worker transport.
- Does not require changes to the original MTProto listener.
- Does not expose the Bot API proxy to the network unless explicitly configured to do so.

For setup instructions, see:

- [Docker configuration](./EN/README.docker.md#telegram-bot-api-through-the-worker)
- [Building from source](./EN/BuildFromSource.md)

## Automatic Build

The project contains PyInstaller specs ([`packaging/windows.spec`](../packaging/windows.spec), [`packaging/macos.spec`](../packaging/macos.spec), [`packaging/linux.spec`](../packaging/linux.spec)) and GitHub Actions workflow ([`.github/workflows/build.yml`](../.github/workflows/build.yml)) for automated builds.

Minimum supported OS versions for current binary builds:

- Windows 10+ x64 for `TgWsProxy_windows.exe`
- Windows 10+ ARM64 for `TgWsProxy_windows_arm64.exe`
- Windows 7 (x64) for `TgWsProxy_windows_7_64bit.exe`
- Windows 7 (x32) for `TgWsProxy_windows_7_32bit.exe`
- Intel macOS 10.15+
- Apple Silicon macOS 11.0+
- Linux x86_64 (AppIndicator required for system tray)

## Contributors

This fork is based on the original [Flowseal/tg-ws-proxy](https://github.com/Flowseal/tg-ws-proxy) project.

Thanks to Flowseal and everyone who contributes to the original project.

For the original project's contributors, see the [upstream contributors page](https://github.com/Flowseal/tg-ws-proxy/graphs/contributors).

## License

[MIT License](../LICENSE)
