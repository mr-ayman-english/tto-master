package com.aminuteofenglish.ttomaster;

import android.app.Activity;
import android.graphics.Color;
import android.os.Bundle;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import java.io.ByteArrayInputStream;
import java.io.InputStream;
import java.util.HashMap;

/**
 * The app is the site. Everything ships in assets/www and is served over a real https origin
 * (appassets.androidplatform.net) so fetch(), localStorage and the service worker behave exactly
 * as they do on the web. Nothing is loaded from the network.
 */
public class MainActivity extends Activity {

    private static final String ORIGIN = "https://appassets.androidplatform.net";
    private WebView web;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        web = new WebView(this);
        web.setBackgroundColor(Color.parseColor("#6B1220"));
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        web.setWebViewClient(new AssetClient());
        web.loadUrl(ORIGIN + "/index.html");
        setContentView(web);
    }

    @Override
    public void onBackPressed() {
        if (web.canGoBack()) web.goBack(); else super.onBackPressed();
    }

    private class AssetClient extends WebViewClient {
        @Override
        public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest req) {
            if (!ORIGIN.equals(req.getUrl().getScheme() + "://" + req.getUrl().getHost())) return null;
            String path = req.getUrl().getPath();
            if (path == null || path.equals("/")) path = "/index.html";
            String asset = "www" + path;
            try {
                InputStream in = getAssets().open(asset);
                HashMap<String, String> headers = new HashMap<String, String>();
                String range = req.getRequestHeaders().get("Range");
                if (range != null && range.startsWith("bytes=")) {
                    // PDF.js asks for byte ranges; answer them honestly, or the reader sees a file
                    // twice its real length and refuses to open the book.
                    long total = in.available();
                    String spec = range.substring(6);
                    int dash = spec.indexOf('-');
                    long start = Long.parseLong(spec.substring(0, dash).trim());
                    long end = dash + 1 < spec.length()
                            ? Long.parseLong(spec.substring(dash + 1).trim()) : total - 1;
                    if (end >= total) end = total - 1;
                    long skipped = 0;
                    while (skipped < start) skipped += in.skip(start - skipped);
                    headers.put("Content-Range", "bytes " + start + "-" + end + "/" + total);
                    headers.put("Accept-Ranges", "bytes");
                    headers.put("Content-Length", String.valueOf(end - start + 1));
                    WebResourceResponse r = new WebResourceResponse(mimeOf(asset), null, in);
                    r.setStatusCodeAndReasonPhrase(206, "Partial Content");
                    r.setResponseHeaders(headers);
                    return r;
                }
                headers.put("Accept-Ranges", "bytes");
                return new WebResourceResponse(mimeOf(asset), null, 200, "OK", headers, in);
            } catch (Exception e) {
                return new WebResourceResponse("text/plain", "utf-8", 404, "Not Found",
                        new HashMap<String, String>(), new ByteArrayInputStream(new byte[0]));
            }
        }
    }

    private static String mimeOf(String p) {
        String s = p.toLowerCase();
        if (s.endsWith(".html")) return "text/html";
        if (s.endsWith(".js")) return "application/javascript";
        if (s.endsWith(".css")) return "text/css";
        if (s.endsWith(".json")) return "application/json";
        if (s.endsWith(".png")) return "image/png";
        if (s.endsWith(".jpg") || s.endsWith(".jpeg")) return "image/jpeg";
        if (s.endsWith(".mp3")) return "audio/mpeg";
        if (s.endsWith(".pdf")) return "application/pdf";
        if (s.endsWith(".webmanifest")) return "application/manifest+json";
        return "application/octet-stream";
    }
}
