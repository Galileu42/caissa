package br.com.caissa.android;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.util.Base64;
import android.view.View;
import android.webkit.*;
import android.widget.TextView;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;
import java.io.*;
import java.net.HttpURLConnection;
import java.net.URL;
import java.security.SecureRandom;
import java.util.UUID;

public class MainActivity extends Activity {
    private static final int PICK = 101, SAVE = 102;
    private static final String ORIGIN = "http://127.0.0.1:8765";
    private static final String TOKEN = UUID.randomUUID().toString() + UUID.randomUUID();
    private static final Object START_LOCK = new Object();
    private static boolean started;
    private WebView web;
    private ValueCallback<Uri[]> fileCallback;
    private byte[] exportBytes;
    private String exportUrl;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        TextView loading = new TextView(this);
        loading.setText("CAISSA\nPreparando ambiente local…");
        loading.setTextSize(22);
        loading.setGravity(android.view.Gravity.CENTER);
        setContentView(loading);
        new Thread(() -> {
            try {
                synchronized (START_LOCK) {
                    if (!started) {
                        File core = new File(getFilesDir(), "core");
                        if (!core.isDirectory() && !core.mkdirs()) throw new IOException("Pasta indisponível");
                        for (String name : getAssets().list("caissa-core")) {
                            File target = new File(core, name), tmp = new File(core, name + ".tmp");
                            try (InputStream in = getAssets().open("caissa-core/" + name);
                                 OutputStream out = new FileOutputStream(tmp)) { copy(in, out); }
                            if (!tmp.renameTo(target)) throw new IOException("Falha ao instalar " + name);
                        }
                        if (!Python.isStarted()) Python.start(new AndroidPlatform(getApplicationContext()));
                        Python.getInstance().getModule("caissa_android").callAttr("start",
                            core.getAbsolutePath(), getApplicationInfo().nativeLibraryDir, TOKEN);
                        started = true;
                    }
                }
                runOnUiThread(() -> { if (!isDestroyed()) openCaissa(); });
            } catch (Exception e) {
                runOnUiThread(() -> loading.setText("Não foi possível iniciar o CAISSA.\n" + e.getMessage()));
            }
        }, "Caissa-start").start();
    }
    private static void copy(InputStream in, OutputStream out) throws IOException {
        byte[] bytes = new byte[65536]; int n;
        while ((n = in.read(bytes)) != -1) out.write(bytes, 0, n);
    }
    private boolean internal(Uri uri) {
        return "http".equals(uri.getScheme()) && "127.0.0.1".equals(uri.getHost())
            && uri.getPort() == 8765 && uri.getUserInfo() == null;
    }
    private void openCaissa() {
        web = new WebView(this);
        web.setOnApplyWindowInsetsListener((v, insets) -> {
            if (android.os.Build.VERSION.SDK_INT >= 30) {
                android.graphics.Insets area = insets.getInsets(android.view.WindowInsets.Type.systemBars());
                v.setPadding(area.left, area.top, area.right, area.bottom);
            }
            return insets;
        });
        setContentView(web);
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.getSettings().setAllowFileAccess(false);
        web.getSettings().setAllowContentAccess(true);
        web.getSettings().setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        web.getSettings().setSupportMultipleWindows(false);
        CookieManager cookies = CookieManager.getInstance();
        cookies.setAcceptCookie(true);
        cookies.setAcceptThirdPartyCookies(web, false);
        web.addJavascriptInterface(new ExportBridge(), "CaissaAndroid");
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest request) {
                return !internal(request.getUrl());
            }
            @Override public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest req) {
                Uri uri = req.getUrl();
                if (internal(uri) || "data".equals(uri.getScheme()) || "blob".equals(uri.getScheme())) return null;
                return new WebResourceResponse("text/plain", "UTF-8", new ByteArrayInputStream(new byte[0]));
            }
            @Override public void onPageFinished(WebView v, String url) {
                if (!internal(Uri.parse(url))) return;
                v.evaluateJavascript("(function(){if(window.caissaAndroidReady)return;window.caissaAndroidReady=true;"
                    + "const s=document.getElementById('updateStatus');if(s)s.textContent='Android: atualize instalando um novo APK.';"
                    + "['saveFeed','downloadUpdate','stageLocal','localUpdate','feed','checkUpdate'].forEach(id=>{let x=document.getElementById(id);if(x)x.disabled=true});"
                    + "document.addEventListener('click',function(e){const a=e.target.closest('a');if(!a||!a.href.startsWith('blob:')||!a.download)return;"
                    + "e.preventDefault();fetch(a.href).then(r=>r.blob()).then(b=>{if(b.size>16*1024*1024){alert('Arquivo acima de 16 MB; use a exportação de partidas filtradas.');return;}const f=new FileReader();f.onload=()=>CaissaAndroid.save(a.download,b.type||'application/octet-stream',f.result.split(',')[1]);f.readAsDataURL(b)}).catch(()=>alert('Falha ao exportar'));},true);})()", null);
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> callback, FileChooserParams params) {
                if (fileCallback != null) fileCallback.onReceiveValue(null);
                fileCallback = callback;
                try { startActivityForResult(params.createIntent(), PICK); return true; }
                catch (Exception e) { fileCallback = null; return false; }
            }
        });
        web.setDownloadListener((url, ua, disposition, mime, size) -> {
            Uri uri = Uri.parse(url);
            if (!internal(uri) || !"/api/library/export".equals(uri.getPath()) && !"/api/library/game.pgn".equals(uri.getPath())) return;
            if (exportBytes != null || exportUrl != null) return;
            exportUrl = url;
            launchSave("caissa-partidas.pgn", "application/x-chess-pgn");
        });
        cookies.setCookie(ORIGIN, "caissa_session=" + TOKEN + "; Path=/; HttpOnly; SameSite=Strict", ok -> {
            if (Boolean.TRUE.equals(ok)) web.loadUrl(ORIGIN + "/");
        });
    }
    private class ExportBridge {
        @JavascriptInterface public void save(String name, String mime, String encoded) {
            if (encoded == null || encoded.length() > 23 * 1024 * 1024) return;
            runOnUiThread(() -> {
                if (web == null || !internal(Uri.parse(web.getUrl())) || exportUrl != null || exportBytes != null) return;
                try {
                    exportBytes = Base64.decode(encoded, Base64.DEFAULT);
                    launchSave(name, mime);
                } catch (Exception e) { exportBytes = null; notice("Falha ao preparar exportação."); }
            });
        }
    }
    private void launchSave(String name, String mime) {
        try {
            Intent i = new Intent(Intent.ACTION_CREATE_DOCUMENT);
            i.addCategory(Intent.CATEGORY_OPENABLE);
            i.setType(mime == null || mime.isEmpty() ? "application/octet-stream" : mime);
            i.putExtra(Intent.EXTRA_TITLE, name.replaceAll("[^a-zA-Z0-9._-]", "_"));
            startActivityForResult(i, SAVE);
        } catch (Exception e) { exportBytes = null; exportUrl = null; notice("Não foi possível abrir o seletor de arquivos."); }
    }
    private void notice(String message) {
        runOnUiThread(() -> android.widget.Toast.makeText(this, message, android.widget.Toast.LENGTH_LONG).show());
    }
    @Override protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (request == PICK && fileCallback != null) {
            fileCallback.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(result, data));
            fileCallback = null;
        }
        if (request == SAVE) {
            byte[] bytes = exportBytes; String url = exportUrl;
            exportBytes = null; exportUrl = null;
            if (result != RESULT_OK || data == null || data.getData() == null) return;
            Uri target = data.getData();
            new Thread(() -> {
                HttpURLConnection c = null;
                try (OutputStream out = getContentResolver().openOutputStream(target)) {
                    if (out == null) throw new IOException("Destino indisponível");
                    if (bytes != null) out.write(bytes);
                    else if (url != null) {
                        c = (HttpURLConnection)new URL(url).openConnection();
                        c.setInstanceFollowRedirects(false);
                        c.setConnectTimeout(15000); c.setReadTimeout(180000);
                        c.setRequestProperty("Cookie", "caissa_session=" + TOKEN);
                        if (c.getResponseCode() != 200) throw new IOException("HTTP " + c.getResponseCode());
                        try (InputStream in = c.getInputStream()) { copy(in, out); }
                    }
                    notice("Arquivo exportado.");
                } catch (Exception e) { notice("Falha ao exportar: " + e.getMessage()); }
                finally { if (c != null) c.disconnect(); }
            }, "Caissa-export").start();
        }
    }
    @Override public void onBackPressed() {
        if (web == null) { super.onBackPressed(); return; }
        web.evaluateJavascript("window.caissaAndroidBack ? window.caissaAndroidBack() : false", result -> {
            if ("true".equals(result)) return;
            if (web != null && web.canGoBack()) web.goBack(); else super.onBackPressed();
        });
    }
    @Override protected void onDestroy() {
        if (fileCallback != null) fileCallback.onReceiveValue(null);
        if (web != null) { web.removeJavascriptInterface("CaissaAndroid"); web.destroy(); web = null; }
        super.onDestroy();
    }
}
