package io.embodiedscout.puppypi;

/** Page-scoped single-flight Back acknowledgement; no motion state or timers. */
final class NavigationGate {

  static final long DEADLINE_MS = 750;
  String generation = "";
  private boolean ready;
  private long sequence, pending, deadline;

  void reset(String value) {
    generation = value;
    ready = false;
    pending = 0;
  }

  boolean ready(String value) {
    if (!generation.equals(value)) return false;
    ready = true;
    return true;
  }

  long begin(long now) {
    if (!ready || pending != 0) return 0;
    pending = ++sequence;
    deadline = now + DEADLINE_MS;
    return pending;
  }

  boolean waiting() {
    return pending != 0;
  }

  boolean reply(String page, long id, long now) {
    if (!generation.equals(page) || id == 0 || id != pending || now > deadline) return false;
    pending = 0;
    return true;
  }

  boolean expire(long now) {
    if (pending == 0 || now < deadline) return false;
    pending = 0;
    return true;
  }
}
