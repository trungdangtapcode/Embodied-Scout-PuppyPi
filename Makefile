UV_PROJECT_ENVIRONMENT ?= .venv-dev
export UV_PROJECT_ENVIRONMENT
UV_RUN = uv run --locked --extra dev
APP_BUILD_DIR ?=
GAZEBO_ARGS ?=
PI_CONTROL_WINDOW_S ?= 2.5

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

gazebo: app-build
	$(UV_RUN) --extra app python scripts/gazebo_session.py run $(GAZEBO_ARGS)

phone-gazebo: app-build
	$(UV_RUN) --extra app python scripts/gazebo_session.py run --tunnel $(GAZEBO_ARGS)

.PHONY: enrollment-setup enrollment-worker gazebo-register phone-gazebo-register
enrollment-setup:
	$(UV_RUN) python scripts/provisioning/setup_enrollment.py

enrollment-worker:
	PUPPYPI_ENROLLMENT_ENABLED=1 PYTHONPATH=. .venv-tracking/bin/python -m teach_and_find.registration.worker

gazebo-register:
	$(UV_RUN) --extra app python scripts/gazebo_session.py run --registration $(GAZEBO_ARGS)

phone-gazebo-register:
	$(UV_RUN) --extra app python scripts/gazebo_session.py run --registration --tunnel $(GAZEBO_ARGS)

check:
	$(UV_RUN) ruff check teach_and_find scripts tests robot_runtime deployment
	$(UV_RUN) python scripts/check_docs.py
	$(UV_RUN) python -m scripts.experiments.evidence.verify --check-index
	$(UV_RUN) python scripts/check_commit_message.py --history
	git diff --check
	git diff --cached --check

test:
	$(UV_RUN) python -m pytest

build:
	uv build

benchmark:
	$(UV_RUN) python scripts/experiments/heuristic/benchmark.py

render-3d:
	MUJOCO_GL=egl $(UV_RUN) --extra sim python scripts/experiments/heuristic/mujoco_storyboard.py

tags:
	$(UV_RUN) python scripts/print_apriltags.py

demo-assistant:
	$(UV_RUN) python scripts/demo_assistant.py

app-setup:
	uv sync --locked --extra dev --extra app
	npm --prefix web ci

app-build:
	npm --prefix web run build $(if $(APP_BUILD_DIR),-- --outDir $(abspath $(APP_BUILD_DIR)),)

.PHONY: admin-build
admin-build:
	npm --prefix web run build -- --config vite.admin.config.ts

app:
	$(UV_RUN) --extra app python -m teach_and_find.mobile $(APP_ARGS)

app-test:
	npm --prefix web test

.PHONY: pi-deploy pi-status pi-stop pi-forward pi-control-forward pi-ui pi-console pi-tunnel

.PHONY: vendor-sdk-setup vendor-sdk-probe gazebo-vendor-sdk phone-gazebo-vendor-sdk gazebo-kdl-comparison gazebo-field
vendor-sdk-setup:
	$(UV_RUN) --extra app python scripts/vendor_sdk_runtime.py setup

vendor-sdk-probe:
	CUDA_VISIBLE_DEVICES=-1 $(UV_RUN) --extra app python scripts/vendor_sdk_runtime.py probe --profile stand-slow $(SDK_ARGS)

# Use the same manual operator budgets as the kit. SDK timing stays local.
gazebo-vendor-sdk phone-gazebo-vendor-sdk: app-build
	@set -eu; . deployment/scout/physical-cluster.env; \
	CUDA_VISIBLE_DEVICES=-1 $(UV_RUN) --extra app python scripts/gazebo_session.py run --backend hiwonder_sdk_qemu_v1 \
		--control-window-s "$$CONTROL_WINDOW_S" --command-lease-s "$$COMMAND_LEASE_S" \
		--frame-max-age-s "$$FRAME_MAX_AGE_S" $(if $(filter phone-%,$@),--tunnel) $(GAZEBO_ARGS)

FIELD_PROFILE ?= low-fps
FIELD_WORKER ?= --drive-only
gazebo-field:
	@set -eu; mkdir -p runs; root=$$(mktemp -d runs/gazebo-field-XXXXXXXX); \
	$(MAKE) app-build APP_BUILD_DIR="$$root/static"; \
	exec setpriv --pdeathsig TERM tests/acceptance/world_model/run.sh "$$root" "$(FIELD_WORKER)" "$(FIELD_PROFILE)" interactive --serve

gazebo-kdl-comparison:
	CUDA_VISIBLE_DEVICES=-1 $(UV_RUN) --extra app python scripts/gazebo_session.py run --backend custom_kdl_trot_v1 $(GAZEBO_ARGS)

pi-deploy:
	$(UV_RUN) python scripts/pi_relay.py deploy --allow-motion $(PI_ARGS)

pi-status:
	$(UV_RUN) python scripts/pi_relay.py status $(PI_ARGS)

pi-stop:
	$(UV_RUN) python scripts/pi_relay.py stop $(PI_ARGS)

pi-forward:
	$(UV_RUN) python scripts/pi_relay.py forward $(PI_ARGS)

pi-control-forward:
	$(UV_RUN) python scripts/pi_relay.py control-forward $(PI_ARGS)

pi-tunnel:
	$(UV_RUN) python scripts/pi_tunnel.py

pi-ui:
	$(MAKE) app-build APP_BUILD_DIR=runs/pi-control/static

pi-console: pi-ui
	CUDA_VISIBLE_DEVICES=-1 PUPPYPI_MEMORY_ENABLED=0 PUPPYPI_VISION_ENABLED=0 PUPPYPI_TRACKING_ENABLED=0 PUPPYPI_ENROLLMENT_ENABLED=0 PUPPYPI_SEARCH_ENABLED=0 PUPPYPI_WAYPOINT_ENABLED=0 PUPPYPI_APP_STATIC_DIR=$(abspath runs/pi-control/static) $(UV_RUN) --extra app python -m teach_and_find.mobile --robot relay --relay-host 127.0.0.1 --relay-port 18769 --relay-command-port 18771 --port 18082 --allow-motion --prepare-relay --manual-speed-cm-s 2 --manual-yaw-rad-s 0.1 --manual-pitch-deg 0 --control-window-s $(PI_CONTROL_WINDOW_S) --frame-max-age-s $(PI_CONTROL_WINDOW_S) --data-dir data/physical-pi $(PI_CONSOLE_ARGS)

.PHONY: memory-setup memory-worker
memory-setup:
	UV_PROJECT_ENVIRONMENT=.venv-memory uv sync --locked --extra memory
	UV_PROJECT_ENVIRONMENT=.venv-memory uv run --locked --extra memory python scripts/provisioning/setup_memory_upstream.py

memory-worker:
	PUPPYPI_MEMORY_ENABLED=1 UV_PROJECT_ENVIRONMENT=.venv-memory uv run --locked --extra memory python -m teach_and_find.inference.recorded_memory.worker

.PHONY: vision-setup vision-worker
vision-setup:
	$(UV_RUN) python scripts/provisioning/setup_vision.py

vision-worker:
	PUPPYPI_VISION_ENABLED=1 CUDA_VISIBLE_DEVICES=-1 PYTHONPATH=. .venv-vision/bin/python -m teach_and_find.inference.vision.worker

.PHONY: tracking-setup tracking-worker
tracking-setup:
	$(UV_RUN) python scripts/provisioning/setup_tracking.py

tracking-worker:
	PUPPYPI_TRACKING_ENABLED=1 PYTHONPATH=. .venv-tracking/bin/python -m teach_and_find.tracking.worker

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
	$(UV_RUN) python scripts/provisioning/setup_search.py

search-worker:
	PUPPYPI_SEARCH_ENABLED=1 PUPPYPI_VISION_ENABLED=1 CUDA_VISIBLE_DEVICES=-1 PYTHONPATH=. .venv-vision/bin/python -m teach_and_find.search.worker

.PHONY: phone-setup phone phone-ai-setup phone-ai phone-status phone-stop phone-benchmark
phone-setup:
	python3 scripts/phone_session.py setup

phone: phone-setup
	.venv-dev/bin/python scripts/phone_session.py start $(PHONE_ARGS)

phone-ai: phone-setup
	.venv-dev/bin/python scripts/phone_session.py start --ai $(PHONE_ARGS)

phone-ai-setup: phone-setup
	$(UV_RUN) python scripts/provisioning/setup_search.py
	$(UV_RUN) python scripts/provisioning/setup_tracking.py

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

.PHONY: calibration-setup calibration-measure calibration-fit
calibration-setup:
	uv sync --locked --extra dev --extra app --extra calibration

calibration-measure:
	$(UV_RUN) --extra calibration python scripts/calibrate_simulation.py measure $(CALIBRATION_ARGS)

calibration-fit:
	$(UV_RUN) --extra calibration python scripts/calibrate_simulation.py fit --runner scripts/run_calibration_gazebo.py $(CALIBRATION_ARGS)
