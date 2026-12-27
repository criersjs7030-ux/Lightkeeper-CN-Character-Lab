/* Included after the local UI state in vulkan.c. */
volatile LONG model_seq, model_target;
extern volatile LONG m8_showcase, m8_talent;
VkDevice model_dev;
VkPhysicalDeviceMemoryProperties model_memory;
PFN_vkGetDeviceProcAddr model_proc;

static void m_device(void) {
    if (model_dev || !g_dev || !g_pd || !p_gipa || !p_gdpa) return;
    PFN_vkGetPhysicalDeviceMemoryProperties properties =
        (PFN_vkGetPhysicalDeviceMemoryProperties)p_gipa(g_vk_last_instance, "vkGetPhysicalDeviceMemoryProperties");
    if (!properties) return;
    properties(g_pd, &model_memory);
    model_proc = p_gdpa;
    model_dev = g_dev;
}

static void m_present(VkQueue queue) {
    (void)queue;
    m_device();
    int active = 0;
    // A reserve marker can select a menu preview while a third hero is deployed.
    // Only use the field mesh if Osiris is actually deployed.
    bool was_field = InterlockedCompareExchange(&model_target, 0, 0) == ((113 << 8) | 90);
    if (osiris_deployed && owner == 113 &&
        (ui.mode == 90 || (ui.mode == 0 && (!role_page || was_field)))) active = 90;
    int slot = face_selection;
    bool own_card = (owner == 113 && (slot == 4 || slot == 7)) ||
                    (owner == 104 && (slot == 5 || slot == 8));
    if (own_card && role_page && (ui.mode == slot || ui.mode == slot + 9 || ui.mode == slot + 18))
        active = owner == 113 ? 13 : 14;
    if (m8_showcase) active = m8_showcase;
    if (m8_talent) active = m8_talent;
    InterlockedExchange(&model_target, (owner << 8) | active);
    InterlockedIncrement(&model_seq);
}
