import argparse
import asyncio
import logging
import socket
import sys
import webbrowser
from typing import Optional

import uvicorn

# Suppress aiohttp connector's "exception in shielded future" spam.
# These are DNS failures from sites that don't resolve — caught at application
# level in _check_site, but aiohttp still logs them internally at WARNING.
logging.getLogger("aiohttp.connector").setLevel(logging.CRITICAL)

from .scanner import Scanner
from .server import app


def _find_free_port() -> int:
    with socket.socket() as s:
        s.bind(("", 0))
        return s.getsockname()[1]


async def serve(scanner: Scanner, port: int):
    config = uvicorn.Config(
        app,
        host="127.0.0.1",
        port=port,
        log_level="error",
    )
    server = uvicorn.Server(config)
    
    # Store a reference to the server for cleanup
    scanner._server = server
    
    try:
        await server.serve()
    except asyncio.CancelledError:
        pass
    finally:
        scanner._running = False
        await scanner.cleanup()


def entry():
    parser = argparse.ArgumentParser(prog="shiomi")
    parser.add_argument("--email")
    parser.add_argument("--username")
    parser.add_argument("--phone")
    parser.add_argument("--port", type=int, default=None)
    parser.add_argument("--debug", action="store_true")
    args = parser.parse_args()

    port = args.port or _find_free_port()
    url = f"http://localhost:{port}"

    opened = webbrowser.open(url)
    if not opened:
        print(f"Open {url} in your browser", file=sys.stderr)

    scanner = Scanner()
    scanner._running = True
    
    # Create and run event loop
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    
    # Task for serving
    serve_task = loop.create_task(serve(scanner, port))
    
    try:
        loop.run_until_complete(serve_task)
    except KeyboardInterrupt:
        print("\nShutting down...")
        serve_task.cancel()
        loop.run_until_complete(serve_task)
    finally:
        scanner._running = False
        if not loop.is_closed():
            loop.run_until_complete(scanner.cleanup())
            loop.close()


if __name__ == "__main__":
    entry()