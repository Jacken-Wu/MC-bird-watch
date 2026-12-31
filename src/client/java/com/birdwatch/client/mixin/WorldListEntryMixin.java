package com.birdwatch.client.mixin;

import com.birdwatch.client.photo.WorldAlbumCleanup;
import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import net.minecraft.client.gui.screens.worldselection.WorldSelectionList;
import net.minecraft.network.chat.Component;
import net.minecraft.world.level.storage.LevelStorageSource;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.ModifyArg;

/** 只处理单人世界列表中已确认的删除。doDeleteWorld 自己会捕获删除失败的异常。 */
@Mixin(WorldSelectionList.WorldListEntry.class)
public abstract class WorldListEntryMixin {
	@ModifyArg(method = "deleteWorld", index = 2, at = @At(value = "INVOKE",
		target = "Lnet/minecraft/client/gui/screens/ConfirmScreen;<init>(Lit/unimi/dsi/fastutil/booleans/BooleanConsumer;"
			+ "Lnet/minecraft/network/chat/Component;Lnet/minecraft/network/chat/Component;"
			+ "Lnet/minecraft/network/chat/Component;Lnet/minecraft/network/chat/Component;)V"))
	private Component birdwatch$albumWarning(Component warning) {
		return warning.copy().append("\n").append(Component.translatable("screen.birdwatch.delete_album_warning"));
	}

	@WrapOperation(method = "doDeleteWorld", at = @At(value = "INVOKE",
		target = "Lnet/minecraft/world/level/storage/LevelStorageSource$LevelStorageAccess;deleteLevel()V"))
	private void birdwatch$deleteWithAlbum(LevelStorageSource.LevelStorageAccess access, Operation<Void> original) {
		var save = access.getLevelDirectory().path();
		var album = WorldAlbumCleanup.capture(save);
		original.call(access);
		WorldAlbumCleanup.afterDelete(save, album);
	}
}
