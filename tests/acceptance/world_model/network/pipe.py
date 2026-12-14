"""Forward unmodified TCP through an isolated loopback using two Unix sockets."""

import argparse
import asyncio
from functools import partial
import signal
import socket


async def copy(reader, writer):
    while chunk := await reader.read(65536):
        writer.write(chunk)
        await asyncio.wait_for(writer.drain(), 20)
    writer.write_eof()


async def bridge(reader, writer, *, connect, active, offline):
    task = asyncio.current_task()
    if offline.is_set() or len(active) >= 32:
        writer.close()
        return
    active.add(task)
    channels = [writer]
    streams = []
    try:
        incoming, outgoing = await asyncio.wait_for(connect(), timeout=10)
        channels.append(outgoing)
        for channel in channels:
            client = channel.get_extra_info("socket")
            if client.family == socket.AF_INET:
                client.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                client.setsockopt(socket.IPPROTO_TCP, socket.TCP_USER_TIMEOUT, 15000)
        streams = [asyncio.create_task(copy(reader, outgoing)), asyncio.create_task(copy(incoming, writer))]
        await asyncio.gather(*streams)
    except (OSError, asyncio.TimeoutError):
        pass
    finally:
        for stream in streams:
            stream.cancel()
        for channel in channels:
            channel.close()
        active.discard(task)


async def run(args):
    stop = asyncio.Event()
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        asyncio.get_running_loop().add_signal_handler(sig, stop.set)
    active = set()
    offline = asyncio.Event()

    def drop_connections():
        offline.set()
        print("Link offline", flush=True)
        for task in list(active):
            task.cancel()

    def restore():
        offline.clear()
        print("Link restored", flush=True)

    if args.inside:
        asyncio.get_running_loop().add_signal_handler(signal.SIGUSR1, drop_connections)
        asyncio.get_running_loop().add_signal_handler(signal.SIGUSR2, restore)
    handler = partial(bridge, active=active, offline=offline)
    entry, exit_ = ("to-link.sock", "to-server.sock") if args.inside else ("to-server.sock", "to-link.sock")
    unix = await asyncio.start_unix_server(
        partial(handler, connect=partial(asyncio.open_connection, "127.0.0.1", args.destination)), entry,
    )
    tcp = await asyncio.start_server(
        partial(handler, connect=partial(asyncio.open_unix_connection, exit_)), "127.0.0.1", args.listen,
    )
    async with unix, tcp:
        print("Forwarding", args.listen, args.destination, flush=True)
        await stop.wait()
    for task in list(active):
        task.cancel()
    await asyncio.gather(*active, return_exceptions=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("listen", type=int)
    parser.add_argument("destination", type=int)
    parser.add_argument("--inside", action="store_true")
    asyncio.run(run(parser.parse_args()))
