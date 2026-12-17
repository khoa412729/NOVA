"""Android DocumentsUI label perception, reusable by any file selection workflow."""
from native_vision import region_ocr,region_labels,locate_region_label,locate_cell_label,label_key

def heading_matches(jpg,name):
    return any(label_key(t)==label_key(name) for t,_,_ in region_labels(jpg,(.10,0,.79,.06))) or label_key(region_ocr(jpg,(.13,.004,.76,.055))[0])==label_key(name)

def locate_entry(jpg,name):
    point=locate_region_label(jpg,name,(.18,.065,.98,.995)) or locate_region_label(jpg,name,(.09,.065,.98,.995))
    if point:return point
    grid=[((l,y-.022,r,y+.022),((l+r)/2,y)) for l,r in ((.17,.48),(.625,.93)) for y in (.278,.345,.412,.479,.546,.613,.680,.747,.814,.881)]
    rows=[((.18,max(.065,y-.038),.98,min(.995,y+.038)),(.35,y)) for y in (.956,.870,.784,.698,.612,.526,.440,.354,.268,.182,.096)]
    return locate_cell_label(jpg,name,grid+rows) or locate_region_label(jpg,name,(.17,.065,.98,.995))
