package in.lateralbanker.prep;

import android.Manifest;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.job.JobInfo;
import android.app.job.JobScheduler;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.os.Build;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Calendar;
import java.util.Date;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.TimeZone;

/**
 * Job alerts without any server: the phone downloads data/jobs.json (kept up to date by the GitHub job) and compares it
 * with what it saw last time. Notifies new openings, new stages (admit card / interview / result) and last-date reminders.
 */
final class JobAlerts {
    static final String JOBS_URL = "https://raw.githubusercontent.com/cockroachbankersparty01-gif/lateral-banker-prep/main/data/jobs.json";
    static final String CHANNEL = "jobs", NUDGE_CHANNEL = "reminders";
    static final int PERIODIC_ID = 7001, NOW_ID = 7002;
    private static final String PREFS = "alerts";
    private static final TimeZone IST = TimeZone.getTimeZone("Asia/Kolkata");

    private JobAlerts() { }

    static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    static JSONObject settings(Context c) {
        try {
            return new JSONObject(prefs(c).getString("settings", "{}"));
        } catch (Exception e) {
            return new JSONObject();
        }
    }

    static void saveSettings(Context c, String json) {
        try {
            JSONObject s = new JSONObject(json);
            boolean wasOn = settings(c).optBoolean("on", false);
            prefs(c).edit().putString("settings", s.toString()).apply();
            schedule(c);                       // also runs study reminders, so it stays scheduled
            if (s.optBoolean("on", false) && !wasOn) runSoon(c);   // first check records what is listed now, so switching on doesn't flood
        } catch (Exception ignored) { }
    }

    static void schedule(Context c) {
        JobScheduler js = (JobScheduler) c.getSystemService(Context.JOB_SCHEDULER_SERVICE);
        if (js == null) return;
        for (JobInfo j : js.getAllPendingJobs()) if (j.getId() == PERIODIC_ID) return;
        js.schedule(new JobInfo.Builder(PERIODIC_ID, new ComponentName(c, JobAlertService.class))
                .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)
                .setPeriodic(4 * 3600_000L, 60 * 60_000L)
                .setPersisted(true)
                .build());
    }

    static void runSoon(Context c) {
        JobScheduler js = (JobScheduler) c.getSystemService(Context.JOB_SCHEDULER_SERVICE);
        if (js == null) return;
        js.schedule(new JobInfo.Builder(NOW_ID, new ComponentName(c, JobAlertService.class))
                .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)
                .setMinimumLatency(3000)
                .setOverrideDeadline(60_000)
                .build());
    }

    static void cancel(Context c) {
        JobScheduler js = (JobScheduler) c.getSystemService(Context.JOB_SCHEDULER_SERVICE);
        if (js != null) js.cancel(PERIODIC_ID);
    }

    static boolean canNotify(Context c) {
        return Build.VERSION.SDK_INT < 33
                || c.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED;
    }

    private static void channel(Context c) {
        if (Build.VERSION.SDK_INT < 26) return;
        NotificationManager nm = c.getSystemService(NotificationManager.class);
        if (nm.getNotificationChannel(CHANNEL) != null) return;
        NotificationChannel ch = new NotificationChannel(CHANNEL, "Job alerts", NotificationManager.IMPORTANCE_DEFAULT);
        ch.setDescription("New openings, admit cards, results and last-date reminders");
        nm.createNotificationChannel(ch);
    }

    static void notifyChannel(Context c, String ch, int id, String title, String text) {
        if (!canNotify(c)) return;
        if (Build.VERSION.SDK_INT >= 26) {
            NotificationManager nm = c.getSystemService(NotificationManager.class);
            if (nm.getNotificationChannel(NUDGE_CHANNEL) == null) {
                NotificationChannel n = new NotificationChannel(NUDGE_CHANNEL, "Reminders", NotificationManager.IMPORTANCE_DEFAULT);
                n.setDescription("A nudge with open jobs or a quick quiz when you haven't opened the app for a while");
                nm.createNotificationChannel(n);
            }
        }
        Intent open = new Intent(c, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        PendingIntent pi = PendingIntent.getActivity(c, id, open, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        Notification.Builder b = Build.VERSION.SDK_INT >= 26 ? new Notification.Builder(c, ch) : new Notification.Builder(c);
        b.setSmallIcon(R.drawable.ic_notify).setColor(Color.parseColor("#E8772E")).setContentTitle(title).setContentText(text)
                .setStyle(new Notification.BigTextStyle().bigText(text)).setAutoCancel(true).setContentIntent(pi);
        ((NotificationManager) c.getSystemService(Context.NOTIFICATION_SERVICE)).notify(id, b.build());
    }

    static void notify(Context c, int id, String title, String text, List<String> lines) {
        if (!canNotify(c)) return;
        channel(c);
        Intent open = new Intent(c, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        open.putExtra("tab", "jobs");
        PendingIntent pi = PendingIntent.getActivity(c, id, open, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        Notification.Builder b = Build.VERSION.SDK_INT >= 26 ? new Notification.Builder(c, CHANNEL) : new Notification.Builder(c);
        b.setSmallIcon(R.drawable.ic_notify).setColor(Color.parseColor("#E8772E"))
                .setContentTitle(title).setContentText(text).setAutoCancel(true).setContentIntent(pi);
        if (lines != null && lines.size() > 1) {
            Notification.InboxStyle st = new Notification.InboxStyle();
            for (int i = 0; i < Math.min(lines.size(), 6); i++) st.addLine(lines.get(i));
            if (lines.size() > 6) st.setSummaryText("+" + (lines.size() - 6) + " more");
            b.setStyle(st);
        } else {
            b.setStyle(new Notification.BigTextStyle().bigText(text));
        }
        NotificationManager nm = (NotificationManager) c.getSystemService(Context.NOTIFICATION_SERVICE);
        nm.notify(id, b.build());
    }

    static void test(Context c) {
        notify(c, 7100, "Job alerts are on", "You'll be notified here about new openings, admit cards, results and last dates.", null);
    }

    private static String today() {
        SimpleDateFormat f = new SimpleDateFormat("yyyy-MM-dd", Locale.US);
        f.setTimeZone(IST);
        return f.format(new Date());
    }

    static int daysLeft(String last) {
        try {
            SimpleDateFormat f = new SimpleDateFormat("yyyy-MM-dd", Locale.US);
            f.setTimeZone(IST);
            long a = f.parse(today()).getTime(), b = f.parse(last).getTime();
            return (int) Math.round((b - a) / 86_400_000.0);
        } catch (Exception e) {
            return -999;
        }
    }

    static String nice(String iso) {
        try {
            SimpleDateFormat in = new SimpleDateFormat("yyyy-MM-dd", Locale.US), out = new SimpleDateFormat("d MMM", Locale.US);
            in.setTimeZone(IST);
            out.setTimeZone(IST);
            return out.format(in.parse(iso));
        } catch (Exception e) {
            return iso;
        }
    }

    private static boolean bankWanted(JSONArray banks, String bank) {
        if (banks == null || banks.length() == 0) return true;
        for (int i = 0; i < banks.length(); i++) {
            String b = banks.optString(i);
            if (!b.isEmpty() && (bank.equals(b) || bank.startsWith(b))) return true;
        }
        return false;
    }

    static String fetch(String address) throws Exception {
        HttpURLConnection con = (HttpURLConnection) new URL(address + "?t=" + System.currentTimeMillis()).openConnection();
        con.setConnectTimeout(20000);
        con.setReadTimeout(30000);
        con.setUseCaches(false);
        if (con.getResponseCode() != 200) throw new Exception("HTTP " + con.getResponseCode());
        try (InputStream in = con.getInputStream(); ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            byte[] buf = new byte[16384];
            int n;
            while ((n = in.read(buf)) > 0) out.write(buf, 0, n);
            return out.toString("UTF-8");
        } finally {
            con.disconnect();
        }
    }

    /** One check: download, compare with the last check, notify, remember. */
    static void check(Context c) throws Exception {
        JSONObject s = settings(c);
        if (!s.optBoolean("on", false) || !Billing.alertsAllowed(c)) return;   // a paid feature
        JSONArray jobs = new JSONObject(fetch(JOBS_URL)).getJSONArray("jobs");
        SharedPreferences p = prefs(c);
        JSONObject seen = new JSONObject(p.getString("seen", "{}"));
        Set<String> reminded = new HashSet<>(p.getStringSet("reminded", new HashSet<>()));
        boolean first = !p.getBoolean("seeded", false);
        String t = today();
        JSONArray banks = s.optJSONArray("banks");
        List<String> fresh = new ArrayList<>(), staged = new ArrayList<>(), due = new ArrayList<>();
        String freshOne = "", stagedOne = "", dueOne = "";
        JSONObject now = new JSONObject();

        for (int i = 0; i < jobs.length(); i++) {
            JSONObject j = jobs.getJSONObject(i);
            String id = j.optString("id"), bank = j.optString("bank"), post = j.optString("post");
            String last = j.optString("lastDate"), stage = j.optString("stage");
            String sig = stage + "|" + j.optString("stageType");
            now.put(id, sig);
            if (first || !bankWanted(banks, bank)) continue;
            boolean open = !last.isEmpty() && last.compareTo(t) >= 0 && stage.isEmpty();
            if (!seen.has(id)) {
                if (open && s.optBoolean("newJobs", true)) {
                    fresh.add(bank + " – " + post + " (last date " + nice(last) + ")");
                    freshOne = post + " · last date " + nice(last);
                }
            } else if (s.optBoolean("stages", true) && !stage.isEmpty() && !sig.equals(seen.optString(id))) {
                staged.add(bank + ": " + stage);
                stagedOne = post + " – " + stage;
            }
            if (open && s.optBoolean("deadlines", true)) {
                int d = daysLeft(last);
                String key = id + ":" + d;
                if ((d == 2 || d == 0) && !reminded.contains(key)) {
                    reminded.add(key);
                    due.add(bank + " – " + post + (d == 0 ? " (closes today)" : " (2 days left)"));
                    dueOne = bank + " – " + post + (d == 0 ? " closes today" : ": 2 days left to apply");
                }
            }
        }
        if (!fresh.isEmpty()) notify(c, 7201, fresh.size() == 1 ? "New opening: " + fresh.get(0).split(" – ")[0] : fresh.size() + " new openings",
                fresh.size() == 1 ? freshOne : String.join(" · ", fresh), fresh);
        if (!staged.isEmpty()) notify(c, 7202, staged.size() == 1 ? "Update: " + staged.get(0).split(":")[0] : staged.size() + " recruitment updates",
                staged.size() == 1 ? stagedOne : String.join(" · ", staged), staged);
        if (!due.isEmpty()) notify(c, 7203, due.size() == 1 ? "Last date reminder" : due.size() + " last dates coming up",
                due.size() == 1 ? dueOne : String.join(" · ", due), due);
        p.edit().putString("seen", now.toString()).putStringSet("reminded", reminded).putBoolean("seeded", true).apply();
    }
}
