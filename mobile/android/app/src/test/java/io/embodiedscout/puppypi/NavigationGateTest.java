package io.embodiedscout.puppypi;

import static org.junit.Assert.*;

import org.junit.Test;

public class NavigationGateTest {

  @Test
  public void stalePageAndRepliesNeverExitANewPage() {
    NavigationGate g = new NavigationGate();
    g.reset("first");
    assertEquals(0, g.begin(0));
    assertFalse(g.ready("other"));
    assertTrue(g.ready("first"));
    long old = g.begin(10);
    assertTrue(old > 0);
    assertEquals(0, g.begin(20));
    assertFalse(g.reply("other", old, 25));
    g.reset("second");
    assertTrue(g.ready("second"));
    long current = g.begin(30);
    assertFalse(g.reply("first", old, 40));
    assertFalse(g.reply("second", old, 40));
    assertTrue(g.reply("second", current, 40));
    assertFalse(g.waiting());
  }

  @Test
  public void deadlineIsExplicitAndLateRepliesCannotApply() {
    NavigationGate g = new NavigationGate();
    g.reset("page");
    g.ready("page");
    long id = g.begin(100);
    assertFalse(g.expire(849));
    assertTrue(g.expire(850));
    assertFalse(g.reply("page", id, 851));
    long fresh = g.begin(900);
    assertTrue(g.reply("page", fresh, 1000));
    assertFalse(g.expire(2000));
  }
}
