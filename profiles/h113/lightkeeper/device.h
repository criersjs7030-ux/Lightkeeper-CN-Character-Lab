#pragma once
#include "owner.h"
volatile LONG model_seq, model_target;
VkDevice model_dev;
VkPhysicalDeviceMemoryProperties model_memory;
PFN_vkGetDeviceProcAddr model_proc;

static void h113_device(void) {
    if (!h113_enabled() || !g_dev || !g_pd || !p_gipa || !p_gdpa) return;
    PFN_vkGetPhysicalDeviceMemoryProperties properties =
        (PFN_vkGetPhysicalDeviceMemoryProperties)p_gipa(g_vk_last_instance, "vkGetPhysicalDeviceMemoryProperties");
    if (!properties) return;
    properties(g_pd, &model_memory);
    model_proc = p_gdpa;
    model_dev = g_dev;
}

static void h113_present(void) {
    if (!h113_enabled()) return;
    LONG target = model_dev && h113_owner() ? 113 : 0;
    LONG previous = InterlockedExchange(&model_target, target);
    if (previous != target) LOGI("h113 renderer owner %ld", target);
    InterlockedIncrement(&model_seq);
}
