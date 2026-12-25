package com.aure.totk.companion;

/** JNI_OnLoad in runtime/companion_jni.c binds these names and signatures with RegisterNatives. */
public final class CompanionNative implements DataSource {
    private static boolean loaded;
    static {
        try { System.loadLibrary("totk"); loaded = true; }
        catch (UnsatisfiedLinkError ignored) { loaded = false; }
    }
    private static native boolean nativeEnabled();
    private static native boolean nativeCoverEnabled();
    private static native String nativeCoverSetting();
    private static native void nativeCoverLog(String message);
    private static native boolean nativeFocusLogEnabled();
    private static native boolean nativeWakeFocusEnabled();
    /** Preserve live cover authority across same-panel window replacement; exact zero restores the old policy. */
    public static boolean isWakeFocusEnabled() {
        if (!loaded) return false;
        try { return nativeWakeFocusEnabled(); }
        catch (UnsatisfiedLinkError unavailable) { loaded = false; return false; }
    }
    /** Log-only routing diagnostics, default off. Query after NativeActivity has loaded totk.env. */
    public static boolean isFocusLogEnabled() {
        if (!loaded) return false;
        try { return nativeFocusLogEnabled(); }
        catch (UnsatisfiedLinkError unavailable) { loaded = false; return false; }
    }
    /** Uses the runtime's native stderr, already redirected into <game>/totk.log; Java Log/System.err do not. */
    public static boolean logCover(String message) {
        if (!loaded) return false;
        try { nativeCoverLog(message); return true; }
        catch (UnsatisfiedLinkError unavailable) { loaded = false; return false; }
    }
    /** Cover defaults on after native initialization; only exact TOTK_COMPANION_COVER=0 opts out. */
    public static boolean isCoverEnabled() {
        if (!loaded) return false;
        try { return nativeCoverEnabled(); }
        catch (UnsatisfiedLinkError unavailable) { loaded = false; return false; }
    }
    /** Raw startup request for diagnostics, read from the same native environment as the enablement query. */
    public static String coverSetting() {
        if (!loaded) return "unavailable";
        try { return nativeCoverSetting(); }
        catch (UnsatisfiedLinkError unavailable) { loaded = false; return "unavailable"; }
    }
    /** Call after NativeActivity.onCreate has initialized the runtime options. */
    public static boolean isEnabled() {
        if (!loaded) return false;
        try { return nativeEnabled(); }
        catch (UnsatisfiedLinkError unavailable) { loaded = false; return false; }
    }
    @Override public boolean enabled() { return isEnabled(); }
    public static native String snapshot(int detail);
    public static native boolean action(int kind, int arg);
    /** Item action for the game's frame end: seq > 0, or -1 busy, -2 refused now, -3 unsupported, -4 invalid. */
    public static native int request(String action, String category, int slot, String actor, int partition, long pouchGen);
    /** {"seq":n,"state":"pending|done|refused|failed","reason":"…"} for the latest request, null for any other seq. */
    public static native String result(int seq);
    /** The common game state (runtime/companion_state.h) as CompanionState.FIELDS words; false: none to read. */
    private static native boolean nativeState(long[] out);
    private static native void nativePage(int page);
    private static native String warriorsDetailNative(int[] ints, float[] flts);
    private static native boolean warriorsFireNative(int actionId);
    private static native void warriorsAbortNative();
    private static native int warriorsPinNative(int op, int slot, String label);
    private static native int overlaySetModeNative(int mode);
    private static native int warriorsMinimapNative(byte[] rgbaOut, int[] meta);
    private static native int warriorsMinimapCycleNative();
    private static native void warriorsMinimapEnableNative(boolean on);
    private static native void warriorsStreamModeNative(int stream, int mode);
    private static native int warriorsObjectiveNative(byte[] rgbaOut, int[] meta);
    private static native int warriorsLeftHudNative(byte[] rgbaOut, int[] meta);
    private static native int warriorsUiTexNative(byte[] rgbaOut, int[] meta, boolean request);

    @Override public String read(int detail) {
        if (!loaded) return "{\"schema\":1,\"seq\":0,\"status\":\"unsupported\"}";
        try { return snapshot(detail); }
        catch (UnsatisfiedLinkError unavailable) { loaded = false; return read(detail); }
    }
    @Override public boolean send(int kind, int arg) {
        if (!loaded) return false;
        try { return action(kind, arg); }
        catch (UnsatisfiedLinkError unavailable) { loaded = false; return false; }
    }
    @Override public int submit(String action, String category, int slot, String actor, int partition, long pouchGen) {
        if (!loaded) return -3;
        try { return request(action, category, slot, actor, partition, pouchGen); }
        catch (UnsatisfiedLinkError unavailable) { loaded = false; return -3; }
    }
    @Override public boolean state(long[] out) {
        if (!loaded) return false;
        try { return nativeState(out); }
        catch (UnsatisfiedLinkError unavailable) { loaded = false; return false; }
    }
    @Override public void page(int page) {
        if (!loaded) return;
        try { nativePage(page); }
        catch (UnsatisfiedLinkError unavailable) { loaded = false; }
    }
    @Override public String outcome(int seq) {
        if (!loaded) return null;
        try { return result(seq); }
        catch (UnsatisfiedLinkError unavailable) { loaded = false; return null; }
    }
    @Override public String warriorsDetail(int[] ints, float[] flts) {
        if (!loaded) return null;
        try { return warriorsDetailNative(ints, flts); }
        catch (UnsatisfiedLinkError unavailable) { loaded = false; return null; }
    }
    @Override public boolean warriorsFire(int actionId) {
        if (!loaded) return false;
        try { return warriorsFireNative(actionId); }
        catch (UnsatisfiedLinkError unavailable) { loaded = false; return false; }
    }
    @Override public void warriorsAbort() {
        if (!loaded) return;
        try { warriorsAbortNative(); }
        catch (UnsatisfiedLinkError unavailable) { loaded = false; }
    }
    @Override public int warriorsPin(int op, int slot, String label) {
        if (!loaded) return -1;
        try { return warriorsPinNative(op, slot, label); }
        catch (UnsatisfiedLinkError unavailable) { loaded = false; return -1; }
    }
    /** Queries (<0) or sets (0 off, 1 fps, 2 full) Display 0 Vulkan corner overlay mode. */
    public static int setOverlayMode(int mode) {
        if (!loaded) return mode < 0 ? 0 : mode;
        try { return overlaySetModeNative(mode); }
        catch (UnsatisfiedLinkError unavailable) { loaded = false; return mode < 0 ? 0 : mode; }
    }
    public static int warriorsMinimap(byte[] rgbaOut, int[] meta) {
        if (!loaded || rgbaOut == null || meta == null || meta.length < 5) return 0;
        try { return warriorsMinimapNative(rgbaOut, meta); }
        catch (UnsatisfiedLinkError unavailable) { loaded = false; return 0; }
    }
    public static int warriorsMinimapCycle() {
        if (!loaded) return 0;
        try { return warriorsMinimapCycleNative(); }
        catch (UnsatisfiedLinkError unavailable) { loaded = false; return 0; }
    }
    /** Where a captured module is shown: stream 0 minimap, 1 objective bar, 2 HUD column; mode 0 second screen, 1 first screen, 2 neither. */
    public static void warriorsStreamMode(int stream, int mode) {
        if (!loaded) return;
        try { warriorsStreamModeNative(stream, mode); }
        catch (UnsatisfiedLinkError unavailable) { loaded = false; }
    }
    public static void warriorsMinimapEnable(boolean on) {
        if (!loaded) return;
        try { warriorsMinimapEnableNative(on); }
        catch (UnsatisfiedLinkError unavailable) { loaded = false; }
    }
    public static int warriorsObjective(byte[] rgbaOut, int[] meta) {
        if (!loaded || rgbaOut == null || meta == null || meta.length < 4) return 0;
        try { return warriorsObjectiveNative(rgbaOut, meta); }
        catch (UnsatisfiedLinkError unavailable) { loaded = false; return 0; }
    }
    public static int warriorsLeftHud(byte[] rgbaOut, int[] meta) {
        if (!loaded || rgbaOut == null || meta == null || meta.length < 4) return 0;
        try { return warriorsLeftHudNative(rgbaOut, meta); }
        catch (UnsatisfiedLinkError unavailable) { loaded = false; return 0; }
    }
    public static int warriorsUiTex(byte[] rgbaOut, int[] meta, boolean request) {
        if (!loaded || rgbaOut == null || meta == null || meta.length < 4) return 0;
        try { return warriorsUiTexNative(rgbaOut, meta, request); }
        catch (UnsatisfiedLinkError unavailable) { loaded = false; return 0; }
    }
}
