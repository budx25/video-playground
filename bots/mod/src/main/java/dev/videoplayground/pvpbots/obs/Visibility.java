package dev.videoplayground.pvpbots.obs;

import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;

/** What a player in the viewer's place could see: the default 70° vertical FOV at 16:9, blocked by solid blocks. */
public final class Visibility {
    private static final double TAN_H = Math.tan(Math.toRadians(51.2)), TAN_V = Math.tan(Math.toRadians(35));
    private static final double FEET_LIFT = 0.1; // so the floor the target stands on doesn't block the ray
    private static final double MAX_RANGE = 128; // past any client's render distance; also keeps rays short

    private Visibility() {}

    /** Whether (dx, dy, dz) from the eye lies inside the view frustum. Minecraft: yaw 0 looks +z, yaw 90 looks -x, pitch > 0 looks down. */
    public static boolean inFov(float yawDeg, float pitchDeg, double dx, double dy, double dz) {
        double yaw = Math.toRadians(yawDeg), pitch = Math.toRadians(pitchDeg);
        double ahead = -Math.sin(yaw) * dx + Math.cos(yaw) * dz; // horizontal, along the look
        double right = -Math.cos(yaw) * dx - Math.sin(yaw) * dz;
        double depth = ahead * Math.cos(pitch) - dy * Math.sin(pitch);
        double up = ahead * Math.sin(pitch) + dy * Math.cos(pitch);
        return depth > 0 && Math.abs(right) <= depth * TAN_H && Math.abs(up) <= depth * TAN_V;
    }

    public static boolean canSee(ServerPlayer viewer, Entity target) {
        // clip() loads or generates every chunk the ray crosses; never cast toward far or unloaded targets.
        if (viewer.distanceToSqr(target) > MAX_RANGE * MAX_RANGE || !viewer.level().isLoaded(target.blockPosition())) return false;
        Vec3 eye = viewer.getEyePosition();
        Vec3 feet = target.position();
        return sees(viewer, eye, target.getEyePosition()) || sees(viewer, eye, new Vec3(feet.x, feet.y + FEET_LIFT, feet.z));
    }

    private static boolean sees(ServerPlayer viewer, Vec3 eye, Vec3 point) {
        return inFov(viewer.getYRot(), viewer.getXRot(), point.x - eye.x, point.y - eye.y, point.z - eye.z)
            && viewer.level().clip(new ClipContext(eye, point, ClipContext.Block.COLLIDER, ClipContext.Fluid.NONE, viewer))
                .getType() == HitResult.Type.MISS;
    }
}
