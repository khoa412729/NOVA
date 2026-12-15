package com.mobilemcp.pro.service
import com.mobilemcp.pro.model.ExecutionStatus

internal fun jobExecutionStatus(state:String?, completed:Int)=when(state){
    "DONE" -> ExecutionStatus.COMPLETED
    "RUNNING","OUTCOME_UNCERTAIN","INTERRUPTED_OR_UNCERTAIN" -> ExecutionStatus.PENDING
    else -> if(completed>0) ExecutionStatus.PARTIAL else ExecutionStatus.FAILED
}

internal fun installExecutionStatus(state:String?, verified:Boolean?)=when(state){
    "FAILED","CANCELLED" -> ExecutionStatus.FAILED
    "UNKNOWN","PENDING_USER_ACTION","COMMITTED" -> ExecutionStatus.PENDING
    "SUCCESS" -> if(verified==false) ExecutionStatus.PENDING else ExecutionStatus.COMPLETED
    else -> if(verified==false) ExecutionStatus.DISPATCHED else ExecutionStatus.COMPLETED
}

internal fun recoveredJobState(phase:String?,next:Int?,total:Int?,receipts:Int?):String = when {
    phase=="DISPATCHING" || phase=="AWAITING_POST" -> "OUTCOME_UNCERTAIN"
    phase=="VERIFIED" && total!=null && total>0 && next==total && receipts==total -> "DONE"
    else -> "INTERRUPTED"
}
