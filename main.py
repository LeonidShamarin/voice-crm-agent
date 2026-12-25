# Copyright (c) 2026 Leonid Shamarin. All rights reserved. Use needs permission, see LICENSE.
"""Start the service: python main.py"""

import logging
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))


def main() -> None:
    import truststore
    import uvicorn

    truststore.inject_into_ssl()  # trust the certificates of the operating system
    from voice_agent.app import create_app
    from voice_agent.config import load_settings

    host = os.environ.get("HOST", "127.0.0.1")
    settings = load_settings()
    if host not in ("127.0.0.1", "localhost") and not settings.access_code:
        sys.exit("Set ACCESS_CODE: without it anyone could use the demo and its AI quota.")

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    uvicorn.run(
        create_app(settings),
        host=host,
        port=int(os.environ.get("PORT", "17860")),
        ws_max_size=64 * 1024,
        log_level="info",
    )


if __name__ == "__main__":
    main()
