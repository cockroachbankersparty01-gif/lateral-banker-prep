package in.lateralbanker.prep;

import android.app.Activity;
import android.content.Context;

import com.android.billingclient.api.AcknowledgePurchaseParams;
import com.android.billingclient.api.BillingClient;
import com.android.billingclient.api.BillingClientStateListener;
import com.android.billingclient.api.BillingFlowParams;
import com.android.billingclient.api.BillingResult;
import com.android.billingclient.api.PendingPurchasesParams;
import com.android.billingclient.api.ProductDetails;
import com.android.billingclient.api.Purchase;
import com.android.billingclient.api.QueryProductDetailsParams;
import com.android.billingclient.api.QueryPurchasesParams;

import org.json.JSONObject;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * Google Play subscriptions. Play Console must have two subscriptions, each with three base plans:
 *   premium       -> weekly (Rs 69), monthly (Rs 209), yearly (Rs 1,389)        prices include GST
 *   premium_plus  -> weekly (Rs 139), monthly (Rs 489), yearly (Rs 2,779)
 *   job_alerts    -> monthly (Rs 41), yearly (Rs 419)      (job notifications only; also included in both plans above)
 * The plan the user owns ("free", "premium" or "plus") is saved so the app works offline.
 */
final class Billing {
    static final String PREMIUM = "premium", PLUS = "premium_plus", ALERTS = "job_alerts";
    private static final String PREFS = "billing";

    interface Listener { void tierChanged(String tier); }

    private final Activity act;
    private final Listener listener;
    private final BillingClient client;
    private final Map<String, ProductDetails> details = new HashMap<>();
    private boolean ready;

    Billing(Activity a, Listener l) {
        act = a;
        listener = l;
        client = BillingClient.newBuilder(a)
                .setListener(this::onPurchases)
                .enablePendingPurchases(PendingPurchasesParams.newBuilder().enableOneTimeProducts().build())
                .build();
        connect();
    }

    static String tier(Context c) {
        return c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString("tier", "free");
    }

    /** Job alerts: the Job Alerts plan, or included in Premium / Premium Plus. */
    static boolean alertsAllowed(Context c) {
        return !"free".equals(tier(c)) || c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getBoolean("alerts", false);
    }

    private void setTier(String t) {
        String old = tier(act);
        act.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().putString("tier", t).apply();
        if (!t.equals(old) && listener != null) act.runOnUiThread(() -> listener.tierChanged(t));
    }

    private void connect() {
        client.startConnection(new BillingClientStateListener() {
            @Override
            public void onBillingSetupFinished(BillingResult r) {
                if (r.getResponseCode() != BillingClient.BillingResponseCode.OK) return;
                ready = true;
                loadProducts();
                refresh();
            }

            @Override
            public void onBillingServiceDisconnected() {
                ready = false;
            }
        });
    }

    private void loadProducts() {
        List<QueryProductDetailsParams.Product> ps = new ArrayList<>();
        for (String id : new String[]{PREMIUM, PLUS, ALERTS}) {
            ps.add(QueryProductDetailsParams.Product.newBuilder().setProductId(id).setProductType(BillingClient.ProductType.SUBS).build());
        }
        client.queryProductDetailsAsync(QueryProductDetailsParams.newBuilder().setProductList(ps).build(), (r, list) -> {
            if (list == null) return;
            synchronized (details) {
                for (ProductDetails d : list) details.put(d.getProductId(), d);
            }
        });
    }

    /** Checks what the Google account currently owns and updates the saved plan. */
    void refresh() {
        if (!ready) { connect(); return; }
        client.queryPurchasesAsync(QueryPurchasesParams.newBuilder().setProductType(BillingClient.ProductType.SUBS).build(), (r, list) -> {
            if (r.getResponseCode() != BillingClient.BillingResponseCode.OK) return;   // offline: keep the saved plan
            handle(list);
        });
    }

    private void onPurchases(BillingResult r, List<Purchase> list) {
        if (r.getResponseCode() == BillingClient.BillingResponseCode.OK && list != null) {
            handle(list);
        } else if (r.getResponseCode() == BillingClient.BillingResponseCode.ITEM_ALREADY_OWNED) {
            refresh();
        }
    }

    private void handle(List<Purchase> list) {
        boolean plus = false, prem = false, alerts = false;
        for (Purchase p : list) {
            if (p.getPurchaseState() != Purchase.PurchaseState.PURCHASED) continue;
            if (!p.isAcknowledged()) {
                client.acknowledgePurchase(AcknowledgePurchaseParams.newBuilder().setPurchaseToken(p.getPurchaseToken()).build(), res -> { });
            }
            if (p.getProducts().contains(PLUS)) plus = true;
            if (p.getProducts().contains(PREMIUM)) prem = true;
            if (p.getProducts().contains(ALERTS)) alerts = true;
        }
        boolean oldAlerts = act.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getBoolean("alerts", false);
        act.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().putBoolean("alerts", alerts).apply();
        if (alerts != oldAlerts && listener != null) act.runOnUiThread(() -> listener.tierChanged(tier(act)));
        setTier(plus ? "plus" : prem ? "premium" : "free");
    }

    private ProductDetails.SubscriptionOfferDetails offer(ProductDetails d, String basePlan) {
        if (d == null || d.getSubscriptionOfferDetails() == null) return null;
        ProductDetails.SubscriptionOfferDetails base = null, special = null;
        for (ProductDetails.SubscriptionOfferDetails o : d.getSubscriptionOfferDetails()) {
            if (!basePlan.equals(o.getBasePlanId())) continue;
            if (o.getOfferId() == null) base = o; else if (special == null) special = o;   // a free-trial offer, if set up
        }
        return special != null ? special : base;
    }

    /** Prices from Google Play, e.g. {"premium":{"weekly":"Rs 49",...}}, or "null" before they load. */
    String prices() {
        try {
            JSONObject out = new JSONObject();
            synchronized (details) {
                if (details.isEmpty()) return "null";
                for (String id : new String[]{PREMIUM, PLUS, ALERTS}) {
                    JSONObject p = new JSONObject();
                    for (String b : new String[]{"weekly", "monthly", "yearly"}) {
                        ProductDetails.SubscriptionOfferDetails o = offer(details.get(id), b);
                        if (o == null) continue;
                        List<ProductDetails.PricingPhase> ph = o.getPricingPhases().getPricingPhaseList();
                        p.put(b, ph.get(ph.size() - 1).getFormattedPrice());          // the regular price after any trial
                        if (ph.size() > 1 && ph.get(0).getPriceAmountMicros() == 0) {   // free trial this account can still use
                            p.put(b + "_trial", period(ph.get(0).getBillingPeriod()) + " free");
                        }
                    }
                    out.put(id, p);
                }
            }
            return out.toString();
        } catch (Exception e) {
            return "null";
        }
    }

    /** "P3D" -> "3 days", "P1W" -> "1 week", "P1M" -> "1 month". */
    private static String period(String iso) {
        try {
            java.util.regex.Matcher m = java.util.regex.Pattern.compile("P(\\d+)([DWMY])").matcher(iso);
            if (!m.find()) return "Trial";
            int n = Integer.parseInt(m.group(1));
            String u = m.group(2).equals("D") ? "day" : m.group(2).equals("W") ? "week" : m.group(2).equals("M") ? "month" : "year";
            return n + " " + u + (n > 1 ? "s" : "");
        } catch (Exception e) {
            return "Trial";
        }
    }

    /** Opens Google Play's payment sheet. Returns false when the plan isn't available (not set up in Play Console yet). */
    boolean buy(String product, String basePlan) {
        ProductDetails d;
        synchronized (details) { d = details.get(product); }
        ProductDetails.SubscriptionOfferDetails o = offer(d, basePlan);
        if (!ready || o == null) { loadProducts(); return false; }
        BillingFlowParams.ProductDetailsParams pp = BillingFlowParams.ProductDetailsParams.newBuilder()
                .setProductDetails(d).setOfferToken(o.getOfferToken()).build();
        client.launchBillingFlow(act, BillingFlowParams.newBuilder().setProductDetailsParamsList(Collections.singletonList(pp)).build());
        return true;
    }

    void end() {
        try { client.endConnection(); } catch (Exception ignored) { }
    }
}
