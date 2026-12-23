package com.birdwatch.client.mixin;

import com.birdwatch.client.CameraSession;
import net.minecraft.client.MouseHandler;
import net.minecraft.client.input.MouseButtonInfo;
import org.lwjgl.glfw.GLFW;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(MouseHandler.class)
public abstract class MouseHandlerMixin {
	// 只接管新的按下事件。关闭镜头槽时仍按住的鼠标不会触发，短点击也不会被 tick 轮询漏掉。
	@Inject(method = "onButton", at = @At("HEAD"), cancellable = true)
	private void birdwatch$cameraClick(long window, MouseButtonInfo info, int action, CallbackInfo ci) {
		CameraSession session = CameraSession.get();
		if (action == GLFW.GLFW_PRESS && session != null
				&& window == net.minecraft.client.Minecraft.getInstance().getWindow().handle()
				&& session.handleCameraClick(info.button())) {
			ci.cancel();
		}
	}
}
