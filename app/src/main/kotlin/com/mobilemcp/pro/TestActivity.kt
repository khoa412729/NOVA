package com.mobilemcp.pro

import android.app.Activity
import android.os.Bundle
import android.widget.*
import android.view.ViewGroup

open class TestActivity : Activity() {
    protected lateinit var labEditor: EditText
    private fun showGestureLab() {
        val outer=LinearLayout(this).apply { orientation=LinearLayout.VERTICAL; setPadding(20,20,20,20) }
        outer.addView(TextView(this).apply { text="POCO TEST LAB"; textSize=24f })
        outer.addView(TextView(this).apply { text="POCO_GESTURE_LAB"; textSize=18f })
        val drag=TextView(this).apply { text="POCO_DRAG_LEFT"; textSize=18f }
        val zoom=TextView(this).apply { text="POCO_ZOOM_FACTOR_1000"; textSize=18f }
        outer.addView(drag)
        outer.addView(zoom)
        val extra=TextView(this).apply { text="POCO_GESTURE_METRICS_0_0_0"; textSize=18f }
        outer.addView(extra)
        outer.addView(GestureFixtureSurface(this,drag,zoom,extra),LinearLayout.LayoutParams(-1,0,1f))
        setContentView(outer)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if(intent.getBooleanExtra("gesture_lab",false) && !intent.getBooleanExtra("input_lab",false)) {
            showGestureLab()
            return
        }
        val outer=LinearLayout(this).apply { orientation=LinearLayout.VERTICAL; setPadding(20,20,20,20) }
        val title=TextView(this).apply { text="POCO TEST LAB"; textSize=24f }
        outer.addView(title)
        val inputLab=intent.getBooleanExtra("input_lab",false)
        val input=EditText(this).apply {
            hint="POCO_TEST_INPUT"; isSingleLine=!inputLab
            if(inputLab){ inputType=android.text.InputType.TYPE_CLASS_TEXT or android.text.InputType.TYPE_TEXT_FLAG_MULTI_LINE;minLines=3;maxLines=5 }
        }
        labEditor=input
        outer.addView(input)
        val result=TextView(this).apply { text="POCO_READY"; textSize=18f }
        outer.addView(result)
        val button=Button(this).apply {
            text="POCO_TEST_BUTTON"
            setOnClickListener { result.text="POCO_CLICK_OK" }
            setOnLongClickListener { result.text="POCO_LONG_OK"; true }
        }
        outer.addView(button)
        val scroll=ScrollView(this)
        val rows=LinearLayout(this).apply { orientation=LinearLayout.VERTICAL }
        for(i in 1..40) rows.addView(TextView(this).apply {
            text="POCO_ROW_"+i; textSize=20f; setPadding(12,30,12,30)
        })
        scroll.addView(rows)
        outer.addView(scroll,LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT,0,1f))
        setContentView(outer)
        if(inputLab){
            input.id=android.view.View.generateViewId()
            input.requestFocus()
            input.setSelection(0)
            window.setSoftInputMode(android.view.WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_VISIBLE)
        }
    }
}

// The dedicated native lab uses a different process from the service.
// This isolates editor IPC from the service lifecycle; ordinary fixture stays unchanged.
class NativeInputTestActivity : TestActivity() {
    private var registered=false
    private val restartReceiver=object:android.content.BroadcastReceiver(){
        override fun onReceive(context:android.content.Context?,intent:android.content.Intent?){
            if(intent?.action!="com.mobilemcp.pro.REBIND_NATIVE_FIXTURE" ||
                !hasWindowFocus() || !labEditor.hasFocus() || isFinishing ||
                !this@NativeInputTestActivity.intent.getBooleanExtra("input_lab",false))return
            val manager=getSystemService(android.view.inputmethod.InputMethodManager::class.java)
            manager?.restartInput(labEditor)
        }
    }
    override fun onStart(){
        super.onStart()
        if(android.os.Build.VERSION.SDK_INT>=33){
            registerReceiver(restartReceiver,android.content.IntentFilter("com.mobilemcp.pro.REBIND_NATIVE_FIXTURE"),android.content.Context.RECEIVER_NOT_EXPORTED)
            registered=true
        }
    }
    override fun onStop(){
        if(registered){unregisterReceiver(restartReceiver);registered=false}
        super.onStop()
    }
}


// Test-only observable drag and zoom surface. Default fixture is unchanged.
private class GestureFixtureSurface(
    context: android.content.Context,
    private val dragLabel: TextView,
    private val zoomLabel: TextView,
    private val metrics: TextView
): android.view.View(context) {
    private val paint=android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG)
    private var right=false
    private var dragStarted=false
    private var multi=false
    private var factor=1f
    private var pointerX=0f
    private var dragging=false
    private var taps=0
    private var maxPointers=0
    private var angleStart:Double?=null
    private var rotation=0.0
    private var lastAngle:Double?=null
    private val doubleDetector=android.view.GestureDetector(context,object:android.view.GestureDetector.SimpleOnGestureListener(){
        override fun onDown(e:android.view.MotionEvent)=true
        override fun onDoubleTap(e:android.view.MotionEvent):Boolean { taps++; publish(); return true }
    })
    private fun publish(){metrics.text="POCO_GESTURE_METRICS_${taps}_${maxPointers}_${kotlin.math.round(rotation).toInt()}"}
    init {
        contentDescription="POCO_GESTURE_SURFACE"
        importantForAccessibility=IMPORTANT_FOR_ACCESSIBILITY_YES
        isFocusable=true
    }
    private fun center(onRight:Boolean)=width*(if(onRight) .75f else .25f)
    private fun hit(x:Float,y:Float,onRight:Boolean)=
        kotlin.math.abs(x-center(onRight))<width*.16f && kotlin.math.abs(y-height*.38f)<height*.17f
    private val detector=android.view.ScaleGestureDetector(context,
        object:android.view.ScaleGestureDetector.SimpleOnScaleGestureListener(){
            override fun onScaleBegin(d:android.view.ScaleGestureDetector):Boolean=true
            override fun onScale(d:android.view.ScaleGestureDetector):Boolean {
                val v=d.scaleFactor
                if(v.isFinite() && v>0f){
                    factor=(factor*v).coerceIn(.35f,4f)
                    zoomLabel.text="POCO_ZOOM_FACTOR_"+kotlin.math.round(factor*1000).toInt()
                    invalidate()
                }
                return true
            }
        })
    override fun onDraw(c:android.graphics.Canvas) {
        c.drawColor(android.graphics.Color.rgb(20,36,54))
        val cy=height*.38f
        val radius=width*.09f
        paint.color=android.graphics.Color.rgb(75,130,180)
        c.drawCircle(center(!right),cy,radius*1.4f,paint)
        paint.color=android.graphics.Color.rgb(245,210,95)
        c.drawCircle(if(dragging)pointerX else center(right),cy,radius,paint)
        paint.color=android.graphics.Color.rgb(75,220,140)
        val half=width*.10f*factor
        val y=height*.75f
        c.drawRect(width*.5f-half,y-half,width*.5f+half,y+half,paint)
    }
    override fun onTouchEvent(e:android.view.MotionEvent):Boolean {
        doubleDetector.onTouchEvent(e)
        maxPointers=maxOf(maxPointers,e.pointerCount)
        if(e.actionMasked==android.view.MotionEvent.ACTION_DOWN){angleStart=null;lastAngle=null;rotation=0.0}
        if(e.pointerCount>=2){
            val angle=Math.toDegrees(kotlin.math.atan2((e.getY(1)-e.getY(0)).toDouble(),(e.getX(1)-e.getX(0)).toDouble()))
            if(angleStart==null){angleStart=angle;lastAngle=angle}
            else if(e.actionMasked==android.view.MotionEvent.ACTION_MOVE){
                var delta=angle-(lastAngle ?: angle)
                if(delta>180)delta-=360.0
                if(delta< -180)delta+=360.0
                rotation+=delta;lastAngle=angle
            }
        }
        if(e.actionMasked in listOf(android.view.MotionEvent.ACTION_POINTER_UP,android.view.MotionEvent.ACTION_UP,android.view.MotionEvent.ACTION_CANCEL))publish()

        when(e.actionMasked){
            android.view.MotionEvent.ACTION_DOWN->{
                multi=false
                dragStarted=hit(e.x,e.y,right)
                dragging=false
            }
            android.view.MotionEvent.ACTION_POINTER_DOWN->{multi=true;dragStarted=false;dragging=false}
        }
        detector.onTouchEvent(e)
        when(e.actionMasked){
            android.view.MotionEvent.ACTION_MOVE->{
                if(dragStarted&&!multi){pointerX=e.x;dragging=true;invalidate()}
            }
            android.view.MotionEvent.ACTION_UP->{
                if(dragStarted&&!multi&&hit(e.x,e.y,!right)){
                    right=!right
                    dragLabel.text=if(right)"POCO_DRAG_RIGHT" else "POCO_DRAG_LEFT"
                }
                dragging=false;dragStarted=false;invalidate()
                performClick()
            }
            android.view.MotionEvent.ACTION_CANCEL->{dragStarted=false;dragging=false;invalidate()}
        }
        return true
    }
    override fun performClick():Boolean {super.performClick();return true}
}
