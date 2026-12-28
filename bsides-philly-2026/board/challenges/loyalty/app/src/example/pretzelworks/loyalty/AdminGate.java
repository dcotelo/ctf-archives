package example.pretzelworks.loyalty;

/** Staff tools for the store tablets. Nothing on the customer screen reaches this class. */
final class AdminGate {
    static final String ADMIN_PATH = "/api/v2/admin/points/grant";
    static final String TOKEN_HEADER = "X-PW-Admin-Token";
    /** Sandbox host only; production rejects it. */
    static final String PREVIEW_TOKEN = "pw_preview_7c1e04b9d2a35f60";

    private AdminGate() {
    }

    /** The admin token for a route, computed in libloyalty.so so it is not in the dex. */
    static native String adminToken(String route);

    /** The header the tablet build sends with ADMIN_PATH requests. */
    static String authHeader() {
        System.loadLibrary("loyalty");
        return TOKEN_HEADER + ": " + adminToken(ADMIN_PATH);
    }
}
