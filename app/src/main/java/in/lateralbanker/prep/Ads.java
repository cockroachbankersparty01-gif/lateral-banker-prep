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
import com.google.android.gms.ads.LoadAdError;
import com.google.android.gms.ads.MobileAds;

/** One adaptive AdMob banner under the app for free users. Premium / Jobs Plus turn it off (setOff). */
final class Ads {
    private static final String PREFS = "ads";

    private Ads() { }

    static boolean off(Context c) {
        return c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getBoolean("off", false);
    }

    static void start(final Activity a, final FrameLayout box) {
        box.setVisibility(View.GONE);                 // shown only once an ad has loaded
        if (off(a)) return;
        new Thread(() -> MobileAds.initialize(a, status -> a.runOnUiThread(() -> load(a, box)))).start();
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
