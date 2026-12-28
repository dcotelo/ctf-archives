package example.pretzelworks.loyalty;

/** Customer routes on the loyalty service. The kiosk build ships with no network layer. */
final class LoyaltyApi {
    static final String HOST = "https://loyalty.pretzelworks.example";
    static final String BALANCE = "/api/v2/points/balance";
    static final String HISTORY = "/api/v2/points/history";
    static final String REWARDS = "/api/v2/rewards/catalog";

    private LoyaltyApi() {
    }
}
