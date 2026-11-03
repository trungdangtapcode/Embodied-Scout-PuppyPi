package io.embodiedscout.puppypi;

import java.net.URI;
import java.util.Locale;

/** Root origins only. HTTP is an explicit private-LAN operating mode. */
public final class ServerAddress {

  private ServerAddress() {}

  public static String parse(String input) {
    try {
      URI uri = new URI(input.trim());
      String scheme = uri.getScheme(),
        host = uri.getHost();
      if (
        scheme == null ||
        host == null ||
        uri.getRawUserInfo() != null ||
        uri.getRawQuery() != null ||
        uri.getRawFragment() != null ||
        !(uri.getPath().isEmpty() || uri.getPath().equals("/"))
      ) throw new IllegalArgumentException();
      scheme = scheme.toLowerCase(Locale.ROOT);
      host = host.toLowerCase(Locale.ROOT);
      if (
        !scheme.equals("https") && !(scheme.equals("http") && privateHost(host))
      ) throw new IllegalArgumentException();
      int port = uri.getPort();
      if (port == 0 || port > 65535 || port < -1) throw new IllegalArgumentException();
      if ((scheme.equals("https") && port == 443) || (scheme.equals("http") && port == 80)) port =
        -1;
      return new URI(scheme, null, host, port, null, null, null).toString();
    } catch (Exception error) {
      throw new IllegalArgumentException(
        "Enter a root HTTPS URL, or HTTP with a private LAN IP. Do not include credentials, a path, query or fragment."
      );
    }
  }

  private static boolean privateHost(String host) {
    if (host.equals("localhost") || host.equals("[::1]")) return true;
    String[] p = host.split("\\.");
    if (p.length != 4) return false;
    try {
      int[] n = new int[4];
      for (int i = 0; i < 4; i++) {
        n[i] = Integer.parseInt(p[i]);
        if (n[i] < 0 || n[i] > 255 || !Integer.toString(n[i]).equals(p[i])) return false;
      }
      return (
        n[0] == 10 ||
        n[0] == 127 ||
        (n[0] == 192 && n[1] == 168) ||
        (n[0] == 172 && n[1] >= 16 && n[1] <= 31)
      );
    } catch (NumberFormatException error) {
      return false;
    }
  }

  public static boolean sameOrigin(String url, String origin) {
    try {
      URI u = new URI(url);
      return (
        parse(
          new URI(u.getScheme(), null, u.getHost(), u.getPort(), null, null, null).toString()
        ).equals(origin) &&
        u.getRawUserInfo() == null
      );
    } catch (Exception error) {
      return false;
    }
  }
}
