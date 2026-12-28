package example.pretzelworks.loyalty;

import android.app.Activity;
import android.graphics.Color;
import android.os.Bundle;
import android.view.Gravity;
import android.widget.LinearLayout;
import android.widget.TextView;

/** The one screen: a member's Pretzel Points card, from the demo account on the kiosk. */
public class MainActivity extends Activity {
    static final String MEMBER = "Rewards member #88-1207";
    static final int POINTS = 1240;
    static final int NEXT_REWARD = 1500;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setGravity(Gravity.CENTER_HORIZONTAL);
        root.setPadding(48, 120, 48, 48);
        root.setBackgroundColor(Color.rgb(245, 232, 205));
        root.addView(text(getString(R.string.app_name), 34, Color.rgb(120, 66, 24)));
        root.addView(text(getString(R.string.tagline), 16, Color.DKGRAY));
        root.addView(text(MEMBER, 16, Color.DKGRAY));
        root.addView(text(String.format("%,d points", POINTS), 44, Color.rgb(150, 90, 40)));
        root.addView(text(String.format("%,d more for a free Classic Soft Pretzel",
                NEXT_REWARD - POINTS), 16, Color.DKGRAY));
        root.addView(text("Show this screen at the register.", 14, Color.GRAY));
        setContentView(root);
    }

    private TextView text(String s, int sp, int color) {
        TextView v = new TextView(this);
        v.setText(s);
        v.setTextSize(sp);
        v.setTextColor(color);
        v.setGravity(Gravity.CENTER);
        v.setPadding(0, 16, 0, 16);
        return v;
    }
}
