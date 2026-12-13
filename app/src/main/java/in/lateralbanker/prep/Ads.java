package in.lateralbanker.prep;

import android.app.Activity;
import android.content.Context;
import android.util.DisplayMetrics;
import android.view.View;
import android.widget.FrameLayout;

import com.google.android.gms.ads.AdListener;
import com.google.android.gms.ads.AdRequest;
import com.google.android.gms.ads.AdSize;
import com.google.android.gms.ads.AdView;
import com.google.android.gms.ads.FullScreenContentCallback;
import com.google.android.gms.ads.appopen.AppOpenAd;
import com.google.android.gms.ads.interstitial.InterstitialAd;
import com.google.android.gms.ads.interstitial.InterstitialAdLoadCallback;
import com.google.android.gms.ads.rewarded.RewardedAd;
import com.google.android.gms.ads.rewarded.RewardedAdLoadCallback;
import androidx.annotation.NonNull;
import com.google.android.gms.ads.LoadAdError;
import com.google.android.gms.ads.MobileAds;
import com.google.android.gms.ads.RequestConfiguration;

/** One adaptive AdMob banner under the app for free users. Premium / Jobs Plus turn it off (setOff). */
final class Ads {
    private static final String PREFS = "ads";

    private static InterstitialAd inter;
    private static RewardedAd reward;
    private static boolean loadingInter, loadingReward;

    private Ads() { }

    private static AppOpenAd openAd;
    private static boolean loadingOpen;

    /** Full-screen ads: Free and Premium (the page decides when); never for Premium Plus. */
    static boolean popAllowed(Context c) {
        return !"plus".equals(Billing.tier(c));
    }

    /** "App open" full-screen ad: shown when the page asks (Free every 4 h, Premium every 8 h). */
    static void showAppOpen(final Activity a) {
        if (!popAllowed(a)) return;
        if (openAd == null) { preloadOpen(a); return; }
        AppOpenAd ad = openAd;
        openAd = null;
        ad.setFullScreenContentCallback(new FullScreenContentCallback() {
            @Override public void onAdDismissedFullScreenContent() { preloadOpen(a); }
            @Override public void onAdFailedToShowFullScreenContent(@NonNull com.google.android.gms.ads.AdError e) { preloadOpen(a); }
        });
        ad.show(a);
    }

    static void preloadOpen(final Activity a) {
        if (!popAllowed(a) || openAd != null || loadingOpen) return;
        loadingOpen = true;
        AppOpenAd.load(a, a.getString(R.string.admob_appopen_id), new AdRequest.Builder().build(), new AppOpenAd.AppOpenAdLoadCallback() {
            @Override public void onAdLoaded(@NonNull AppOpenAd ad) { openAd = ad; loadingOpen = false; }
            @Override public void onAdFailedToLoad(@NonNull LoadAdError e) { openAd = null; loadingOpen = false; }
        });
    }

    static void preload(final Activity a) {
        if (!popAllowed(a)) return;
        preloadOpen(a);
        if (inter == null && !loadingInter) {
            loadingInter = true;
            InterstitialAd.load(a, a.getString(R.string.admob_interstitial_id), new AdRequest.Builder().build(), new InterstitialAdLoadCallback() {
                @Override public void onAdLoaded(@NonNull InterstitialAd ad) { inter = ad; loadingInter = false; }
                @Override public void onAdFailedToLoad(@NonNull LoadAdError e) { inter = null; loadingInter = false; }
            });
        }
        if (reward == null && !loadingReward) {
            loadingReward = true;
            RewardedAd.load(a, a.getString(R.string.admob_rewarded_id), new AdRequest.Builder().build(), new RewardedAdLoadCallback() {
                @Override public void onAdLoaded(@NonNull RewardedAd ad) { reward = ad; loadingReward = false; }
                @Override public void onAdFailedToLoad(@NonNull LoadAdError e) { reward = null; loadingReward = false; }
            });
        }
    }

    /** Full-screen ad after a finished quiz (the page limits how often). */
    static void showInterstitial(final Activity a) {
        if (!popAllowed(a)) return;
        if (inter == null) { preload(a); return; }
        InterstitialAd ad = inter;
        inter = null;
        ad.setFullScreenContentCallback(new FullScreenContentCallback() {
            @Override public void onAdDismissedFullScreenContent() { preload(a); }
        });
        ad.show(a);
    }

    public interface RewardDone { void done(boolean earned); }

    /** "Watch an ad for 10 more questions": calls back with true only if the user watched to the end. */
    static void showRewarded(final Activity a, final RewardDone cb) {
        if (reward == null) { preload(a); cb.done(false); return; }
        RewardedAd ad = reward;
        reward = null;
        final boolean[] earned = {false};
        ad.setFullScreenContentCallback(new FullScreenContentCallback() {
            @Override public void onAdDismissedFullScreenContent() { cb.done(earned[0]); preload(a); }
            @Override public void onAdFailedToShowFullScreenContent(@NonNull com.google.android.gms.ads.AdError e) { cb.done(false); preload(a); }
        });
        ad.show(a, item -> earned[0] = true);
    }

    static boolean off(Context c) {
        return c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getBoolean("off", false);
    }

    /** Owner's phone: only Google test ads (no risk of invalid clicks on real ads). */
    static boolean testMode(Context c) {
        return c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getBoolean("test", false);
    }

    static boolean toggleTestMode(Context c) {
        boolean t = !testMode(c);
        c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().putBoolean("test", t).apply();
        return t;
    }

    private static String deviceHash(Context c) {
        try {
            String id = android.provider.Settings.Secure.getString(c.getContentResolver(), android.provider.Settings.Secure.ANDROID_ID);
            byte[] d = java.security.MessageDigest.getInstance("MD5").digest(id.getBytes("UTF-8"));
            StringBuilder sb = new StringBuilder();
            for (byte b : d) sb.append(String.format("%02X", b));
            return sb.toString();
        } catch (Exception e) {
            return "";
        }
    }

    static void start(final Activity a, final FrameLayout box) {
        box.setVisibility(View.GONE);                 // shown only once an ad has loaded
        if (testMode(a)) {
            MobileAds.setRequestConfiguration(new RequestConfiguration.Builder()
                    .setTestDeviceIds(java.util.Collections.singletonList(deviceHash(a))).build());
        }
        if (off(a)) return;
        new Thread(() -> MobileAds.initialize(a, status -> a.runOnUiThread(() -> { load(a, box); preload(a); }))).start();
    }

    private static void load(Activity a, FrameLayout box) {
        if (off(a) || a.isFinishing()) return;
        AdView ad = new AdView(a);
        ad.setAdUnitId(a.getString(R.string.admob_banner_id));
        DisplayMetrics dm = a.getResources().getDisplayMetrics();
        ad.setAdSize(AdSize.getCurrentOrientationAnchoredAdaptiveBannerAdSize(a, (int) (dm.widthPixels / dm.density)));
        ad.setAdListener(new AdListener() {
            @Override
            public void onAdLoaded() {
                if (!off(a)) box.setVisibility(View.VISIBLE);
            }

            @Override
            public void onAdFailedToLoad(LoadAdError e) {
                box.setVisibility(View.GONE);         // no ad: no empty strip
            }
        });
        box.removeAllViews();
        box.addView(ad, new FrameLayout.LayoutParams(FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.WRAP_CONTENT));
        ad.loadAd(new AdRequest.Builder().build());
    }

    static void setOff(Activity a, FrameLayout box, boolean off) {
        a.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().putBoolean("off", off).apply();
        if (box == null) return;
        if (off) {
            AdView ad = current(box);
            if (ad != null) ad.destroy();
            box.removeAllViews();
            box.setVisibility(View.GONE);
        } else if (current(box) == null) {
            start(a, box);
        }
    }

    private static AdView current(FrameLayout box) {
        return box != null && box.getChildCount() > 0 && box.getChildAt(0) instanceof AdView ? (AdView) box.getChildAt(0) : null;
    }

    static void pause(FrameLayout box) {
        AdView ad = current(box);
        if (ad != null) ad.pause();
    }

    static void resume(FrameLayout box) {
        AdView ad = current(box);
        if (ad != null) ad.resume();
    }
}
