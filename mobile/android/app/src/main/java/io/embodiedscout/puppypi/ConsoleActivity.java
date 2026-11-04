package io.embodiedscout.puppypi;

import android.Manifest;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.net.Uri;
import android.net.http.SslError;
import android.os.Bundle;
import android.webkit.*;
import android.widget.FrameLayout;
import androidx.activity.OnBackPressedCallback;
import androidx.appcompat.app.AppCompatActivity;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowInsetsCompat;
import java.io.ByteArrayInputStream;

/** Same-origin remote UI, without a Capacitor bridge or permissive CORS changes. */
public class ConsoleActivity extends AppCompatActivity {

  private WebView web;
  private DocumentExport exports;
  private ConsoleNavigation navigation;
  private String origin;
  private ValueCallback<Uri[]> fileResult;
  private PermissionRequest cameraRequest;
  private boolean suspended, dialogVisible, ready;
  private static final int FILE_PICK = 31,
    CAMERA = 32;

  @Override
  public void onCreate(Bundle state) {
    super.onCreate(state);
    try {
      origin = ServerAddress.parse(getIntent().getStringExtra("origin"));
    } catch (Exception error) {
      finish();
      return;
    }
    FrameLayout root = new FrameLayout(this);
    root.setBackgroundColor(Color.rgb(25, 28, 30));
    ViewCompat.setOnApplyWindowInsetsListener(root, (view, insets) -> {
      androidx.core.graphics.Insets bars = insets.getInsets(
        WindowInsetsCompat.Type.systemBars() | WindowInsetsCompat.Type.displayCutout()
      );
      view.setPadding(bars.left, bars.top, bars.right, bars.bottom);
      return insets;
    });
    web = new WebView(this);
    root.addView(web, new FrameLayout.LayoutParams(-1, -1));
    setContentView(root);
    WebView.setWebContentsDebuggingEnabled(BuildConfig.DEBUG);
    WebSettings settings = web.getSettings();
    settings.setJavaScriptEnabled(true);
    settings.setDomStorageEnabled(true);
    settings.setAllowFileAccess(false);
    settings.setAllowContentAccess(true);
    settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
    settings.setCacheMode(WebSettings.LOAD_NO_CACHE);
    settings.setMediaPlaybackRequiresUserGesture(true);
    CookieManager.getInstance().setAcceptThirdPartyCookies(web, false);
    web.setWebViewClient(
      new WebViewClient() {
        @Override
        public void onPageStarted(WebView view, String url, android.graphics.Bitmap icon) {
          if (navigation != null) navigation.reset();
        }

        @Override
        public void onPageFinished(WebView view, String url) {
          if (navigation != null && ServerAddress.sameOrigin(url, origin)) navigation.challenge();
        }

        @Override
        public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest request) {
          String url = request.getUrl().toString();
          if (ServerAddress.sameOrigin(url, origin)) return false;
          if (
            request.hasGesture() &&
            request.isForMainFrame() &&
            "https".equals(request.getUrl().getScheme())
          ) {
            blur();
            startActivity(new Intent(Intent.ACTION_VIEW, request.getUrl()));
          } else if (request.isForMainFrame()) problem(
            "Navigation left the selected server. Return to Connection and enter its final URL."
          );
          return true;
        }

        @Override
        public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest request) {
          String scheme = request.getUrl().getScheme();
          if (
            ("http".equals(scheme) || "https".equals(scheme)) &&
            !ServerAddress.sameOrigin(request.getUrl().toString(), origin)
          ) return new WebResourceResponse(
            "text/plain",
            "UTF-8",
            403,
            "Origin blocked",
            null,
            new ByteArrayInputStream(new byte[0])
          );
          return null;
        }

        @Override
        public void onReceivedSslError(WebView v, SslErrorHandler handler, SslError error) {
          handler.cancel();
          problem("The server certificate could not be verified. Connection was blocked.");
        }

        @Override
        public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
          if (r.isForMainFrame() && !suspended) problem(
            "Server unavailable. Check that your host and tunnel are running, then retry."
          );
        }

        @Override
        public void onReceivedHttpError(
          WebView v,
          WebResourceRequest r,
          WebResourceResponse response
        ) {
          if (r.isForMainFrame()) problem(
            "The server returned HTTP " +
              response.getStatusCode() +
              ". Check its address and availability."
          );
        }
      }
    );
    web.setWebChromeClient(
      new WebChromeClient() {
        @Override
        public boolean onShowFileChooser(
          WebView v,
          ValueCallback<Uri[]> result,
          FileChooserParams params
        ) {
          if (fileResult != null) fileResult.onReceiveValue(null);
          blur();
          fileResult = result;
          try {
            startActivityForResult(params.createIntent(), FILE_PICK);
          } catch (Exception error) {
            fileResult = null;
            result.onReceiveValue(null);
            problem("No file picker is available on this device.");
          }
          return true;
        }

        @Override
        public void onPermissionRequest(PermissionRequest request) {
          runOnUiThread(() -> {
            if (
              !ServerAddress.sameOrigin(request.getOrigin().toString(), origin) ||
              !origin.startsWith("https://") ||
              cameraRequest != null
            ) {
              request.deny();
              return;
            }
            for (String resource : request.getResources())
              if (!PermissionRequest.RESOURCE_VIDEO_CAPTURE.equals(resource)) {
                request.deny();
                return;
              }
            blur();
            if (
              checkSelfPermission(Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED
            ) request.grant(new String[] { PermissionRequest.RESOURCE_VIDEO_CAPTURE });
            else {
              cameraRequest = request;
              requestPermissions(new String[] { Manifest.permission.CAMERA }, CAMERA);
            }
          });
        }

        @Override
        public void onPermissionRequestCanceled(PermissionRequest request) {
          if (cameraRequest == request) cameraRequest = null;
        }
      }
    );
    try {
      exports = new DocumentExport(this, web, origin);
      navigation = new ConsoleNavigation(
        web,
        origin,
        () -> {
          blur();
          finish();
        },
        this::problem
      );
    } catch (IllegalStateException error) {
      // Do not let Retry load a console without its required export adapter.
      new AlertDialog.Builder(this)
        .setTitle("Android System WebView")
        .setMessage(error.getMessage())
        .setPositiveButton("Servers", (dialog, which) -> finish())
        .setOnCancelListener(dialog -> finish())
        .show();
      return;
    }
    web.setDownloadListener((url, agent, disposition, mime, size) -> {
      blur();
      problem(
        "This download bypassed the supported export flow. Update the host console and try again; this file was not saved."
      );
    });
    getOnBackPressedDispatcher().addCallback(
      this,
      new OnBackPressedCallback(true) {
        @Override
        public void handleOnBackPressed() {
          blur();
          WindowInsetsCompat insets = ViewCompat.getRootWindowInsets(web);
          if (insets != null && insets.isVisible(WindowInsetsCompat.Type.ime())) {
            new androidx.core.view.WindowInsetsControllerCompat(getWindow(), web).hide(
              WindowInsetsCompat.Type.ime()
            );
            return;
          }
          if (navigation != null) navigation.back();
          else problem("Console navigation is unavailable. Return to Servers and retry.");
        }
      }
    );
    ready = true;
    web.loadUrl(origin + "/");
  }

  private void blur() {
    if (web != null) web.evaluateJavascript("window.dispatchEvent(new Event('blur'));", null);
  }

  private void problem(String message) {
    if (isFinishing() || dialogVisible) return;
    dialogVisible = true;
    new AlertDialog.Builder(this)
      .setTitle("Connection")
      .setMessage(message)
      .setPositiveButton("Servers", (d, w) -> finish())
      .setNegativeButton("Retry", (d, w) -> {
        suspended = false;
        web.loadUrl(origin + "/");
      })
      .setOnDismissListener(d -> dialogVisible = false)
      .show();
  }

  @Override
  public void onPause() {
    blur();
    // Destroy the control page on ordinary background/lock. No old timers
    // or motion authority are restored. Native picker/permission dialogs
    // preserve their pending DOM request; the web blur handler disarms it.
    if (web != null) {
      if (fileResult == null && cameraRequest == null && (exports == null || !exports.pending())) {
        suspended = true;
        web.stopLoading();
        web.loadUrl("about:blank");
      }
      web.onPause();
    }
    super.onPause();
  }

  @Override
  public void onResume() {
    super.onResume();
    if (web != null) {
      web.onResume();
      if (!ready) return;
      if (suspended) {
        suspended = false;
        web.loadUrl(origin + "/");
      } else blur();
    }
  }

  @Override
  protected void onActivityResult(int request, int result, Intent data) {
    super.onActivityResult(request, result, data);
    if (request == FILE_PICK && fileResult != null) {
      ValueCallback<Uri[]> callback = fileResult;
      fileResult = null;
      callback.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(result, data));
      blur();
    }
  }

  @Override
  public void onRequestPermissionsResult(int request, String[] permissions, int[] results) {
    super.onRequestPermissionsResult(request, permissions, results);
    if (request == CAMERA && cameraRequest != null) {
      PermissionRequest callback = cameraRequest;
      cameraRequest = null;
      if (results.length > 0 && results[0] == PackageManager.PERMISSION_GRANTED) callback.grant(
        new String[] { PermissionRequest.RESOURCE_VIDEO_CAPTURE }
      );
      else callback.deny();
      blur();
    }
  }

  @Override
  public void onDestroy() {
    if (fileResult != null) {
      fileResult.onReceiveValue(null);
      fileResult = null;
    }
    if (cameraRequest != null) {
      cameraRequest.deny();
      cameraRequest = null;
    }
    if (navigation != null) navigation.close();
    if (exports != null) exports.close();
    if (web != null) {
      web.stopLoading();
      web.loadUrl("about:blank");
      web.destroy();
      web = null;
    }
    super.onDestroy();
  }
}
