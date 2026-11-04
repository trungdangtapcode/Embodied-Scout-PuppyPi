package io.embodiedscout.puppypi;

import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.webkit.WebView;
import androidx.webkit.WebViewCompat;
import java.nio.charset.StandardCharsets;
import java.util.Collections;
import java.util.UUID;
import java.util.function.Consumer;
import org.json.JSONObject;

/** Small exact-origin protocol, independent of the packaged Capacitor launcher. */
final class ConsoleNavigation {

  private final NavigationGate gate = new NavigationGate();
  private final Handler handler = new Handler(Looper.getMainLooper());
  private final WebView web;
  private final Runnable exit;
  private final Consumer<String> failure;
  private boolean closed;
  private final Runnable timeout;

  ConsoleNavigation(WebView view, String origin, Runnable exit, Consumer<String> failure) {
    this.web = view;
    this.exit = exit;
    this.failure = failure;
    this.timeout = () -> {
      if (!closed && gate.expire(SystemClock.elapsedRealtime())) failure.accept(
        "Navigation did not respond. Controls remain stopped. Retry or return to Servers."
      );
    };
    reset();
    WebViewCompat.addWebMessageListener(
      web,
      "ScoutNavigation",
      Collections.singleton(origin),
      (v, message, source, mainFrame, response) -> {
        if (closed || !mainFrame || !ServerAddress.sameOrigin(source.toString(), origin)) return;
        try {
          String raw = message.getData();
          if (raw == null || raw.length() > 8192 || raw.getBytes(StandardCharsets.UTF_8).length > 8192) throw new IllegalArgumentException(
            "Navigation message exceeds its limit."
          );
          JSONObject value = new JSONObject(raw);
          if (value.getInt("version") != 1) throw new IllegalArgumentException(
            "Unsupported console navigation version."
          );
          String type = value.getString("type");
          if ("hello".equals(type)) challenge();
          else if ("ready".equals(type)) gate.ready(value.getString("generation"));
          else if ("back_result".equals(type)) {
            String action = value.getString("action");
            if (
              !"handled".equals(action) && !"exit".equals(action)
            ) throw new IllegalArgumentException("Invalid navigation action.");
            if (
              gate.reply(
                value.getString("generation"),
                value.getLong("id"),
                SystemClock.elapsedRealtime()
              )
            ) {
              handler.removeCallbacks(timeout);
              if ("exit".equals(action)) exit.run();
            }
          } else throw new IllegalArgumentException("Unsupported navigation message.");
        } catch (Exception error) {
          failure.accept("Console navigation failed: " + error.getMessage());
        }
      }
    );
  }

  void reset() {
    handler.removeCallbacks(timeout);
    gate.reset(UUID.randomUUID().toString());
  }

  void challenge() {
    if (!closed) dispatch(
      "scout-native-ready",
      "{\"generation\":" + JSONObject.quote(gate.generation) + "}"
    );
  }

  void back() {
    if (closed || gate.waiting()) return;
    long id = gate.begin(SystemClock.elapsedRealtime());
    if (id == 0) {
      failure.accept(
        "This console has not enabled app navigation. Update or retry the host UI. Controls remain stopped."
      );
      return;
    }
    dispatch(
      "scout-native-back",
      "{\"generation\":" + JSONObject.quote(gate.generation) + ",\"id\":" + id + "}"
    );
    handler.postDelayed(timeout, NavigationGate.DEADLINE_MS);
  }

  private void dispatch(String event, String detail) {
    web.evaluateJavascript(
      "window.dispatchEvent(new CustomEvent(" +
        JSONObject.quote(event) +
        ",{detail:" +
        detail +
        "}));",
      null
    );
  }

  void close() {
    closed = true;
    handler.removeCallbacks(timeout);
    WebViewCompat.removeWebMessageListener(web, "ScoutNavigation");
  }
}
