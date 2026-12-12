package in.lateralbanker.prep;

import android.content.Context;
import android.content.SharedPreferences;

import org.json.JSONArray;
import org.json.JSONObject;

import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Calendar;
import java.util.List;
import java.util.Locale;
import java.util.TimeZone;

/** "Come back" reminders: if the app hasn't been opened for 10 hours, one attractive notification (8 am – 9 pm IST). */
final class Engage {
    private static final long GAP = 10 * 3600_000L;
    private static final TimeZone IST = TimeZone.getTimeZone("Asia/Kolkata");
    private static final String RBI_URL = "https://raw.githubusercontent.com/cockroachbankersparty01-gif/lateral-banker-prep/main/data/rbi.json";

    private Engage() { }

    static void opened(Context c) {
        JobAlerts.prefs(c).edit().putLong("lastOpen", System.currentTimeMillis()).apply();
    }

    static void check(Context c) {
        SharedPreferences p = JobAlerts.prefs(c);
        if (!JobAlerts.settings(c).optBoolean("nudge", true) || !JobAlerts.canNotify(c)) return;
        long now = System.currentTimeMillis(), lastOpen = p.getLong("lastOpen", now), lastNudge = p.getLong("lastNudge", 0);
        if (now - lastOpen < GAP || now - lastNudge < GAP) return;
        int hour = Calendar.getInstance(IST).get(Calendar.HOUR_OF_DAY);
        if (hour < 8 || hour >= 21) return;

        List<String[]> msgs = new ArrayList<>();
        try {
            JSONArray jobs = new JSONObject(JobAlerts.fetch(JobAlerts.JOBS_URL)).getJSONArray("jobs");
            SimpleDateFormat f = new SimpleDateFormat("yyyy-MM-dd", Locale.US);
            f.setTimeZone(IST);
            String today = f.format(new java.util.Date());
            int open = 0; JSONObject soonest = null;
            for (int i = 0; i < jobs.length(); i++) {
                JSONObject j = jobs.getJSONObject(i);
                String last = j.optString("lastDate");
                if (last.isEmpty() || last.compareTo(today) < 0 || !j.optString("stage").isEmpty()) continue;
                open++;
                if (soonest == null || last.compareTo(soonest.optString("lastDate")) < 0) soonest = j;
            }
            if (open > 0 && soonest != null) {
                int d = JobAlerts.daysLeft(soonest.optString("lastDate"));
                msgs.add(new String[]{"\uD83D\uDD25 " + open + " bank opening" + (open > 1 ? "s are" : " is") + " open now",
                        soonest.optString("bank") + " closes " + JobAlerts.nice(soonest.optString("lastDate")) + ". Check if you're eligible before it's gone."});
                if (d >= 0 && d <= 5) msgs.add(new String[]{"\u23F0 Only " + (d == 0 ? "today" : d + " day" + (d > 1 ? "s" : "")) + " left to apply",
                        soonest.optString("bank") + " – " + soonest.optString("post") + ". Don't miss this one."});
            }
        } catch (Exception ignored) { }
        try {
            JSONObject r = new JSONObject(JobAlerts.fetch(RBI_URL)).getJSONObject("rates");
            msgs.add(new String[]{"\uD83D\uDCC8 Repo rate is " + r.optString("repo") + "% – are you exam-ready?",
                    "Test yourself on the latest MPC decision in 2 minutes."});
        } catch (Exception ignored) { }
        msgs.add(new String[]{"\uD83E\uDDE0 Your 10 free questions are waiting", "Can you score 10/10 today? It takes just 5 minutes."});
        msgs.add(new String[]{"\uD83D\uDCDA 5-minute revision break", "Today's banking updates and one-liners are ready for you."});
        msgs.add(new String[]{"\uD83C\uDFC6 Toppers practise daily", "Keep your streak going – one quick quiz now."});

        int n = p.getInt("nudgeN", 0);
        String[] m = msgs.get(n % msgs.size());
        JobAlerts.notifyChannel(c, JobAlerts.NUDGE_CHANNEL, 7400, m[0], m[1]);
        p.edit().putLong("lastNudge", now).putInt("nudgeN", n + 1).apply();
    }
}
