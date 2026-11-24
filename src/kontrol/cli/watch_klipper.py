import argparse
import asyncio
from pathlib import Path
from typing import AsyncIterator

from dbus_next import BusType
from dbus_next.aio import MessageBus

from kontrol.utils.log import get_logger

log = get_logger("klipper-watcher")


def main():
    asyncio.run(_run())


async def iter_klipper(*, strip=True, skip_empty=True, skip_duplicates=True) -> AsyncIterator[str]:
    bus = await MessageBus(bus_type=BusType.SESSION).connect()
    introspection = await bus.introspect("org.kde.klipper", "/klipper")
    proxy = bus.get_proxy_object("org.kde.klipper", "/klipper", introspection)
    klipper = proxy.get_interface("org.kde.klipper.klipper")

    changed = asyncio.Event()
    klipper.on_clipboard_history_updated(changed.set)

    last_text = None

    while True:
        await changed.wait()
        changed.clear()

        try:
            text = await klipper.call_get_clipboard_contents()
        except Exception as e:
            print(f"reading clipboard: {type(e).__name__}({e})")
            continue

        if strip:
            text = text.strip()

        if skip_empty and not text:
            continue

        if not skip_duplicates or text != last_text:
            last_text = text
            yield text


async def _run():
    args = _parse_args()
    with args.outfile.open("a" if args.append else "w") as f:
        async for text in iter_klipper():
            if args.verbose:
                log.info(f"Klipper text - {len(text)}")

            print(text, file=f, flush=True)


def _parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("outfile", type=Path)
    p.add_argument("-a", "--append", action="store_true")
    p.add_argument("-v", "--verbose", action="store_true")

    return p.parse_args()


if __name__ == "__main__":
    main()
