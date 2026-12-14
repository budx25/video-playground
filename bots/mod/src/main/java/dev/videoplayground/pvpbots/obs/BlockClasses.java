package dev.videoplayground.pvpbots.obs;

import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.tags.BlockTags;
import net.minecraft.tags.FluidTags;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.material.FluidState;

/** Voxel classes: what a cell means for movement. Solid is anything with a collision shape (slabs, fences too). */
public final class BlockClasses {
    public static final List<String> NAMES = List.of("air", "solid", "rail", "cobweb", "water", "lava", "other");
    public static final int AIR = 0, SOLID = 1, RAIL = 2, COBWEB = 3, WATER = 4, LAVA = 5, OTHER = 6;

    private BlockClasses() {}

    /** Unloaded cells read as air: reading them would load or generate the chunk. */
    public static int at(Level level, BlockPos pos) {
        if (!level.isLoaded(pos)) return AIR;
        BlockState state = level.getBlockState(pos);
        if (state.isAir()) return AIR;
        if (state.is(BlockTags.RAILS)) return RAIL;
        if (state.is(Blocks.COBWEB)) return COBWEB;
        if (!state.getCollisionShape(level, pos).isEmpty()) return SOLID;
        FluidState fluid = state.getFluidState();
        if (fluid.is(FluidTags.WATER)) return WATER;
        if (fluid.is(FluidTags.LAVA)) return LAVA;
        return OTHER;
    }
}
