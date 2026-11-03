package io.embodiedscout.puppypi;

import android.content.Context;
import android.content.Intent;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

/** Available only to the packaged Connection screen, never to the remote console. */
@CapacitorPlugin(name = "ScoutHost")
public class ScoutHostPlugin extends Plugin {

  @PluginMethod
  public void saved(PluginCall call) {
    JSObject result = new JSObject();
    result.put(
      "url",
      getContext()
        .getSharedPreferences("scout_connection", Context.MODE_PRIVATE)
        .getString("server", "")
    );
    call.resolve(result);
  }

  @PluginMethod
  public void connect(PluginCall call) {
    try {
      String origin = ServerAddress.parse(call.getString("url", ""));
      getContext()
        .getSharedPreferences("scout_connection", Context.MODE_PRIVATE)
        .edit()
        .putString("server", origin)
        .apply();
      getActivity().runOnUiThread(() -> {
        getActivity().startActivity(
          new Intent(getActivity(), ConsoleActivity.class).putExtra("origin", origin)
        );
        call.resolve();
      });
    } catch (IllegalArgumentException error) {
      call.reject(error.getMessage());
    }
  }
}
