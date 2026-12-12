package in.lateralbanker.prep;

import android.app.Activity;
import android.graphics.Color;
import android.os.Build;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowInsetsController;

/** Android 15+ draws apps under the status and navigation bars: pad the content so nothing hides behind them. */
final class Bars {
    private Bars() { }

    static void apply(Activity a, View content) {
        content.setBackgroundColor(Color.parseColor("#0F1729"));   // shows behind the bars
        if (Build.VERSION.SDK_INT >= 30) {
            content.setOnApplyWindowInsetsListener((v, in) -> {
                android.graphics.Insets b = in.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.ime() | WindowInsets.Type.displayCutout());
                v.setPadding(b.left, b.top, b.right, b.bottom);
                return WindowInsets.CONSUMED;
            });
            WindowInsetsController c = a.getWindow().getInsetsController();
            if (c != null) c.setSystemBarsAppearance(0, WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS);
        } else {
            a.getWindow().setStatusBarColor(Color.parseColor("#0F1729"));
        }
    }
}
