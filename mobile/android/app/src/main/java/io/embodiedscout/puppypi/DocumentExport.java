package io.embodiedscout.puppypi;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.util.Base64;
import android.webkit.WebView;
import android.widget.Toast;
import androidx.activity.result.ActivityResultLauncher;
import androidx.activity.result.contract.ActivityResultContracts;
import androidx.appcompat.app.AppCompatActivity;
import androidx.webkit.JavaScriptReplyProxy;
import androidx.webkit.WebViewCompat;
import androidx.webkit.WebViewFeature;
import java.io.OutputStream;
import java.util.Collections;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.json.JSONObject;

/** One bounded export, exact-origin/main-frame messages, user-selected destination. */
final class DocumentExport {

  private static final int MAX_BYTES = 16 * 1024 * 1024;
  private final AppCompatActivity activity;
  private final ActivityResultLauncher<Intent> picker;
  private final ExecutorService writer = Executors.newSingleThreadExecutor();
  private byte[] data;
  private JavaScriptReplyProxy reply;
  private boolean closed;

  DocumentExport(AppCompatActivity activity, WebView web, String origin) {
    this.activity = activity;
    picker = activity.registerForActivityResult(
      new ActivityResultContracts.StartActivityForResult(),
      result -> {
        Uri destination = result.getData() == null ? null : result.getData().getData();
        if (result.getResultCode() != Activity.RESULT_OK || destination == null) {
          finish(null);
          return;
        }
        byte[] payload = data;
        writer.execute(() -> {
          String error = null;
          try (
            OutputStream stream = activity.getContentResolver().openOutputStream(destination, "wt")
          ) {
            if (stream == null || payload == null) throw new IllegalStateException(
              "No export destination or payload."
            );
            stream.write(payload);
          } catch (Exception failure) {
            error = "Could not save export: " + failure.getMessage();
          }
          String message = error;
          activity.runOnUiThread(() -> {
            if (closed) return;
            if (message == null) Toast.makeText(
              activity,
              "Export saved",
              Toast.LENGTH_SHORT
            ).show();
            finish(message);
          });
        });
      }
    );
    if (
      !WebViewFeature.isFeatureSupported(WebViewFeature.WEB_MESSAGE_LISTENER)
    ) throw new IllegalStateException("Update Android System WebView to support file exports.");
    WebViewCompat.addWebMessageListener(
      web,
      "ScoutExport",
      Collections.singleton(origin),
      (view, message, sourceOrigin, mainFrame, response) -> {
        if (!mainFrame || !ServerAddress.sameOrigin(sourceOrigin.toString(), origin)) return;
        if (reply != null) {
          respond(response, "Finish the current export first.");
          return;
        }
        try {
          String raw = message.getData();
          if (
            raw == null || raw.length() > (MAX_BYTES * 4) / 3 + 4096
          ) throw new IllegalArgumentException("Export exceeds the 16 MiB limit.");
          JSONObject input = new JSONObject(raw);
          byte[] decoded = Base64.decode(input.getString("data"), Base64.NO_WRAP);
          if (decoded.length > MAX_BYTES) throw new IllegalArgumentException(
            "Export exceeds the 16 MiB limit."
          );
          String name = input.getString("name").replaceAll("[^A-Za-z0-9._-]", "_");
          if (name.isEmpty() || name.length() > 180) throw new IllegalArgumentException(
            "Invalid export file name."
          );
          String mime = input.optString("mime", "application/octet-stream");
          if (!mime.matches("[A-Za-z0-9.+-]+/[A-Za-z0-9.+-]+")) mime = "application/octet-stream";
          data = decoded;
          reply = response;
          view.evaluateJavascript("window.dispatchEvent(new Event('blur'));", null);
          picker.launch(
            new Intent(Intent.ACTION_CREATE_DOCUMENT)
              .addCategory(Intent.CATEGORY_OPENABLE)
              .setType(mime)
              .putExtra(Intent.EXTRA_TITLE, name)
          );
        } catch (Exception error) {
          if (reply == null) respond(response, error.getMessage());
          else finish(error.getMessage());
        }
      }
    );
  }

  boolean pending() {
    return reply != null;
  }

  private static void respond(JavaScriptReplyProxy reply, String error) {
    try {
      reply.postMessage(error == null ? "{}" : new JSONObject().put("error", error).toString());
    } catch (Exception ignored) {
      /* A closed page cannot receive the result; never replay it. */
    }
  }

  private void finish(String error) {
    JavaScriptReplyProxy response = reply;
    reply = null;
    data = null;
    if (response != null) respond(response, error);
  }

  void close() {
    closed = true;
    finish("The console closed before export completed.");
    writer.shutdownNow();
  }
}
