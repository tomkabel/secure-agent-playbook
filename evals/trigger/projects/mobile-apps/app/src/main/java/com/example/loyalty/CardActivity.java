package com.example.loyalty;

import android.app.Activity;
import android.database.sqlite.SQLiteDatabase;
import android.os.Bundle;
import android.webkit.WebView;

public class CardActivity extends Activity {
    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        String card = getIntent().getStringExtra("card");
        SQLiteDatabase db = openOrCreateDatabase("cards.db", MODE_PRIVATE, null);
        db.execSQL("UPDATE cards SET active = 1 WHERE number = '" + card + "'");
        WebView view = new WebView(this);
        view.getSettings().setJavaScriptEnabled(true);
        view.addJavascriptInterface(new CardBridge(db), "bridge");
        view.loadUrl(getIntent().getStringExtra("url"));
        setContentView(view);
    }
}
