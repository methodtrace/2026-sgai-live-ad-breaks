package org.sgaiconformance.probe;

import android.app.Activity;
import android.graphics.Bitmap;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.view.Choreographer;
import android.view.TextureView;
import android.view.View;
import android.view.WindowManager;
import androidx.annotation.Nullable;
import androidx.media3.common.C;
import androidx.media3.common.MediaItem;
import androidx.media3.common.Metadata;
import androidx.media3.common.PlaybackException;
import androidx.media3.common.Player;
import androidx.media3.common.Timeline;
import androidx.media3.common.util.UnstableApi;
import androidx.media3.exoplayer.ExoPlayer;
import androidx.media3.exoplayer.analytics.AnalyticsListener;
import androidx.media3.exoplayer.hls.HlsInterstitialsAdsLoader;
import androidx.media3.exoplayer.source.DefaultMediaSourceFactory;
import androidx.media3.exoplayer.source.LoadEventInfo;
import androidx.media3.exoplayer.source.MediaLoadData;
import androidx.media3.exoplayer.video.VideoFrameMetadataListener;
import androidx.media3.common.AdPlaybackState;
import androidx.media3.ui.PlayerView;
import java.io.File;
import java.io.FileWriter;
import java.io.IOException;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * Media3 probe: plays one stream for a fixed time and writes a JSON trace in the format of
 * code/harness/run.js (events, samples every 500 ms with playhead, ad state, program date-time and the
 * colour of the presented frame, and every load the player made).
 *
 * <p>Start: adb shell am start -n org.sgaiconformance.probe/.MainActivity --es url URL --es sid SID
 * --ei secs N --es kind hls|dash. Trace: files/SID.json in the app's external files directory; the
 * activity writes it and finishes after N seconds.
 */
@UnstableApi
public final class MainActivity extends Activity {

  private final Handler handler = new Handler(Looper.getMainLooper());
  private final JSONArray events = new JSONArray();
  private final JSONArray samples = new JSONArray();
  private final JSONArray net = new JSONArray();
  private long t0;
  private long wall0;
  private ExoPlayer player;
  private HlsInterstitialsAdsLoader adsLoader;
  private PlayerView playerView;
  private String url, sid, kind;
  private JSONArray acts = new JSONArray();
  private boolean actsScheduled = false;
  private boolean again = false;   // --ez again true: 1 s after a player error the app calls prepare() again, as Media3 asks an app to do
  private int secs;
  // --es mode frames: the break tests (code/breaks). Every display frame is read from the video surface and its printed code decoded.
  private boolean frames = false;
  private final JSONArray coded = new JSONArray();      // [ms, 0, 1, program, frame], one entry per change of picture
  private final JSONArray released = new JSONArray();   // [ms, media time ms] of every frame the renderer released, a cross-check
  private final VideoFrameMetadataListener frameListener = (ptUs, releaseNs, format, mediaFormat) -> { synchronized (released) { released.put(new JSONArray().put(t()).put(ptUs / 1000)); } };
  private int ticks = 0, lastP = -9, lastN = -9;
  private long grabNanos = 0;
  private Bitmap grab;

  private long t() { return SystemClock.elapsedRealtime() - t0; }

  private void ev(String src, String type, @Nullable JSONObject data) {
    try {
      JSONObject e = new JSONObject();
      e.put("t", t()); e.put("src", src); e.put("type", type); e.put("data", data == null ? JSONObject.NULL : data);
      events.put(e);
    } catch (JSONException ignored) { }
  }

  private static JSONObject obj(Object... kv) {
    JSONObject o = new JSONObject();
    try { for (int i = 0; i + 1 < kv.length; i += 2) o.put((String) kv[i], kv[i + 1] == null ? JSONObject.NULL : kv[i + 1]); }
    catch (JSONException ignored) { }
    return o;
  }

  @Override
  protected void onCreate(Bundle savedInstanceState) {
    super.onCreate(savedInstanceState);
    getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
    setContentView(R.layout.activity_main);
    playerView = findViewById(R.id.player_view);
    url = getIntent().getStringExtra("url");
    sid = getIntent().getStringExtra("sid");
    kind = getIntent().getStringExtra("kind");
    secs = getIntent().getIntExtra("secs", 45);
    if (url == null) { finish(); return; }
    again = getIntent().getBooleanExtra("again", false);
    frames = "frames".equals(getIntent().getStringExtra("mode"));
    try { String a = getIntent().getStringExtra("act"); if (a != null) acts = new JSONArray(a); } catch (JSONException ignored) { }
    if (sid == null) sid = "probe-" + System.currentTimeMillis();
    if (kind == null) kind = url.contains(".mpd") ? "dash" : "hls";
    t0 = SystemClock.elapsedRealtime();
    wall0 = System.currentTimeMillis();

    adsLoader = new HlsInterstitialsAdsLoader(this);
    adsLoader.addListener(new AdsListener());
    ExoPlayer.Builder b = new ExoPlayer.Builder(this);
    if (kind.equals("hls")) {
      b.setMediaSourceFactory(new HlsInterstitialsAdsLoader.AdsMediaSourceFactory(adsLoader, playerView, this));
    } else {
      b.setMediaSourceFactory(new DefaultMediaSourceFactory(this));
    }
    player = b.build();
    adsLoader.setPlayer(player);
    playerView.setPlayer(player);
    player.addListener(new PlayerListener());
    player.addAnalyticsListener(new NetListener());
    MediaItem.Builder mi = new MediaItem.Builder().setUri(Uri.parse(url));
    if (kind.equals("hls")) {
      mi.setAdsConfiguration(new MediaItem.AdsConfiguration.Builder(Uri.parse("hls://interstitials")).setAdsId(sid).build());
    }
    player.setMediaItem(mi.build());
    player.prepare();
    player.setPlayWhenReady(true);
    ev("page", "loaded", obj("player", "media3", "version", androidx.media3.common.MediaLibraryInfo.VERSION, "kind", kind));
    if (frames) {
      player.setVideoFrameMetadataListener(frameListener);
      grab = Bitmap.createBitmap(160, 90, Bitmap.Config.ARGB_8888);
      Choreographer.getInstance().postFrameCallback(reader);
    }
    handler.postDelayed(sampler, 500);
    handler.postDelayed(this::finishRun, secs * 1000L);
  }

  private final Choreographer.FrameCallback reader = new Choreographer.FrameCallback() {
    @Override public void doFrame(long now) {
      if (player == null) return;
      Choreographer.getInstance().postFrameCallback(this);
      View v = playerView.getVideoSurfaceView();
      if (!(v instanceof TextureView) || !((TextureView) v).isAvailable()) return;
      long a = System.nanoTime();
      ((TextureView) v).getBitmap(grab);
      ticks++;
      int[] row = new int[160];
      grab.getPixels(row, 0, 160, 0, 5, 160, 1);
      grabNanos += System.nanoTime() - a;
      int p = 0, n = 0, ones = 0; int[] b = new int[20];
      for (int i = 0; i < 20; i++) b[i] = ((row[i * 8 + 4] >> 16) & 0xff) > 128 ? 1 : 0;
      for (int i = 2; i < 19; i++) { ones += b[i]; if (i < 5) p = p * 2 + b[i]; else n = n * 2 + b[i]; }
      if (b[0] != 1 || b[1] != 0) { p = -1; n = 0; } else if (ones % 2 != b[19]) { p = -2; n = 0; }
      if (p == lastP && n == lastN) return;
      lastP = p; lastN = n;
      coded.put(new JSONArray().put(t()).put(0).put(playerView.isShown() ? 1 : 0).put(p).put(n));
    }
  };

  private final Runnable sampler = new Runnable() {
    @Override public void run() {
      sample();
      handler.postDelayed(this, 500);
    }
  };

  private void sample() {
    if (player == null) return;
    try {
      JSONObject s = new JSONObject();
      s.put("t", t());
      s.put("wall", wall0 + t());
      s.put("ct", player.getCurrentPosition() / 1000.0);
      s.put("paused", !player.isPlaying());
      s.put("rs", player.getPlaybackState());
      long pdt = C.TIME_UNSET;
      Timeline tl = player.getCurrentTimeline();
      if (!tl.isEmpty()) {
        Timeline.Window w = tl.getWindow(player.getCurrentMediaItemIndex(), new Timeline.Window());
        if (w.windowStartTimeMs != C.TIME_UNSET) pdt = w.windowStartTimeMs + player.getContentPosition();
      }
      JSONObject extra = new JSONObject();
      extra.put("inBreak", player.isPlayingAd());
      extra.put("adGroup", player.getCurrentAdGroupIndex());
      extra.put("adIndex", player.getCurrentAdIndexInAdGroup());
      extra.put("primaryCT", player.getContentPosition() / 1000.0);
      extra.put("pdt", pdt == C.TIME_UNSET ? JSONObject.NULL : pdt / 1000.0);
      s.put("extra", extra);
      JSONArray px = new JSONArray();
      View v = playerView.getVideoSurfaceView();
      if (v instanceof TextureView && ((TextureView) v).isAvailable()) {
        Bitmap bm = ((TextureView) v).getBitmap(16, 9);
        if (bm != null) {
          int c = bm.getPixel(1, 1);
          px.put(obj("c", new JSONArray().put((c >> 16) & 0xff).put((c >> 8) & 0xff).put(c & 0xff), "paused", !player.isPlaying(), "shown", true));
          bm.recycle();
        }
      }
      s.put("px", px);
      samples.put(s);
    } catch (JSONException ignored) { }
  }

  private void finishRun() {
    handler.removeCallbacks(sampler);
    if (frames) {   // the playback thread still adds to `released`: stop it, then write a copy
      Choreographer.getInstance().removeFrameCallback(reader);
      player.clearVideoFrameMetadataListener(frameListener);
    }
    sample();
    try {
      JSONObject out = new JSONObject();
      out.put("player", "media3");
      out.put("src", url);
      out.put("secs", secs);
      out.put("start", new java.text.SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss.SSS'Z'", java.util.Locale.US) {{ setTimeZone(java.util.TimeZone.getTimeZone("UTC")); }}.format(new java.util.Date(wall0)));
      out.put("ua", "Android " + android.os.Build.VERSION.RELEASE + " API " + android.os.Build.VERSION.SDK_INT + " " + android.os.Build.MODEL + " " + android.os.Build.SUPPORTED_ABIS[0]);
      out.put("act", new JSONArray());
      out.put("events", events);
      out.put("samples", samples);
      out.put("net", net);
      if (frames) {
        out.put("F", coded); out.put("version", androidx.media3.common.MediaLibraryInfo.VERSION);
        synchronized (released) { out.put("released", new JSONArray(released.toString())); }
        out.put("reader", obj("ticks", ticks, "meanGrabMs", ticks == 0 ? 0 : grabNanos / 1e6 / ticks));
      }
      out.put("bodies", new JSONArray());
      out.put("console", new JSONArray());
      File f = new File(getExternalFilesDir(null), sid + ".json");
      try (FileWriter w = new FileWriter(f)) { w.write(out.toString()); }
      try (FileWriter w = new FileWriter(new File(getExternalFilesDir(null), sid + ".done"))) { w.write("ok"); }
    } catch (JSONException | IOException e) {
      android.util.Log.e("sgaic", "write failed", e);
    }
    if (player != null) { player.release(); player = null; }
    if (adsLoader != null) { adsLoader.release(); adsLoader = null; }
    finish();
  }

  private final class PlayerListener implements Player.Listener {
    @Override public void onPlaybackStateChanged(int state) { ev("player", "state", obj("state", state)); }
    @Override public void onIsPlayingChanged(boolean isPlaying) {
      ev("video", isPlaying ? "playing" : "pause", obj("ct", player.getCurrentPosition() / 1000.0));
      // scripted seeks, [[ms after first playing, "seek", content seconds], ...], as in code/harness/player.html
      if (isPlaying && !actsScheduled) {
        actsScheduled = true;
        for (int i = 0; i < acts.length(); i++) {
          JSONArray a = acts.optJSONArray(i);
          if (a == null || !"seek".equals(a.optString(1))) continue;
          final double x = a.optDouble(2);
          handler.postDelayed(() -> { if (player != null) { ev("page", "action", obj("kind", "seek", "x", x)); player.seekTo((long) (x * 1000)); } }, a.optLong(0));
        }
      }
    }
    @Override public void onPositionDiscontinuity(Player.PositionInfo o, Player.PositionInfo n, int reason) {
      ev("player", "discontinuity", obj("reason", reason, "oldPos", o.positionMs / 1000.0, "newPos", n.positionMs / 1000.0,
          "oldAdGroup", o.adGroupIndex, "newAdGroup", n.adGroupIndex, "newAdIndex", n.adIndexInAdGroup));
      if (n.adGroupIndex != C.INDEX_UNSET && o.adGroupIndex == C.INDEX_UNSET) ev("ads", "AD_BREAK_STARTED", obj("group", n.adGroupIndex));
      if (n.adGroupIndex == C.INDEX_UNSET && o.adGroupIndex != C.INDEX_UNSET) ev("ads", "AD_BREAK_ENDED", obj("group", o.adGroupIndex));
    }
    @Override public void onPlayerError(PlaybackException error) {
      ev("player", "error", obj("code", error.getErrorCodeName(), "msg", String.valueOf(error.getMessage())));
      if (!again) return;
      handler.postDelayed(() -> {
        if (player == null) return;
        ev("ads", "recover", null);
        if (error.errorCode == PlaybackException.ERROR_CODE_BEHIND_LIVE_WINDOW) player.seekToDefaultPosition();
        player.prepare();
      }, 1000);
    }
    @Override public void onMetadata(Metadata metadata) { ev("player", "metadata", obj("m", metadata.toString())); }
  }

  private final class AdsListener implements HlsInterstitialsAdsLoader.Listener {
    @Override public void onAssetListLoadStarted(MediaItem m, Object adsId, int g, int i) { ev("ads", "assetListLoadStarted", obj("group", g, "index", i)); }
    @Override public void onAssetListLoadCompleted(MediaItem m, Object adsId, int g, int i, HlsInterstitialsAdsLoader.AssetList al, JSONObject raw) { ev("ads", "assetListLoadCompleted", obj("group", g, "index", i)); }
    @Override public void onAssetListLoadFailed(MediaItem m, Object adsId, int g, int i, @Nullable IOException e, boolean cancelled) { ev("ads", "assetListLoadFailed", obj("group", g, "index", i, "err", String.valueOf(e), "cancelled", cancelled)); }
    @Override public void onPrepareError(MediaItem m, Object adsId, int g, int i, IOException e) { ev("ads", "AD_ERROR", obj("group", g, "index", i, "err", String.valueOf(e))); }
    @Override public void onAdStarted(MediaItem m, Object adsId, int g, int i) { ev("ads", "AD_STARTED", obj("group", g, "index", i)); }
    @Override public void onAdSkipped(MediaItem m, Object adsId, int g, int i) { ev("ads", "AD_SKIPPED", obj("group", g, "index", i)); }
    @Override public void onAdCompleted(MediaItem m, Object adsId, int g, int i) { ev("ads", "AD_COMPLETE", obj("group", g, "index", i)); }
  }

  private final class NetListener implements AnalyticsListener {
    @Override public void onLoadStarted(EventTime et, LoadEventInfo info, MediaLoadData data, int retryCount) {
      try { net.put(new JSONObject().put("t", t()).put("url", info.dataSpec.uri.toString()).put("ev", "req")); } catch (JSONException ignored) { }
    }
    @Override public void onLoadCompleted(EventTime et, LoadEventInfo info, MediaLoadData data) {
      try { net.put(new JSONObject().put("t", t()).put("url", info.uri.toString()).put("ev", "resp").put("status", 200)); } catch (JSONException ignored) { }
    }
    @Override public void onLoadError(EventTime et, LoadEventInfo info, MediaLoadData data, IOException e, boolean cancelled) {
      try { net.put(new JSONObject().put("t", t()).put("url", info.uri.toString()).put("ev", "fail").put("err", String.valueOf(e))); } catch (JSONException ignored) { }
    }
  }

  @Override protected void onDestroy() {
    handler.removeCallbacksAndMessages(null);
    if (player != null) player.release();
    if (adsLoader != null) adsLoader.release();
    super.onDestroy();
  }
}
