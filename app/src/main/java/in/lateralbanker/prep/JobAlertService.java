package in.lateralbanker.prep;

import android.app.job.JobParameters;
import android.app.job.JobService;

/** Background check for job alerts, run by Android's JobScheduler about every 4 hours (also after a restart). */
public class JobAlertService extends JobService {
    @Override
    public boolean onStartJob(final JobParameters params) {
        new Thread(() -> {
            boolean retry = false;
            try {
                JobAlerts.check(getApplicationContext());
            } catch (Exception e) {
                retry = true;            // no internet or a bad download: try again later
            }
            try {
                Engage.check(getApplicationContext());
            } catch (Exception e) {
                retry = true;            // no internet or a bad download: try again later
            }
            jobFinished(params, retry);
        }).start();
        return true;
    }

    @Override
    public boolean onStopJob(JobParameters params) {
        return true;
    }
}
