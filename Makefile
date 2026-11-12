UV_PROJECT_ENVIRONMENT ?= .venv-dev
export UV_PROJECT_ENVIRONMENT
UV_RUN = uv run --locked --extra dev
APP_BUILD_DIR ?=
GAZEBO_ARGS ?=

.PHONY: setup setup-sim hooks check test build benchmark render-3d tags demo-assistant app-setup app-build app app-test

setup:
	uv sync --locked --extra dev

setup-sim:
	uv sync --locked --extra dev --extra sim

hooks:
	git config --local core.hooksPath .githooks

.PHONY: gazebo-setup gazebo phone-gazebo
gazebo-setup:
	$(UV_RUN) --extra app python scripts/gazebo_session.py setup

gazebo:
	$(UV_RUN) --extra app python scripts/gazebo_session.py run $(GAZEBO_ARGS)

phone-gazebo:
	$(UV_RUN) --extra app python scripts/gazebo_session.py run --tunnel $(GAZEBO_ARGS)

.PHONY: enrollment-setup enrollment-worker gazebo-register phone-gazebo-register
enrollment-setup:
	$(UV_RUN) python scripts/setup_enrollment.py

enrollment-worker:
	PUPPYPI_ENROLLMENT_ENABLED=1 PYTHONPATH=. .venv-tracking/bin/python -m teach_and_find.enrollment_worker

gazebo-register:
	$(UV_RUN) --extra app python scripts/gazebo_session.py run --registration $(GAZEBO_ARGS)

phone-gazebo-register:
	$(UV_RUN) --extra app python scripts/gazebo_session.py run --registration --tunnel $(GAZEBO_ARGS)

check:
	$(UV_RUN) ruff check teach_and_find scripts tests robot_runtime
	$(UV_RUN) python scripts/check_docs.py
	$(UV_RUN) python scripts/check_commit_message.py --history
	git diff --check
	git diff --cached --check

test:
	$(UV_RUN) python -m pytest

build:
	uv build

benchmark:
	$(UV_RUN) python scripts/run_experiments.py

render-3d:
	MUJOCO_GL=egl $(UV_RUN) --extra sim python scripts/render_3d_puppypi_sim.py

tags:
	$(UV_RUN) python scripts/print_apriltags.py

demo-assistant:
	$(UV_RUN) python scripts/demo_assistant.py

app-setup:
	uv sync --locked --extra dev --extra app
	npm --prefix web ci

app-build:
	npm --prefix web run build $(if $(APP_BUILD_DIR),-- --outDir $(abspath $(APP_BUILD_DIR)),)

app:
	$(UV_RUN) --extra app python -m teach_and_find.mobile $(APP_ARGS)

app-test:
	npm --prefix web test

.PHONY: memory-setup memory-worker
memory-setup:
	UV_PROJECT_ENVIRONMENT=.venv-memory uv sync --locked --extra memory
	UV_PROJECT_ENVIRONMENT=.venv-memory uv run --locked --extra memory python scripts/setup_memory_upstream.py

memory-worker:
	PUPPYPI_MEMORY_ENABLED=1 UV_PROJECT_ENVIRONMENT=.venv-memory uv run --locked --extra memory python -m teach_and_find.memory_worker

.PHONY: vision-setup vision-worker
vision-setup:
	$(UV_RUN) python scripts/setup_vision.py

vision-worker:
	PUPPYPI_VISION_ENABLED=1 CUDA_VISIBLE_DEVICES=-1 PYTHONPATH=. .venv-vision/bin/python -m teach_and_find.vision_worker

.PHONY: tracking-setup tracking-worker
tracking-setup:
	$(UV_RUN) python scripts/setup_tracking.py

tracking-worker:
	PUPPYPI_TRACKING_ENABLED=1 PYTHONPATH=. .venv-tracking/bin/python -m teach_and_find.tracking_worker

.PHONY: waypoint-setup waypoint-worker waypoint-doctor
waypoint-setup:
	$(UV_RUN) python scripts/waypoint_model.py setup

waypoint-worker:
	$(UV_RUN) python scripts/waypoint_model.py run

waypoint-doctor:
	$(UV_RUN) python scripts/waypoint_model.py doctor

.PHONY: waypoint-ui waypoint-dashboard phone-waypoint-dashboard
waypoint-ui:
	$(MAKE) app-build APP_BUILD_DIR=runs/waypoint-dashboard/static

waypoint-dashboard: waypoint-ui
	PUPPYPI_WAYPOINT_ENABLED=1 PUPPYPI_APP_STATIC_DIR=$(abspath runs/waypoint-dashboard/static) $(UV_RUN) --extra app python scripts/gazebo_session.py run --data-dir data/gazebo-registration $(GAZEBO_ARGS)

phone-waypoint-dashboard: waypoint-ui
	PUPPYPI_WAYPOINT_ENABLED=1 PUPPYPI_APP_STATIC_DIR=$(abspath runs/waypoint-dashboard/static) $(UV_RUN) --extra app python scripts/gazebo_session.py run --tunnel --data-dir data/gazebo-registration $(GAZEBO_ARGS)

.PHONY: search-setup search-worker
search-setup:
	$(UV_RUN) python scripts/setup_search.py

search-worker:
	PUPPYPI_SEARCH_ENABLED=1 PUPPYPI_VISION_ENABLED=1 CUDA_VISIBLE_DEVICES=-1 PYTHONPATH=. .venv-vision/bin/python -m teach_and_find.search_worker

.PHONY: phone-setup phone phone-ai-setup phone-ai phone-status phone-stop phone-benchmark
phone-setup:
	python3 scripts/phone_session.py setup

phone: phone-setup
	.venv-dev/bin/python scripts/phone_session.py start $(PHONE_ARGS)

phone-ai: phone-setup
	.venv-dev/bin/python scripts/phone_session.py start --ai $(PHONE_ARGS)

phone-ai-setup: phone-setup
	$(UV_RUN) python scripts/setup_search.py
	$(UV_RUN) python scripts/setup_tracking.py

phone-status:
	python3 scripts/phone_session.py status

phone-stop:
	python3 scripts/phone_session.py stop

phone-benchmark: phone-setup
	.venv-dev/bin/python scripts/benchmark_phone.py

# SDK setup accepts Google's Android SDK licenses; review docs/37-android-apk.md.
.PHONY: apk-doctor apk-setup apk apk-release apk-install
apk-doctor:
	python3 scripts/android_app.py doctor

apk-setup:
	python3 scripts/android_app.py setup --accept-licenses

apk:
	python3 scripts/android_app.py build

apk-release:
	python3 scripts/android_app.py build --variant release

apk-install:
	python3 scripts/android_app.py install --serial "$(ANDROID_SERIAL)"
