package com.mobilemcp.pro.service

internal fun confirmedReplacement(sent:Boolean, before:Long?, actual:Long?, target:Long,
                                  previousTime:Long?, updated:Long?):Boolean =
    sent && actual == target && (before != target ||
        (previousTime != null && updated != null && updated > previousTime))
