package dev.videoplayground.pvpbots.obs;

import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class VisibilityTest {
    @Test void ahead_is_in_fov()            { assertTrue (Visibility.inFov(0, 0, 0, 0, 5)); }      // yaw 0 looks +z
    @Test void behind_is_not()              { assertFalse(Visibility.inFov(0, 0, 0, 0, -5)); }
    @Test void horizontal_edge()            { assertTrue (Visibility.inFov(0, 0, Math.tan(Math.toRadians(50)) * 5, 0, 5));
                                              assertFalse(Visibility.inFov(0, 0, Math.tan(Math.toRadians(53)) * 5, 0, 5)); }
    @Test void vertical_edge()              { assertTrue (Visibility.inFov(0, 0, 0, Math.tan(Math.toRadians(34)) * 5, 5));
                                              assertFalse(Visibility.inFov(0, 0, 0, Math.tan(Math.toRadians(36)) * 5, 5)); }
    @Test void pitch_follows_look()         { assertTrue (Visibility.inFov(0, -60, 0, 5, 1)); }   // looking up sees above
}
