FROM python:3.12-slim-bookworm@sha256:34386ef0cb081344d7ec1c103ba398e6e9f64e9ab3a1509accc92a4e24a07258 AS python-base

FROM python-base AS build
RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc libc6-dev git \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir uv==0.11.32
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --locked --no-dev --extra app --no-install-project --python /usr/local/bin/python

FROM python-base AS sqlite-build
RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc libc6-dev make \
    && rm -rf /var/lib/apt/lists/*
ADD --checksum=sha256:926ef8d3eab93fbf6e06011901273eec076b25594a4e1cdadd50c987f4f6d64e https://sqlite.org/2026/sqlite-autoconf-3540100.tar.gz /tmp/sqlite.tar.gz
RUN mkdir /tmp/sqlite \
    && tar -xzf /tmp/sqlite.tar.gz -C /tmp/sqlite --strip-components=1 \
    && cd /tmp/sqlite \
    && ./configure --prefix=/opt/sqlite --disable-static --disable-readline --all \
    && make -j2 \
    && make install \
    && install -m 755 "$(readlink -f /opt/sqlite/lib/libsqlite3.so.0)" /opt/libsqlite3.so.0

FROM python-base AS sqlite-runtime
COPY --from=sqlite-build /opt/libsqlite3.so.0 /usr/local/lib/libsqlite3.so.0
RUN ldconfig \
    && python -c 'import sqlite3; assert sqlite3.sqlite_version == "3.54.1", sqlite3.sqlite_version'

FROM sqlite-runtime
WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH" PYTHONPATH=/app PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY --from=build /app/.venv /app/.venv
COPY teach_and_find teach_and_find
COPY scripts/gazebo_session.py scripts/gazebo_session.py
COPY deployment/simulation deployment/simulation
COPY operator-static /opt/scout/ui/operator
COPY admin-static /opt/scout/ui/admin
ENV PUPPYPI_APP_STATIC_DIR=/opt/scout/ui/operator
