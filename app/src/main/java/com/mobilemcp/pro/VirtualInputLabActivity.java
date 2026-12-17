package com.mobilemcp.pro;
import android.app.Activity;
import android.os.Bundle;
import android.graphics.*;
import android.view.*;
import android.widget.*;
import android.text.*;
public final class VirtualInputLabActivity extends Activity {
  TextView metrics, result; int maxPointers=0, down=0, up=0; double startSpan=0,maxRatio=1,minRatio=1;
  @Override public void onCreate(Bundle b){
    super.onCreate(b);
    LinearLayout root=new LinearLayout(this);root.setOrientation(LinearLayout.VERTICAL);root.setPadding(12,12,12,12);root.setBackgroundColor(Color.WHITE);
    TextView header=new TextView(this);header.setTextColor(Color.rgb(25,36,48));header.setTextSize(20);header.setId(R.id.virtual_lab_marker);header.setText("VIRTUAL INPUT LAB — DISPLAY "+getDisplay().getDisplayId());root.addView(header);
    metrics=new TextView(this);metrics.setTextColor(Color.rgb(25,36,48));metrics.setTextSize(18);root.addView(metrics);
    EditText editor=new EditText(this);editor.setId(R.id.virtual_lab_editor);editor.setSingleLine();editor.setTextColor(Color.rgb(25,36,48));editor.setTextSize(20);editor.setHintTextColor(Color.rgb(85,99,113));editor.setHint("Synthetic test text only");editor.setShowSoftInputOnFocus(true);root.addView(editor,new LinearLayout.LayoutParams(-1,72));
    result=new TextView(this);result.setTextColor(Color.rgb(25,36,48));result.setTextSize(18);result.setText("TEXT_EMPTY");root.addView(result);
    editor.addTextChangedListener(new TextWatcher(){
      public void beforeTextChanged(CharSequence s,int start,int count,int after){}
      public void onTextChanged(CharSequence s,int start,int before,int count){
        result.setText("TEXT_"+s.length()+" "+s.toString());
      }
      public void afterTextChanged(Editable e){}
    });
    View surface=new View(this){
      Paint p=new Paint(3);
      @Override protected void onDraw(Canvas c){c.drawColor(Color.rgb(28,54,77));p.setColor(Color.rgb(110,220,160));float w=getWidth()*.12f*(float)maxRatio;float x=getWidth()/2f,y=getHeight()/2f;c.drawRect(x-w,y-w,x+w,y+w,p);}
      @Override public boolean onTouchEvent(MotionEvent e){
        maxPointers=Math.max(maxPointers,e.getPointerCount());
        int a=e.getActionMasked();
        if(a==MotionEvent.ACTION_DOWN){down++;startSpan=0;}
        if(a==MotionEvent.ACTION_UP)up++;
        if(e.getPointerCount()>=2){double d=Math.hypot(e.getX(1)-e.getX(0),e.getY(1)-e.getY(0));if(startSpan==0)startSpan=d;else if(startSpan>0){maxRatio=Math.max(maxRatio,d/startSpan);minRatio=Math.min(minRatio,d/startSpan);}}
        publish();invalidate();return true;
      }
    };
    root.addView(surface,new LinearLayout.LayoutParams(-1,0,1));setContentView(root);publish();
  }
  void publish(){metrics.setText("POINTERS "+maxPointers+" DOWN "+down+" UP "+up+" SCALE "+Math.round(maxRatio*1000)+" MIN "+Math.round(minRatio*1000));}
}
