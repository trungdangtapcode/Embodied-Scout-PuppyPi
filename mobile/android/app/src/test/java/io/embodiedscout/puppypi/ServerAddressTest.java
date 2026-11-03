package io.embodiedscout.puppypi;

import static org.junit.Assert.*;

import org.junit.Test;

public class ServerAddressTest {

  @Test
  public void normalizesRootAndPorts() {
    assertEquals(
      "https://demo.trycloudflare.com",
      ServerAddress.parse(" HTTPS://DEMO.trycloudflare.com:443/ ")
    );
    assertEquals("http://192.168.1.20:18081", ServerAddress.parse("http://192.168.1.20:18081/"));
    assertEquals("http://10.0.2.2:18766", ServerAddress.parse("http://10.0.2.2:18766"));
  }

  @Test
  public void rejectsAmbiguousOrUnsafeAddresses() {
    for (String input : new String[] {
      "",
      "file:///etc/passwd",
      "javascript:alert(1)",
      "http://example.com",
      "https://user:secret@example.com",
      "https://example.com/path",
      "https://example.com/?token=secret",
      "https://example.com/#x",
      "http://192.168.1.999",
      "http://192.168.01.1",
      "https://example.com:70000",
    }) {
      try {
        ServerAddress.parse(input);
        fail("Accepted " + input);
      } catch (IllegalArgumentException expected) {}
    }
  }

  @Test
  public void originIncludesProtocolAndPort() {
    assertTrue(
      ServerAddress.sameOrigin("https://example.com/api/frame.jpg?a=1", "https://example.com")
    );
    assertFalse(ServerAddress.sameOrigin("https://example.com.evil/api", "https://example.com"));
    assertFalse(ServerAddress.sameOrigin("https://example.com:8443/api", "https://example.com"));
    assertFalse(ServerAddress.sameOrigin("http://example.com/api", "https://example.com"));
    assertFalse(
      ServerAddress.sameOrigin("https://attacker@example.com/api", "https://example.com")
    );
  }
}
