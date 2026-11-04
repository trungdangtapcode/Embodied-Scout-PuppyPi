"""Bound a genuine ROS startup RPC without putting it on a motion thread."""

import threading


def startup_call(name, action, timeout):
    finished = threading.Event()
    result = []

    def invoke():
        try:
            result.append((True, action()))
        except Exception as error:
            result.append((False, error))
        finally:
            finished.set()

    thread = threading.Thread(target=invoke, name="startup-" + name, daemon=True)
    thread.start()
    if not finished.wait(timeout):
        # The caller fails startup and exits the bridge process. Never issue a
        # replacement RPC or publish a ready relay over a stuck native call.
        raise RuntimeError("SIMULATION_STARTUP_RPC_TIMEOUT: " + name)
    success, value = result[0]
    if not success:
        raise RuntimeError("SIMULATION_STARTUP_RPC_FAILED: " + name) from value
    return value
