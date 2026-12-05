"""Disposable loopback-only synthetic server for Playwright; never uses user data."""

from dataclasses import replace
import os
from pathlib import Path
import signal
import subprocess
import tempfile

import uvicorn

from teach_and_find.config import Settings
from teach_and_find.mobile.api import create_app


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="puppypi-browser-") as directory:
        if bundle := os.getenv("PUPPYPI_BROWSER_STATIC_DIR"):
            static = Path(bundle).resolve(strict=True)
        else:
            static = Path(directory) / "frontend"
            subprocess.run(
                ["npm", "--prefix", "web", "run", "build", "--", "--outDir", str(static)],
                cwd=Path(__file__).resolve().parents[1], check=True,
            )
        if not (static / "index.html").is_file():
            raise ValueError("Browser test bundle has no index.html")
        cfg = Settings()
        cfg = replace(
            cfg,
            assistant=replace(cfg.assistant, data_dir=directory),
            memory=replace(cfg.memory, enabled=True),
            vision=replace(cfg.vision, enabled=True),
            tracking=replace(cfg.tracking, enabled=True),
            enrollment=replace(cfg.enrollment, enabled=True),
            mobile=replace(
                cfg.mobile,
                robot_mode="mock",
                allow_physical_motion=False,
                pairing_token="synthetic-browser-test",
                static_dir=str(static),
            ),
        )
        app = create_app(cfg)
        @app.middleware("http")
        async def isolate_successful_pairing_attempts(request, call_next):
            response = await call_next(request)
            # Each Playwright context is an independent operator test, but all
            # share one loopback address. Preserve invalid-attempt limiting;
            # reset successful fixture pairing between cases, test server only.
            if request.url.path == "/api/session" and request.method == "POST" and response.status_code == 200:
                with app.state.sessions.lock:
                    app.state.sessions.attempts.pop(request.client.host, None)
            return response

        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=18766, access_log=False))
        for name in (signal.SIGINT, signal.SIGTERM):
            signal.signal(name, server.handle_exit)
        server.run()
