from __future__ import annotations

import asyncio
import logging
from typing import Awaitable, Callable, Iterable, List, Optional, Tuple
from urllib.parse import urlencode

from .config import proxy_config
from .raw_websocket import RawWebSocket

log = logging.getLogger('tg-mtproto-proxy')

DEFAULT_ALLOWED_HOSTS = ('api.telegram.org',)
CONNECT_READ_TIMEOUT = 15.0
CONNECT_OPEN_TIMEOUT = 12.0
HTTP_HEADER_LIMIT = 64 * 1024
BRIDGE_CHUNK_SIZE = 64 * 1024

_Connector = Callable[[str, str, bool], Awaitable[object]]

class BotApiProxyError(Exception):

def normalize_allowed_hosts(hosts: Iterable[str]) -> List[str]:
    result: List[str] = []
    for host in hosts or ():
        item = str(host).strip().lower().rstrip('.')
        if item and item not in result:
            result.append(item)
    return result

def _split_target(target: str) -> Tuple[str, int]:
    if target.startswith('['):
        end = target.find(']')
        if end < 0 or end + 1 >= len(target) or target[end + 1] != ':':
            raise BotApiProxyError('invalid CONNECT target')
        host = target[1:end]
        port_text = target[end + 2:]
    else:
        host, separator, port_text = target.rpartition(':')
        if not separator:
            raise BotApiProxyError('CONNECT target must include a port')
    if not host:
        raise BotApiProxyError('CONNECT target host is empty')
    try:
        port = int(port_text)
    except ValueError:
        raise BotApiProxyError('CONNECT target port is invalid') from None
    if not 1 <= port <= 65535:
        raise BotApiProxyError('CONNECT target port is out of range')
    return host.lower().rstrip('.'), port

def parse_connect_request(raw: bytes) -> Tuple[str, int]:
    try:
        head = raw.decode('latin-1')
    except Exception as exc:
        raise BotApiProxyError('invalid CONNECT request encoding') from exc
    lines = head.split('\r\n')
    if not lines or not lines[0].strip():
        raise BotApiProxyError('empty CONNECT request')
    parts = lines[0].split()
    if len(parts) != 3 or parts[0].upper() != 'CONNECT':
        raise BotApiProxyError('only CONNECT requests are supported')
    if not parts[2].upper().startswith('HTTP/'):
        raise BotApiProxyError('invalid HTTP version in CONNECT request')
    return _split_target(parts[1])

class BotApiTunnel:
    def __init__(
        self,
        worker_domains: Iterable[str],
        allowed_hosts: Iterable[str] = DEFAULT_ALLOWED_HOSTS,
        *,
        connector: Optional[_Connector] = None,
    ):
        self.worker_domains = []
        for domain in worker_domains or ():
            item = str(domain).strip()
            if item and item not in self.worker_domains:
                self.worker_domains.append(item)
        self.allowed_hosts = tuple(normalize_allowed_hosts(allowed_hosts))
        if not self.worker_domains:
            raise ValueError(
                'at least one Cloudflare Worker domain is required '
                '(--cfproxy-worker-domain)')
        if not self.allowed_hosts:
            raise ValueError('at least one allowed target host is required')
        self._connector = connector
        self._next_worker = 0

    def allows(self, host: str, port: int) -> bool:
        normalized = host.strip().lower().rstrip('.')
        return port == 443 and normalized in self.allowed_hosts

    async def open(self, host: str, port: int):
        normalized = host.strip().lower().rstrip('.')
        if not self.allows(normalized, port):
            raise BotApiProxyError(
                f'target {host}:{port} is not allowed for the Bot API tunnel')
        path = '/apiws?' + urlencode({'dst': normalized, 'dc': 2})
        secure = not proxy_config.disable_secure
        count = len(self.worker_domains)
        failures = []
        for offset in range(count):
            index = (self._next_worker + offset) % count
            domain = self.worker_domains[index]
            try:
                if self._connector is not None:
                    ws = await self._connector(domain, path, secure)
                else:
                    ws = await RawWebSocket.connect(
                        domain, domain,
                        timeout=CONNECT_OPEN_TIMEOUT,
                        path=path,
                        secure=secure,
                    )
            except Exception as exc:
                failures.append(f'{domain}: {exc!r}')
                log.debug('Bot API tunnel via %s failed: %r', domain, exc)
                continue
            self._next_worker = (index + 1) % count
            log.debug('Bot API tunnel for %s via %s (secure=%s)',
                      normalized, domain, secure)
            return ws
        detail = '; '.join(failures) if failures else 'no worker domains'
        raise BotApiProxyError(
            f'could not connect to the Cloudflare Worker for {normalized}: '
            f'{detail}')

class BotApiProxyServer:
    def __init__(self, host: str, port: int, tunnel: BotApiTunnel):
        self.host = host
        self.port = port
        self.tunnel = tunnel
        self._server: Optional[asyncio.AbstractServer] = None
        self._tasks = set()
        self._closing = False

    async def start(self) -> 'BotApiProxyServer':
        if self._server is not None:
            return self
        self._server = await asyncio.start_server(
            self._accept,
            self.host,
            self.port,
            limit=HTTP_HEADER_LIMIT,
        )
        if self.port == 0 and self._server.sockets:
            self.port = self._server.sockets[0].getsockname()[1]
        log.info('Bot API HTTP CONNECT proxy listening on %s:%d',
                 self.host, self.port)
        return self

    def _accept(self, reader, writer):
        if self._closing:
            writer.close()
            return
        task = asyncio.create_task(self._handle_client(reader, writer))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def close(self):
        self._closing = True
        server = self._server
        self._server = None
        if server is not None:
            server.close()
            await server.wait_closed()
        tasks = list(self._tasks)
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        self._tasks.clear()

    @staticmethod
    async def _send_error(writer, status: int, reason: str, message: str):
        body = message.encode('utf-8', 'replace')
        head = (
            f'HTTP/1.1 {status} {reason}\r\n'
            f'Content-Type: text/plain; charset=utf-8\r\n'
            f'Content-Length: {len(body)}\r\n'
            f'Connection: close\r\n\r\n'
        ).encode('ascii')
        try:
            writer.write(head + body)
            await writer.drain()
        except Exception:
            pass

    async def _handle_client(self, reader, writer):
        peer = writer.get_extra_info('peername')
        label = f'{peer[0]}:{peer[1]}' if peer else '?'
        ws = None
        try:
            try:
                raw = await asyncio.wait_for(
                    reader.readuntil(b'\r\n\r\n'),
                    timeout=CONNECT_READ_TIMEOUT,
                )
            except asyncio.TimeoutError:
                await self._send_error(
                    writer, 408, 'Request Timeout', 'request timed out')
                return
            except (asyncio.IncompleteReadError,
                    asyncio.LimitOverrunError,
                    ConnectionError):
                return

            try:
                host, port = parse_connect_request(raw)
            except BotApiProxyError as exc:
                log.warning('[%s] rejected Bot API request: %s', label, exc)
                await self._send_error(writer, 400, 'Bad Request', str(exc))
                return

            if not self.tunnel.allows(host, port):
                log.warning('[%s] Bot API CONNECT to %s:%d is not allowed',
                            label, host, port)
                await self._send_error(
                    writer, 403, 'Forbidden', 'target not allowed')
                return

            try:
                ws = await self.tunnel.open(host, port)
            except Exception as exc:
                log.warning('[%s] Bot API tunnel to %s:%d failed: %s',
                            label, host, port, exc)
                await self._send_error(
                    writer, 502, 'Bad Gateway', 'upstream connection failed')
                return

            writer.write(
                b'HTTP/1.1 200 Connection Established\r\n'
                b'Proxy-Agent: tg-ws-proxy\r\n'
                b'\r\n')
            await writer.drain()
            log.debug('[%s] Bot API tunnel established: %s:%d',
                      label, host, port)
            await self._bridge(reader, writer, ws, label)
        except asyncio.CancelledError:
            raise
        except ConnectionError:
            pass
        except Exception as exc:
            log.debug('[%s] Bot API proxy error: %r', label, exc)
        finally:
            if ws is not None:
                try:
                    await ws.close()
                except Exception:
                    pass
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass

    async def _bridge(self, reader, writer, ws, label: str):
        async def client_to_worker():
            while True:
                data = await reader.read(BRIDGE_CHUNK_SIZE)
                if not data:
                    return
                await ws.send(data)

        async def worker_to_client():
            while True:
                data = await ws.recv()
                if data is None:
                    return
                writer.write(data)
                await writer.drain()

        tasks = [
            asyncio.create_task(client_to_worker()),
            asyncio.create_task(worker_to_client()),
        ]
        try:
            await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for task in tasks:
                task.cancel()
            for task in tasks:
                try:
                    await task
                except BaseException:
                    pass
            log.debug('[%s] Bot API tunnel closed', label)