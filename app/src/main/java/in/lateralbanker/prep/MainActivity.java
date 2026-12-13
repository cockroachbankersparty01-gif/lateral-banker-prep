package in.lateralbanker.prep;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.view.View;
import android.view.WindowManager;
import android.widget.FrameLayout;
import android.widget.LinearLayout;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import androidx.browser.customtabs.CustomTabColorSchemeParams;
import androidx.browser.customtabs.CustomTabsIntent;

public class MainActivity extends Activity {

    private WebView web;
    private FrameLayout root;
    private FrameLayout adBox;
    private Billing billing;
    private boolean resumedOnce;
    private WebView panel;   // Google answer shown inside the Ask Mentor screen

    // Light restyle of Google's answer page to match the app (background, text, links, font). Google's own logo and labels are left as they are.
    private static final String THEME_JS =
        "(function(){if(document.getElementById('lbp-theme'))return;" +
        "var l=document.createElement('link');l.rel='stylesheet';" +
        "l.href='https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap';document.head.appendChild(l);" +
        "var s=document.createElement('style');s.id='lbp-theme';" +
        "s.textContent='html,body{background:#F4F6FA!important;color:#1B2333!important;color-scheme:light}" +
        "body{font-family:Inter,Roboto,Arial,sans-serif!important}" +
        "a,a:visited{color:#1F3B73!important}" +
        "::selection{background:rgba(242,159,26,.3)}" +
        "input,textarea{border-radius:12px!important}';" +
        "document.head.appendChild(s);})();";

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        // no screenshots, screen recording or screen casting of the app
        getWindow().setFlags(WindowManager.LayoutParams.FLAG_SECURE, WindowManager.LayoutParams.FLAG_SECURE);

        JobAlerts.schedule(this);              // job alerts (if on) and study reminders
        Engage.opened(this);
        // ask once for notification permission (Android 13+), a few seconds after the first launch
        if (!getSharedPreferences("alerts", MODE_PRIVATE).getBoolean("askedNotify", false)) {
            getSharedPreferences("alerts", MODE_PRIVATE).edit().putBoolean("askedNotify", true).apply();
            new android.os.Handler(android.os.Looper.getMainLooper()).postDelayed(this::askNotifyPermission, 4000);
        }

        web = new WebView(this);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);          // keeps "My Mistakes" and added questions
        s.setSupportMultipleWindows(false);    // target=_blank links come to shouldOverrideUrlLoading

        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri uri = request.getUrl();
                String scheme = uri.getScheme();
                if ("file".equals(scheme)) return false;          // the app's own page
                // Every outside link (AI apps, bank sites, RBI) opens in the
                // installed app for that link, or the browser if none.
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, uri));
                } catch (ActivityNotFoundException e) {
                    // nothing can open it; ignore
                }
                return true;
            }
        });

        web.addJavascriptInterface(new Bridge(), "Android");
        root = new FrameLayout(this);
        root.addView(web, new FrameLayout.LayoutParams(FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));
        // the app on top, a banner ad strip under it (free users only)
        LinearLayout outer = new LinearLayout(this);
        outer.setOrientation(LinearLayout.VERTICAL);
        outer.addView(root, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f));
        adBox = new FrameLayout(this);
        adBox.setBackgroundColor(Color.parseColor("#0F1729"));
        outer.addView(adBox, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT));
        setContentView(outer);
        Bars.apply(this, outer);
        // back gesture (Android 13+; required behaviour when targeting Android 16)
        if (android.os.Build.VERSION.SDK_INT >= 33) {
            getOnBackInvokedDispatcher().registerOnBackInvokedCallback(android.window.OnBackInvokedDispatcher.PRIORITY_DEFAULT, this::handleBack);
        }
        Ads.start(this, adBox);
        billing = new Billing(this, t -> {
            if (web != null) web.evaluateJavascript("window.__tierChanged && __tierChanged(" + JSONObject.quote(t) + ")", null);
        });
        Ads.setOff(this, adBox, false);        // every plan shows the small banner
        if (savedInstanceState != null) {
            web.restoreState(savedInstanceState);
        } else {
            web.loadUrl("file:///android_asset/index.html");
        }
    }

    /** Lets the page open a web page in an in-app panel (Custom Tab) that returns to the app on close. */
    class Bridge {
        @JavascriptInterface
        public void openInApp(final String url) {
            runOnUiThread(() -> openTab(url));
        }

        @JavascriptInterface
        public void showPanel(final String url, final int topCssPx) {
            runOnUiThread(() -> openPanel(url, topCssPx));
        }

        @JavascriptInterface
        public void closePanel() {
            runOnUiThread(() -> hidePanel(false));
        }

        /** Opens the Detailed Banking Notes PDF in the in-app reader. */
        @JavascriptInterface
        public void openNotes() {
            runOnUiThread(() -> startActivity(new Intent(MainActivity.this, PdfActivity.class)));
        }

        /** Kept for older pages: the notes can no longer be downloaded, so this only opens the in-app reader. */
        @JavascriptInterface
        public void saveNotes() {
            openNotes();
        }

        /** The plan this Google account owns: "free", "premium" or "plus". */
        @JavascriptInterface
        public String getTier() {
            return Billing.tier(MainActivity.this);
        }

        /** True when job alerts are paid for (Job Alerts plan, Premium or Premium Plus). */
        @JavascriptInterface
        public boolean hasAlertsPlan() {
            return Billing.alertsAllowed(MainActivity.this);
        }

        /** Owner switch (7 taps on the logo): test ads only on this phone. Returns the new state; the app reloads. */
        @JavascriptInterface
        public boolean toggleTestAds() {
            boolean on = Ads.toggleTestMode(MainActivity.this);
            runOnUiThread(() -> new android.os.Handler(android.os.Looper.getMainLooper()).postDelayed(MainActivity.this::recreate, 1500));
            return on;
        }

        @JavascriptInterface
        public boolean testAdsOn() {
            return Ads.testMode(MainActivity.this);
        }

        /** Plan prices from Google Play (JSON), or "null" before they load. */
        @JavascriptInterface
        public String getPrices() {
            return billing == null ? "null" : billing.prices();
        }

        /** Starts a Google Play subscription purchase: product "premium" or "premium_plus", base plan "weekly" / "monthly" / "yearly". */
        @JavascriptInterface
        public void buy(String product, String basePlan) {
            runOnUiThread(() -> {
                if (billing == null || !billing.buy(product, basePlan)) {
                    web.evaluateJavascript("window.toast && toast('This plan is not available yet – please try again later')", null);
                }
            });
        }

        /** Re-checks Google Play for an existing subscription (new phone, reinstall). */
        @JavascriptInterface
        public void restore() {
            runOnUiThread(() -> { if (billing != null) billing.refresh(); });
        }

        @JavascriptInterface
        public void showAppOpen() {
            runOnUiThread(() -> Ads.showAppOpen(MainActivity.this));
        }

        @JavascriptInterface
        public void showInterstitial() {
            runOnUiThread(() -> Ads.showInterstitial(MainActivity.this));
        }

        @JavascriptInterface
        public void showRewarded() {
            runOnUiThread(() -> Ads.showRewarded(MainActivity.this, earned -> {
                if (web != null) web.evaluateJavascript(earned ? "window.__rewardDone && __rewardDone(true)" : "window.__adUnavailable && __adUnavailable()", null);
            }));
        }

        /** Premium / Jobs Plus will call this to remove ads (and to bring them back when a plan ends). */
        @JavascriptInterface
        public void setAdsOff(boolean off) {
            runOnUiThread(() -> Ads.setOff(MainActivity.this, adBox, off));
        }

        /** Job alert settings (JSON) for the Jobs tab card. */
        @JavascriptInterface
        public String getAlerts() {
            return JobAlerts.settings(MainActivity.this).toString();
        }

        /** Saves job alert settings; switching on asks for notification permission (Android 13+) and starts the background check. */
        @JavascriptInterface
        public void setAlerts(String json) {
            JobAlerts.saveSettings(MainActivity.this, json);
            try {
                if (new JSONObject(json).optBoolean("on", false)) runOnUiThread(MainActivity.this::askNotifyPermission);
            } catch (Exception ignored) { }
        }

        /** Shows a sample notification so the user can see alerts work. */
        @JavascriptInterface
        public void testAlert() {
            runOnUiThread(() -> {
                if (!JobAlerts.canNotify(MainActivity.this)) { askNotifyPermission(); return; }
                JobAlerts.test(MainActivity.this);
            });
        }

        /** Last page the user read in the notes (1-based), or 0 if never opened. */
        @JavascriptInterface
        public int notesLastPage() {
            return NotesFile.lastPage(MainActivity.this) + 1;
        }

        /** Downloads a page or RSS feed directly from the phone (no server in between) and hands the text back to the page. */
        @JavascriptInterface
        public void fetchText(final String id, final String url) {
            new Thread(() -> {
                String body = null, err = null;
                try {
                    body = download(url);
                } catch (Exception e) {
                    err = e.getMessage() == null ? e.getClass().getSimpleName() : e.getMessage();
                }
                final String js = "window.__fetchDone(" + JSONObject.quote(id) + ","
                        + (body == null ? "null" : JSONObject.quote(body)) + ","
                        + (err == null ? "null" : JSONObject.quote(err)) + ")";
                web.post(() -> web.evaluateJavascript(js, null));
            }).start();
        }
    }

    /** Only these sites can be read: Google News RSS, GitHub data and the official recruitment sites. */
    private static final String[] FETCH_HOSTS = {
            "news.google.com", "raw.githubusercontent.com", "pib.gov.in",
            "sbi.bank.in", "sbi.co.in", "ibps.in", "rbi.org.in", "sidbi.in", "eximbankindia.in", "nabard.org",
            "sebi.gov.in", "pfrda.org.in", "irdai.gov.in", "nhb.org.in", "pnb.bank.in", "bankofbaroda.bank.in",
            "unionbankofindia.bank.in", "canarabank.com", "canarabank.bank.in", "bankofindia.bank.in",
            "indianbank.bank.in", "indianbank.in", "centralbankofindia.co.in", "punjabandsindbank.co.in",
            "bankofmaharashtra.in", "bankofmaharashtra.bank.in", "iob.in", "iob.bank.in", "ucobank.com", "uco.bank.in"
    };

    private static boolean hostAllowed(String host) {
        if (host == null) return false;
        host = host.toLowerCase();
        for (String h : FETCH_HOSTS) if (host.equals(h) || host.endsWith("." + h)) return true;
        return false;
    }

    private static String download(String address) throws Exception {
        URL url = new URL(address);
        for (int hop = 0; hop < 5; hop++) {
            if (!"https".equals(url.getProtocol()) || !hostAllowed(url.getHost())) throw new Exception("site not allowed");
            HttpURLConnection c = (HttpURLConnection) url.openConnection();
            c.setInstanceFollowRedirects(false);
            c.setConnectTimeout(12000);
            c.setReadTimeout(15000);
            c.setRequestProperty("User-Agent", "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Mobile Safari/537.36");
            c.setRequestProperty("Accept-Language", "en-IN,en;q=0.9");
            int code = c.getResponseCode();
            if (code >= 300 && code < 400 && c.getHeaderField("Location") != null) {
                url = new URL(url, c.getHeaderField("Location"));
                c.disconnect();
                continue;
            }
            if (code >= 400) { c.disconnect(); throw new Exception("HTTP " + code); }
            InputStream in = c.getInputStream();
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buf = new byte[16384];
            int n, total = 0;
            while ((n = in.read(buf)) > 0 && total < 1_500_000) { out.write(buf, 0, n); total += n; }
            in.close();
            c.disconnect();
            return out.toString("UTF-8");
        }
        throw new Exception("too many redirects");
    }

    /** Shows a web page inside the app, below the Ask Mentor header (topCssPx = header bottom in CSS pixels). */
    private void openPanel(String url, int topCssPx) {
        Uri uri = Uri.parse(url);
        if (!"https".equals(uri.getScheme())) return;
        hidePanel(false);
        panel = new WebView(this);
        WebSettings ps = panel.getSettings();
        ps.setJavaScriptEnabled(true);
        ps.setDomStorageEnabled(true);
        panel.setBackgroundColor(Color.parseColor("#F4F6FA"));
        panel.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                String scheme = request.getUrl().getScheme();
                // Web links (sources) stay inside the panel; app-only links (intent:, market:) are ignored.
                return !("https".equals(scheme) || "http".equals(scheme));
            }

            @Override
            public void onPageCommitVisible(WebView view, String url) {
                applyTheme(view, url);
            }

            @Override
            public void onPageFinished(WebView view, String url) {
                applyTheme(view, url);
            }
        });
        FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT);
        lp.topMargin = Math.round(topCssPx * getResources().getDisplayMetrics().density);
        root.addView(panel, lp);
        panel.loadUrl(url);
    }

    private void applyTheme(WebView view, String url) {
        String host = Uri.parse(url).getHost();
        if (host != null && (host.equals("google.com") || host.endsWith(".google.com") || host.startsWith("google.") || host.contains(".google."))) {
            view.evaluateJavascript(THEME_JS, null);
        }
    }

    private boolean panelOpen() {
        return panel != null;
    }

    private void hidePanel(boolean notifyPage) {
        if (panel == null) return;
        root.removeView(panel);
        panel.destroy();
        panel = null;
        if (notifyPage) web.evaluateJavascript("window.onPanelClosed && window.onPanelClosed()", null);
    }

    private void openTab(String url) {
        Uri uri = Uri.parse(url);
        if (!"https".equals(uri.getScheme())) return;
        try {
            CustomTabColorSchemeParams colors = new CustomTabColorSchemeParams.Builder()
                    .setToolbarColor(Color.parseColor("#0F1729")).build();
            CustomTabsIntent tab = new CustomTabsIntent.Builder()
                    .setDefaultColorSchemeParams(colors).setShowTitle(true).build();
            tab.launchUrl(this, uri);
        } catch (Exception e) {
            try { startActivity(new Intent(Intent.ACTION_VIEW, uri)); } catch (Exception ignored) { }
        }
    }

    @Override
    protected void onDestroy() {
        if (billing != null) billing.end();
        super.onDestroy();
    }

    @Override
    protected void onPause() {
        Ads.pause(adBox);
        super.onPause();
    }

    @Override
    protected void onResume() {
        super.onResume();
        Ads.resume(adBox);
        if (web != null && resumedOnce) web.evaluateJavascript("window.__appResumed && __appResumed()", null);
        resumedOnce = true;
        Engage.opened(this);
        if (billing != null) billing.refresh();
        if (web != null) web.evaluateJavascript("window.onAppResume && window.onAppResume()", null);
    }

    void askNotifyPermission() {
        if (android.os.Build.VERSION.SDK_INT >= 33 && !JobAlerts.canNotify(this)) {
            requestPermissions(new String[]{android.Manifest.permission.POST_NOTIFICATIONS}, 7300);
        }
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode == 7300 && web != null) {
            boolean ok = grantResults.length > 0 && grantResults[0] == android.content.pm.PackageManager.PERMISSION_GRANTED;
            web.evaluateJavascript("window.toast && toast(" + JSONObject.quote(ok ? "Job alerts on" : "Notifications are blocked – allow them in Settings › Apps › Lateral Banker Prep") + ")", null);
        }
    }

    @Override
    protected void onSaveInstanceState(Bundle outState) {
        super.onSaveInstanceState(outState);
        web.saveState(outState);
    }

    @Override
    public void onBackPressed() {      // Android 12 and older
        handleBack();
    }

    private void handleBack() {
        if (panelOpen()) {
            if (panel.canGoBack()) panel.goBack();
            else hidePanel(true);
            return;
        }
        if (web.canGoBack()) web.goBack();
        else finish();
    }
}
