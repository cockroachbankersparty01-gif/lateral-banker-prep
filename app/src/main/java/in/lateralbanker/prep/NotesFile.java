package in.lateralbanker.prep;

import android.annotation.TargetApi;
import android.app.Activity;
import android.content.ContentResolver;
import android.content.ContentUris;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.database.Cursor;
import android.net.Uri;
import android.os.Build;
import android.os.Environment;
import android.provider.MediaStore;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

import javax.crypto.Cipher;
import javax.crypto.CipherInputStream;
import javax.crypto.spec.IvParameterSpec;
import javax.crypto.spec.SecretKeySpec;

/** The "Detailed Banking Notes 2026" PDF that ships inside the app: decrypted only into the app's private cache for the in-app reader; it cannot be saved or shared. */
final class NotesFile {

    static final String ASSET = "notes/banking-notes-2026.bin";   // encrypted; readable only inside the app
    static final String TOC_ASSET = "notes/banking-notes-2026.json";
    static final String FILE_NAME = "Lateral-Banker-Prep-Banking-Notes-2026.pdf";
    static final String FOLDER = "Lateral Banker Prep";
    static final String PREFS = "notes";
    static final int REQ_SAVE = 4107;

    private NotesFile() { }

    private static final byte[] KA = {10,-107,-115,86,124,-12,11,-108,10,119,-119,24,41,104,16,79};
    private static final byte[] KB = {100,5,35,-57,-60,-32,-80,64,-53,-26,-33,49,-72,-25,104,24};
    private static byte[] k() { byte[] r = new byte[16]; for (int i = 0; i < 16; i++) r[i] = (byte) (KA[i] ^ KB[i]); return r; }

    /** PdfRenderer needs a real file, so the PDF is copied once from the app into its cache (again after an app update). */
    static File cachedCopy(Context c) throws IOException {
        File f = new File(c.getCacheDir(), "banking-notes-2026.pdf");
        long installed = 0;
        try {
            installed = c.getPackageManager().getPackageInfo(c.getPackageName(), 0).lastUpdateTime;
        } catch (Exception ignored) { }
        if (!f.exists() || f.length() == 0 || f.lastModified() < installed) {
            File tmp = new File(c.getCacheDir(), "banking-notes-2026.tmp");
            try (InputStream raw = c.getAssets().open(ASSET); OutputStream out = new FileOutputStream(tmp)) {
                byte[] iv = new byte[16];
                int n = 0;
                while (n < 16) { int r = raw.read(iv, n, 16 - n); if (r < 0) throw new IOException("bad notes file"); n += r; }
                try {
                    Cipher ci = Cipher.getInstance("AES/CTR/NoPadding");
                    ci.init(Cipher.DECRYPT_MODE, new SecretKeySpec(k(), "AES"), new IvParameterSpec(iv));
                    copy(new CipherInputStream(raw, ci), out);
                } catch (java.security.GeneralSecurityException e) {
                    throw new IOException(e);
                }
            }
            if (f.exists() && !f.delete()) throw new IOException("old copy locked");
            if (!tmp.renameTo(f)) throw new IOException("rename failed");
        }
        return f;
    }

    /** Chapters and sections with their page index (0-based), written when the PDF is built. */
    static JSONArray toc(Context c) {
        try (InputStream in = c.getAssets().open(TOC_ASSET)) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            copy(in, out);
            return new JSONObject(out.toString("UTF-8")).getJSONArray("toc");
        } catch (Exception e) {
            return new JSONArray();
        }
    }

    /** Last page read (0-based), or -1 if the notes were never opened. */
    static int lastPage(Context c) {
        return c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getInt("last", -1);
    }

    static void setLastPage(Context c, int page) {
        c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().putInt("last", page).apply();
    }

    private static void copy(InputStream in, OutputStream out) throws IOException {
        byte[] buf = new byte[65536];
        int n;
        while ((n = in.read(buf)) > 0) out.write(buf, 0, n);
        out.flush();
    }
}
