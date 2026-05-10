#!/usr/bin/env python3
"""
Jalopy Save File Editor  —  jalopy_gui.py
Run: python jalopy_gui.py
Requires Python 3.8+  (tkinter is built-in, no extra installs)
"""
import struct, os, shutil, tkinter as tk
from tkinter import ttk, filedialog, messagebox
from io import BytesIO

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  NRBF PARSER
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
BT_PRIMITIVE=0;BT_STRING=1;BT_OBJECT=2;BT_SYSTEM_CLASS=3
BT_CLASS=4;BT_OBJECT_ARRAY=5;BT_STRING_ARRAY=6;BT_PRIMITIVE_ARRAY=7
PT_BOOLEAN=1;PT_BYTE=2;PT_INT16=7;PT_INT32=8
PT_INT64=9;PT_SINGLE=11;PT_DOUBLE=6;PT_UINT32=15
RT_HEADER=0;RT_CLASS_ID=1;RT_SYSCLASS_T=4;RT_CLASS_T=5
RT_OBJSTR=6;RT_REF=9;RT_NULL=10;RT_END=11;RT_LIB=12
RT_NULL256=13;RT_NULLN=14;RT_ARR_PRIM=15;RT_ARR_OBJ=16;RT_ARR_STR=17

def parse_with_offsets(data):
    buf=BytesIO(data); objs={}
    def rb():   return struct.unpack('B',buf.read(1))[0]
    def ri32(): return struct.unpack('<i',buf.read(4))[0]
    def rf():   return struct.unpack('<f',buf.read(4))[0]
    def rbool():return bool(buf.read(1)[0])
    def rstr():
        n=sh=0
        while True:
            c=buf.read(1)[0]; n|=(c&0x7F)<<sh
            if not(c&0x80): break
            sh+=7
        return buf.read(n).decode('utf-8','replace')
    def rprim(pt):
        if pt==PT_BOOLEAN: return rbool()
        if pt==PT_SINGLE:  return rf()
        if pt==PT_INT32:   return ri32()
        if pt==PT_BYTE:    return rb()
        d={7:('<h',2),9:('<q',8),14:('<H',2),15:('<I',4),6:('<d',8)}
        if pt in d: fmt,sz=d[pt]; return struct.unpack(fmt,buf.read(sz))[0]
        return None
    rb();ri32();ri32();ri32();ri32(); rb();ri32();rstr(); rb()
    ri32();rstr();n=ri32()
    members=[rstr() for _ in range(n)]
    bts=[rb() for _ in range(n)]
    extras=[]
    for bt in bts:
        if bt in(0,7): extras.append(rb())
        elif bt==3: extras.append(rstr())
        elif bt==4: cn=rstr();li=ri32();extras.append((cn,li))
        else: extras.append(None)
    ri32()
    offsets={}; save_obj={}
    def read_list():
        rt2=rb()
        if rt2==RT_NULL: return None
        if rt2==RT_REF: ref=ri32(); return objs.get(ref)
        if rt2 in(RT_CLASS_T,RT_SYSCLASS_T):
            cid=ri32();cn=rstr();nm=ri32()
            m2=[rstr() for _ in range(nm)]; b2=[rb() for _ in range(nm)]
            e2=[]
            for bt2 in b2:
                if bt2 in(0,7): e2.append(rb())
                elif bt2==3: e2.append(rstr())
                elif bt2==4: cn2=rstr();li2=ri32();e2.append((cn2,li2))
                else: e2.append(None)
            vals={mm:read_val(b2[i],e2[i]) for i,mm in enumerate(m2)}
            o={'__type__':cn,'__id__':cid,**vals}; objs[cid]=o; return o
        if rt2==RT_ARR_PRIM:
            aid=ri32();n2=ri32();apt=rb()
            items=[rprim(apt) for _ in range(n2)]; objs[aid]=items; return items
        if rt2==RT_ARR_OBJ:
            aid=ri32();n2=ri32()
            items=[read_val(BT_OBJECT,None) for _ in range(n2)]; objs[aid]=items; return items
        if rt2==RT_ARR_STR:
            aid=ri32();n2=ri32();items=[]
            for _ in range(n2):
                sr=rb()
                if sr==RT_OBJSTR: sid=ri32();s=rstr();objs[sid]=s;items.append(s)
                elif sr==RT_NULL: items.append(None)
                elif sr==RT_REF: ref=ri32();items.append(objs.get(ref))
                else: items.append(None)
            objs[aid]=items; return items
        return None
    def read_val(bt, ex):
        if bt==BT_PRIMITIVE:
            pos=buf.tell(); v=rprim(ex); sz=buf.tell()-pos; return (pos,sz,ex,v)
        if bt in(BT_SYSTEM_CLASS,BT_OBJECT,BT_STRING_ARRAY,BT_OBJECT_ARRAY,BT_PRIMITIVE_ARRAY):
            return ('list',read_list())
        if bt==BT_STRING:
            rt2=rb()
            if rt2==RT_OBJSTR: sid=ri32();s=rstr();objs[sid]=s;return ('str',s)
            if rt2==RT_NULL: return ('str',None)
            if rt2==RT_REF: ref=ri32();return ('str',objs.get(ref))
            return ('str',None)
        if bt==BT_CLASS:
            rt2=rb()
            if rt2==RT_NULL: return ('color',None)
            if rt2==RT_REF: ref=ri32();return ('color',objs.get(ref))
            if rt2 in(RT_CLASS_T,RT_CLASS_ID):
                cid=ri32()
                if rt2==RT_CLASS_T:
                    cn=rstr();nm=ri32(); m2=[rstr() for _ in range(nm)]
                    [rb() for _ in range(nm)]; [rb() for _ in range(nm)]; ri32()
                    vals={m2[i]:rf() for i in range(len(m2))}
                else:
                    ref=ri32();tmpl=objs.get(ref,{})
                    m2=[k for k in tmpl if not k.startswith('__')]
                    vals={mm:rf() for mm in m2}
                o={'__type__':'ColorClass','__id__':cid,**vals}; objs[cid]=o; return ('color',o)
            return ('color',None)
        return ('unknown',None)
    for i,fname in enumerate(members):
        raw=read_val(bts[i],extras[i])
        if isinstance(raw,tuple):
            kind=raw[0]
            if kind not in('list','str','color','unknown'):
                off,sz,pt,val=raw; offsets[fname]=(off,sz,pt); save_obj[fname]=val
            else: save_obj[fname]=raw[1] if len(raw)>1 else None
        else: save_obj[fname]=raw
    return save_obj, offsets, members


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  PART DATABASE  (from Steam guide + wiki)
#  Each entry: (top_speed, accel_s_to_80, weight_kg, durability, extra_stat, extra_label, price)
#  extra_stat = capacity/efficiency/protection/etc.
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
_V = ['','','Green ','Brown ','Red ','Krone Kong ','HSK ']

# Engine: (top_speed, accel, weight, durability, price)
_ENG_BASE = [
    # Stock tier
    (100,22.5,54,3,60),(115,21,54,3,90),(100,22.5,54,4,90),(100,22.5,52,3,90),
    (115,21,54,4,140),(115,21,52,3,140),(120,22.5,52,4,140),
    # Naked tier
    (125,19,50,3,160),(135,18,50,3,190),(125,19,50,4,190),(125,19,48,3,190),
    (138,18,50,4,240),(138,18,48,3,240),(125,19,48,4,240),
    # Ramshackle tier
    (90,12,40,3,260),(90,12,40,3,290),(80,12,40,4,290),(80,12,38,3,290),
    (90,14,40,4,340),(90,14,38,3,340),(80,10,38,4,340),
    # Squash tier
    (135,10,40,3,360),(150,11,40,3,390),(150,18,40,4,390),(150,18,38,3,390),
    (160,12,40,4,440),(160,12,38,3,440),(160,12,38,4,440),
]
_ENG_NAMES = []
for ti,tn in enumerate(['Stock Engine','Naked Engine','Ramshackle Engine','Squash Engine']):
    for vi,vn in enumerate(_V):
        _ENG_NAMES.append(f"{vn}{tn}")

# Fuel Tank: (capacity_L, weight_kg, durability, price)
_FT_BASE = [
    (10,6,3,40),(11,6,3,60),(10,6,4,60),(10,5,3,60),(11,6,4,90),(11,5,3,90),(10,5,4,90),
    (13,8,3,120),(15,8,3,140),(13,8,4,140),(13,7,3,140),(15,8,4,170),(15,7,3,170),(13,7,4,170),
    (22,10,3,200),(24,10,3,220),(22,10,4,220),(22,8,3,220),(24,10,4,250),(24,8,3,250),(22,8,4,250),
    (30,12,3,280),(33,12,3,300),(30,12,4,300),(30,10,3,300),(33,12,4,330),(33,10,3,330),(30,10,4,330),
]
_FT_NAMES=[]
for ti,tn in enumerate(['Stock Fuel Tank','Chubby Fuel Tank','Portly Fuel Tank','Stout Fuel Tank']):
    for vi,vn in enumerate(_V): _FT_NAMES.append(f"{vn}{tn}")

# Carburettor: (efficiency_kmL, weight_kg, durability, price)
_CARB_BASE = [
    (25,5,3,30),(26,5,3,45),(25,5,4,45),(25,4,3,45),(26,5,4,60),(26,4,3,60),(25,4,4,60),
    (26,7,3,80),(27,7,3,95),(26,7,4,95),(26,6,3,95),(27,7,4,110),(27,6,3,110),(26,6,4,110),
    (27,3,3,130),(28,3,3,145),(27,3,4,145),(27,2,3,145),(28,3,4,160),(28,2,3,160),(27,2,4,160),
    (28,2,3,180),(29,2,3,195),(28,2,4,195),(28,1,3,195),(29,2,4,210),(29,1,3,210),(28,1,4,210),
]
_CARB_NAMES=[]
for ti,tn in enumerate(['Stock Carburettor','Trough Carburettor','Pipe Carburettor','Tube Carburettor']):
    for vi,vn in enumerate(_V): _CARB_NAMES.append(f"{vn}{tn}")

# Air Filter: (protection_pct, weight_kg, durability, price)
_AF_BASE = [
    (10,3,3,20),(15,3,3,30),(10,3,4,30),(10,2,3,30),(15,3,4,40),(15,2,3,40),(10,2,4,40),
    (15,3,3,50),(20,3,3,60),(15,3,4,60),(15,2,3,60),(20,3,4,70),(20,2,3,70),(15,2,4,70),
    (20,3,3,80),(25,3,3,90),(20,3,4,90),(20,2,3,90),(25,3,4,100),(25,2,3,100),(20,2,4,100),
    (25,3,3,110),(30,3,3,120),(25,3,4,120),(25,2,3,120),(30,3,4,130),(30,2,3,130),(25,2,4,130),
]
_AF_NAMES=[]
for ti,tn in enumerate(['Stock Air Filter','Coverless Air Filter','Stubby Air Filter','Can/Oval Air Filter']):
    for vi,vn in enumerate(_V): _AF_NAMES.append(f"{vn}{tn}")

# Ignition Coil: (induction_cost_L, ignition_time_s, weight_kg, durability, price)
_IC_BASE = [
    (0.1,1.0,2,3,5),(0.09,0.9,2,3,7.5),(0.1,1.0,2,4,7.5),(0.1,1.0,1,3,7.5),
    (0.09,0.9,2,4,9),(0.09,0.9,1,3,9),(0.1,0.9,1,4,9),
    (0.075,0.75,3,3,10),(0.065,0.65,3,3,12.5),(0.075,0.75,3,4,12.5),(0.075,0.75,2,3,12.5),
    (0.065,0.65,3,4,14),(0.065,0.65,2,3,14),(0.075,0.75,2,4,14),
    (0.05,0.5,4,3,15),(0.04,0.4,4,3,17.5),(0.05,0.5,4,4,17.5),(0.05,0.5,3,3,17.5),
    (0.04,0.4,4,4,19),(0.04,0.4,3,3,19),(0.05,0.5,3,4,19),
    (0.02,0.25,5,3,20),(0.01,0.125,5,3,22.5),(0.02,0.25,5,4,22.5),(0.02,0.25,4,3,22.5),
    (0.01,0.125,5,4,24),(0.01,0.125,4,3,24),(0.02,0.25,4,4,24),
]
_IC_NAMES=[]
for ti,tn in enumerate(['Stock Ignition Coil','Barrel Ignition Coil','Double Barrel Ignition Coil','Triple Barrel Ignition Coil']):
    for vi,vn in enumerate(_V): _IC_NAMES.append(f"{vn}{tn}")

# Water Tank: (capacity_L, weight_kg, durability, price)  — no brand variants
_WT_BASE = [
    (0.7,1,3,5),(None,None,None,None),(None,None,None,None),(None,None,None,None),
    (None,None,None,None),(None,None,None,None),(None,None,None,None),
    (1.0,2,3,10),(None,None,None,None),(None,None,None,None),(None,None,None,None),
    (None,None,None,None),(None,None,None,None),(None,None,None,None),
    (2.0,3,3,15),(None,None,None,None),(None,None,None,None),(None,None,None,None),
    (None,None,None,None),(None,None,None,None),(None,None,None,None),
    (4.0,4,3,20),(None,None,None,None),(None,None,None,None),(None,None,None,None),
    (None,None,None,None),(None,None,None,None),(None,None,None,None),
]
_WT_NAMES=[]
for ti,tn in enumerate(['Stock Water Tank','Gazelle Water Tank','Camel Water Tank','Oasis Water Tank']):
    for vi,vn in enumerate(_V): _WT_NAMES.append(f"{vn}{tn}")

# Battery: all identical stats
_BAT_BASE = [(100,1,3,10)]*7
_BAT_NAMES = [f"{vn}Battery" for vn in _V]

# Tyres
_WHEEL_NAMES = {1:'Road Tyre',2:'Off-Road Tyre',3:'Wet Tyre'}
_COMPOUND_NAMES = {0:'0 — Soft',1:'1 — Medium',2:'2 — Hard',3:'3 — Hard+'}


def get_part_stats(fname, part_id):
    """Returns dict of stat_label -> value for the given part."""
    if part_id is None: return {}
    pid = int(part_id)

    if fname == 'carEngineID' and 0 <= pid < len(_ENG_BASE):
        d = _ENG_BASE[pid]
        return {'Top Speed':'%d km/h'%d[0],'Accel (0→80)':'%.1f s'%d[1],
                'Weight':'%d kg'%d[2],'Durability':'%d'%d[3],'Price':'%d'%d[4]}
    if fname == 'fuelTankID' and 0 <= pid < len(_FT_BASE):
        d = _FT_BASE[pid]
        return {'Capacity':'%d L'%d[0],'Weight':'%d kg'%d[1],
                'Durability':'%d'%d[2],'Price':'%d'%d[3]}
    if fname == 'carburettorID' and 0 <= pid < len(_CARB_BASE):
        d = _CARB_BASE[pid]
        return {'Efficiency':'%d km/L'%d[0],'Weight':'%d kg'%d[1],
                'Durability':'%d'%d[2],'Price':'%d'%d[3]}
    if fname == 'airFilterID' and 0 <= pid < len(_AF_BASE):
        d = _AF_BASE[pid]
        return {'Protection':'%d%%'%d[0],'Weight':'%d kg'%d[1],
                'Durability':'%d'%d[2],'Price':'%d'%d[3]}
    if fname == 'ignitionCoilID' and 0 <= pid < len(_IC_BASE):
        d = _IC_BASE[pid]
        return {'Induction Cost':'%.3f L'%d[0],'Ignition Time':'%.3f s'%d[1],
                'Weight':'%d kg'%d[2],'Durability':'%d'%d[3],'Price':'%.1f'%d[4]}
    if fname == 'waterTankID':
        _WT_SIMPLE = [(0.7,1,3,5),(1.0,2,3,10),(2.0,3,3,15),(4.0,4,3,20)]
        if 0 <= pid < len(_WT_SIMPLE):
            d = _WT_SIMPLE[pid]
            return {'Capacity':'%.1f L'%d[0],'Weight':'%d kg'%d[1],
                    'Durability':'%d'%d[2],'Price':'%d'%d[3]}
    if fname == 'batteryID' and 0 <= pid < 7:
        return {'Charge':'100%','Weight':'1 kg','Durability':'3','Price':'10'}
    return {}

def get_max_condition(fname, part_id):
    """Return the max condition (= durability) for the installed part."""
    if part_id is None: return 3
    pid = int(part_id)
    field_to_db = {
        'carEngineID':    (_ENG_BASE, 3),
        'fuelTankID':     (_FT_BASE,  2),
        'carburettorID':  (_CARB_BASE,2),
        'airFilterID':    (_AF_BASE,  2),
        'ignitionCoilID': (_IC_BASE,  3),
        'batteryID':      (_BAT_BASE, 2),
    }
    # Water tank uses simple 0-3 IDs, all have durability 3
    if fname == 'waterTankID':
        return 3
    if fname in field_to_db:
        db, idx = field_to_db[fname]
        if 0 <= pid < len(db) and db[pid][idx] is not None:
            return db[pid][idx]
    return 3  # default

# Condition field → ID field mapping
COND_TO_ID = {
    'carEngineCondition':    'carEngineID',
    'fuelTankCondition':     'fuelTankID',
    'carburettorCondition':  'carburettorID',
    'airFilterCondition':    'airFilterID',
    'ignitionCoilCondition': 'ignitionCoilID',
    'waterTankCondition':    'waterTankID',
    'batteryCondition':      'batteryID',
    'flWheelCondition':      'flWheelID',
    'frWheelCondition':      'frWheelID',
    'rlWheelCondition':      'rlWheelID',
    'rrWheelCondition':      'rrWheelID',
}

# Part ID → names
_PART_ID_NAMES = {
    'carEngineID':    _ENG_NAMES,
    'fuelTankID':     _FT_NAMES,
    'carburettorID':  _CARB_NAMES,
    'airFilterID':    _AF_NAMES,
    'ignitionCoilID': _IC_NAMES,
    'waterTankID':    _WT_NAMES,
    'batteryID':      _BAT_NAMES,
}
PART_ID_OPTIONS = {}
for fname, names in _PART_ID_NAMES.items():
    PART_ID_OPTIONS[fname] = [(i, n) for i,n in enumerate(names)]
# Water tank has no brand variants — simple 0-3
PART_ID_OPTIONS['waterTankID'] = [
    (0,'Stock Water Tank'),
    (1,'Gazelle Water Tank'),
    (2,'Camel Water Tank'),
    (3,'Oasis Water Tank'),
]
for wf in ['flWheelID','frWheelID','rlWheelID','rrWheelID']:
    PART_ID_OPTIONS[wf] = list(_WHEEL_NAMES.items())
COMPOUND_ID_FIELDS = {'flCompoundID','frCompoundID','rlCompoundID','rrCompoundID'}
COMPOUND_OPTS = [(0,'0 — Soft'),(1,'1 — Medium'),(2,'2 — Hard'),(3,'3 — Hard+')]

def id_to_label(fname, val):
    if val is None: return '?'
    if fname in COMPOUND_ID_FIELDS:
        return _COMPOUND_NAMES.get(int(float(val)), str(val))
    opts = PART_ID_OPTIONS.get(fname)
    if opts:
        for oid, lbl in opts:
            if int(val) == oid: return lbl
    return str(val)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  CAR STATS CALCULATOR
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
def calc_car_stats(save_obj):
    """Compute derived car stats from installed parts."""
    def get(f): return save_obj.get(f)
    def iget(f): v=get(f); return int(v) if v is not None else 0

    eng_id  = iget('carEngineID')
    ft_id   = iget('fuelTankID')
    carb_id = iget('carburettorID')
    af_id   = iget('airFilterID')
    ic_id   = iget('ignitionCoilID')
    wt_id   = iget('waterTankID')
    bat_id  = iget('batteryID')
    wh_id   = iget('flWheelID')

    eng  = _ENG_BASE[eng_id]  if 0<=eng_id <28 else (100,22.5,54,3,0)
    ft   = _FT_BASE[ft_id]   if 0<=ft_id  <28 else (10,6,3,0)
    carb = _CARB_BASE[carb_id] if 0<=carb_id<28 else (25,5,3,0)
    af   = _AF_BASE[af_id]   if 0<=af_id  <28 else (10,3,3,0)
    ic   = _IC_BASE[ic_id]   if 0<=ic_id  <28 else (0.1,1.0,2,3,0)
    wt_cap = _WT_BASE[wt_id][0] if 0<=wt_id<28 and _WT_BASE[wt_id][0] else 0.7

    total_weight = (eng[2] + ft[1] + carb[1] + af[1] + ic[2] +
                    (1 if bat_id < 7 else 1) +  # battery always 1kg
                    (_WT_BASE[wt_id][1] if 0<=wt_id<28 and _WT_BASE[wt_id][1] else 1))

    # Condition health percentages
    def cond_pct(cfield, id_field):
        cond = get(cfield) or 0
        max_c = get_max_condition(id_field, get(id_field))
        return min(100, int(cond / max_c * 100)) if max_c > 0 else 0

    eng_health  = cond_pct('carEngineCondition',    'carEngineID')
    carb_health = cond_pct('carburettorCondition',  'carburettorID')
    af_health   = cond_pct('airFilterCondition',    'airFilterID')
    ft_health   = cond_pct('fuelTankCondition',     'fuelTankID')
    ic_health   = cond_pct('ignitionCoilCondition', 'ignitionCoilID')
    wt_health   = cond_pct('waterTankCondition',    'waterTankID')
    bat_health  = cond_pct('batteryCondition',      'batteryID')
    fl_health   = cond_pct('flWheelCondition',      'flWheelID')
    fr_health   = cond_pct('frWheelCondition',      'frWheelID')
    rl_health   = cond_pct('rlWheelCondition',      'rlWheelID')
    rr_health   = cond_pct('rrWheelCondition',      'rrWheelID')

    # Speed penalty from engine health
    speed_factor = eng_health / 100.0
    effective_speed = int(eng[0] * speed_factor)

    return {
        'top_speed':       eng[0],
        'effective_speed': effective_speed,
        'accel':           eng[1],
        'fuel_capacity':   ft[0],
        'fuel_efficiency': carb[0],
        'engine_prot':     af[0],
        'water_capacity':  wt_cap,
        'ignition_cost':   ic[0],
        'ignition_time':   ic[1],
        'total_weight':    total_weight,
        'engine_name':     _ENG_NAMES[eng_id] if 0<=eng_id<len(_ENG_NAMES) else '?',
        'fuel_tank_name':  _FT_NAMES[ft_id]   if 0<=ft_id <len(_FT_NAMES)  else '?',
        'carb_name':       _CARB_NAMES[carb_id] if 0<=carb_id<len(_CARB_NAMES) else '?',
        'air_filter_name': _AF_NAMES[af_id]   if 0<=af_id <len(_AF_NAMES)  else '?',
        'ic_name':         _IC_NAMES[ic_id]   if 0<=ic_id <len(_IC_NAMES)  else '?',
        'health': {
            'Engine': eng_health, 'Carburettor': carb_health,
            'Air Filter': af_health, 'Fuel Tank': ft_health,
            'Ignition': ic_health, 'Water Tank': wt_health,
            'Battery': bat_health,
            'FL Tyre': fl_health, 'FR Tyre': fr_health,
            'RL Tyre': rl_health, 'RR Tyre': rr_health,
        },
        'money':       get('moneyAmount') or 0,
        'odometer':    (get('odometerTotalDistance') or 0) / 1000,
        'days':        get('daysPassed') or 0,
        'top_speed_record': get('topSpeedStats') or 0,
        'fuel_amount': get('fuelTankFuelAmount') or 0,
    }


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  THEME
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
BG  ="#0d0d10"; BG2="#141418"; BG3="#1c1c22"; BG4="#222230"
GOLD="#d4a843"; GOLD2="#a07820"; GOLD3="#f0c870"
TEXT="#ddd8cc"; TEXT2="#77706a"; TEXT3="#aaa490"
GREEN="#5ab876"; RED="#d95555"; BLUE="#4488cc"; ORANGE="#d4713a"; PURPLE="#7755cc"
BORDER="#252530"
FT=("Courier New",10); FTS=("Courier New",9); FTB=("Courier New",10,"bold")
FTH=("Courier New",13,"bold"); FTT=("Courier New",19,"bold")
FT8=("Courier New",8)

COND_PRESETS   = ["4.0","3.0","2.5","2.0","1.5","1.0","0.5","0.0"]
FLOAT01_PRESETS= ["1.0","0.9","0.75","0.5","0.25","0.1","0.0"]
DIRT_PRESETS   = ["0.0","0.1","0.25","0.5","0.75","1.0"]

BOOL_FIELDS = {
    "carDoorRepaired","doorFitted","shopIsWelcomed","savedStolenGoods","alarmSilent",
    "preventFlickerLight","preventFlickeringLights","mouseSmooth","mirrorEnabled",
    "lookInvert","uncleStoryCompleted","uncleTutorialCompleted",
    "batteryPurist","waterTankPurist","carburettorPurist","airFilterPurist",
    "fuelTankPurist","ignitionCoilPurist","carEnginePurist",
    "frTyrePurist","flTyrePurist","rlTyrePurist","rrTyrePurist",
    "roofRackInstalled","bullBarInstalled","mudGuardsInstalled",
    "dashUIInstalled","lightRackInstalled","toolRackInstalled",
    "stampSave0","stampSave1","stampSave2","stampSave3","stampSave4","stampSave5",
    "fullScreenState","reticule","mirrorState","newMonitorIndex",
    "aaSetting","ssaoSetting",
}
CAR_CONDITIONS = {
    "airFilterCondition","carEngineCondition","ignitionCoilCondition",
    "fuelTankCondition","carburettorCondition","waterTankCondition",
    "batteryCondition","flWheelCondition","frWheelCondition",
    "rlWheelCondition","rrWheelCondition",
}
FLOAT01_FIELDS = {
    "masterVolume","effectsVolume","musicVolume",
    "gerGoodTracker","csfrGoodTracker","hunGoodTracker",
    "yugoGoodTracker","bulGoodTracker","turkGoodTracker",
}
DIRT_FIELDS = {
    "frntDirt","rearDirt","frntlsideDirt","doorlsideDirt","doorlsideDirt2",
    "rearlsideDirt","frntrsideDirt","doorrsideDirt","doorrsideDirt2","rearrsideDirt",
    "flWheelDirt","frWheelDirt","rrWheelDirt","rlWheelDirt",
    "frontWindowDirtRim","frontWindowDirtWipers","frontWindowDirtSmudge",
    "frontLeftWindowDirt","frontRightWindowDirt",
    "rearLeftWindowDirt","rearRightWindowDirt","rearWindowDirt",
}

CATEGORIES = {
    "📊  Car Overview":  None,  # special dashboard
    "🚗  Engine Bay": [
        ("carEngineID","Engine","partid"),("carEngineCondition","Engine Condition","condition"),
        ("ignitionCoilID","Ignition Coil","partid"),("ignitionCoilCondition","Ignition Coil Condition","condition"),
        ("carburettorID","Carburettor","partid"),("carburettorCondition","Carburettor Condition","condition"),
        ("airFilterID","Air Filter","partid"),("airFilterCondition","Air Filter Condition","condition"),
        ("fuelTankID","Fuel Tank","partid"),("fuelTankCondition","Fuel Tank Condition","condition"),
        ("fuelTankFuelAmount","Fuel Amount (L)","float"),("fuelTankFuelMix","Fuel Mix","int"),
        ("waterTankID","Water Tank","partid"),("waterTankCondition","Water Tank Condition","condition"),
        ("waterTankWaterCharges","Water Charges","int"),
        ("batteryID","Battery","partid"),("batteryCondition","Battery Condition","condition"),
        ("batteryCharges","Battery Charge (%)","float"),
    ],
    "🛞  Wheels & Tyres": [
        ("flWheelID","Front Left Tyre","partid"),("flWheelCondition","Front Left Condition","condition"),
        ("flCompoundID","Front Left Compound","compoundid"),
        ("frWheelID","Front Right Tyre","partid"),("frWheelCondition","Front Right Condition","condition"),
        ("frCompoundID","Front Right Compound","compoundid"),
        ("rlWheelID","Rear Left Tyre","partid"),("rlWheelCondition","Rear Left Condition","condition"),
        ("rlCompoundID","Rear Left Compound","compoundid"),
        ("rrWheelID","Rear Right Tyre","partid"),("rrWheelCondition","Rear Right Condition","condition"),
        ("rrCompoundID","Rear Right Compound","compoundid"),
    ],
    "💰  Money & Stats": [
        ("moneyAmount","Money Amount","float"),("daysPassed","Days Passed","int"),
        ("footStepsCounter","Footsteps","int"),("topSpeedStats","Top Speed Record (km/h)","float"),
        ("repairKitsUsedStats","Repair Kits Used","int"),("fuelUsedStats","Fuel Used (L)","float"),
        ("tyrePoppedStats","Tyres Popped","int"),("cleanedTimes","Times Cleaned","int"),
        ("odometerTotalDistance","Odometer (m)","float"),
        ("uncleStoryCompleted","Uncle Story Done","bool"),("uncleTutorialCompleted","Tutorial Done","bool"),
    ],
    "✅  Purists & Flags": [
        ("carDoorRepaired","Car Door Repaired","bool"),("doorFitted","Door Fitted","bool"),
        ("carEnginePurist","Engine Purist","bool"),("ignitionCoilPurist","Ignition Coil Purist","bool"),
        ("carburettorPurist","Carburettor Purist","bool"),("airFilterPurist","Air Filter Purist","bool"),
        ("fuelTankPurist","Fuel Tank Purist","bool"),("waterTankPurist","Water Tank Purist","bool"),
        ("batteryPurist","Battery Purist","bool"),
        ("frTyrePurist","FR Tyre Purist","bool"),("flTyrePurist","FL Tyre Purist","bool"),
        ("rlTyrePurist","RL Tyre Purist","bool"),("rrTyrePurist","RR Tyre Purist","bool"),
        ("roofRackInstalled","Roof Rack","bool"),("bullBarInstalled","Bull Bar","bool"),
        ("mudGuardsInstalled","Mud Guards","bool"),("dashUIInstalled","Digital Dash","bool"),
        ("lightRackInstalled","Light Rack","bool"),("toolRackInstalled","Tool Rack","bool"),
        ("toolRackLevel","Tool Rack Level","int"),
    ],
    "🗺️  Country Trackers": [
        ("gerGoodTracker","Germany","float01"),("csfrGoodTracker","Czechoslovakia","float01"),
        ("hunGoodTracker","Hungary","float01"),("yugoGoodTracker","Yugoslavia","float01"),
        ("bulGoodTracker","Bulgaria","float01"),("turkGoodTracker","Turkey","float01"),
    ],
    "🪟  Dirt & Cleanliness": [
        ("frntDirt","Front Panel","dirt"),("rearDirt","Rear Panel","dirt"),
        ("frntlsideDirt","Front Left Side","dirt"),("doorlsideDirt","Door Left Side","dirt"),
        ("doorlsideDirt2","Door Left Side 2","dirt"),("rearlsideDirt","Rear Left Side","dirt"),
        ("frntrsideDirt","Front Right Side","dirt"),("doorrsideDirt","Door Right Side","dirt"),
        ("doorrsideDirt2","Door Right Side 2","dirt"),("rearrsideDirt","Rear Right Side","dirt"),
        ("flWheelDirt","FL Wheel Dirt","dirt"),("frWheelDirt","FR Wheel Dirt","dirt"),
        ("rlWheelDirt","RL Wheel Dirt","dirt"),("rrWheelDirt","RR Wheel Dirt","dirt"),
        ("frontWindowDirtRim","Front Window Rim","dirt"),("frontWindowDirtWipers","Front Window Wipers","dirt"),
        ("frontWindowDirtSmudge","Front Window Smudge","dirt"),
        ("frontLeftWindowDirt","Front Left Window","dirt"),("frontRightWindowDirt","Front Right Window","dirt"),
        ("rearLeftWindowDirt","Rear Left Window","dirt"),("rearRightWindowDirt","Rear Right Window","dirt"),
        ("rearWindowDirt","Rear Window","dirt"),
    ],
    "⚙️  Settings & World": [
        ("fov","Field of View","float"),("masterVolume","Master Volume","float01"),
        ("effectsVolume","Effects Volume","float01"),("musicVolume","Music Volume","float01"),
        ("mouseSensitivity","Mouse Sensitivity","float"),("mouseSmooth","Mouse Smooth","bool"),
        ("mirrorEnabled","Mirror Enabled","bool"),("lookInvert","Invert Look","bool"),
        ("resolutionX","Resolution X","int"),("resolutionY","Resolution Y","int"),
        ("aaSetting","Anti-Aliasing","bool"),("ssaoSetting","SSAO","bool"),
        ("fullScreenState","Fullscreen","bool"),
        ("motelRoomAssigned","Motel Room","int"),("shopIsWelcomed","Shop Welcomed","bool"),
        ("savedStolenGoods","Stolen Goods Saved","bool"),("alarmSilent","Alarm Silent","bool"),
        ("economyState","Economy State","int"),("routeLevel","Route Level","int"),
    ],
}


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("JALOPY SAVE EDITOR")
        self.configure(bg=BG)
        self.geometry("1220x840")
        self.minsize(980,660)
        self.file_path=None; self.raw_data=None
        self.save_obj=None; self.offsets={}
        self.members=[]; self.pending={}
        self.row_w={}; self.active_cat=None
        self._style(); self._build()

    def _style(self):
        s=ttk.Style(self); s.theme_use('clam')
        s.configure('TCombobox',fieldbackground=BG3,background=BG3,foreground=TEXT,
                    selectbackground=BG4,selectforeground=GOLD3,
                    bordercolor=BORDER,lightcolor=BORDER,darkcolor=BORDER,arrowcolor=GOLD)
        s.map('TCombobox',fieldbackground=[('readonly',BG3)],foreground=[('readonly',TEXT)])
        s.configure('Vertical.TScrollbar',background=BG2,troughcolor=BG,bordercolor=BG,arrowcolor=TEXT2)

    def _btn(self,p,t,cmd,fg=BG,bg=GOLD,**kw):
        return tk.Button(p,text=t,command=cmd,font=FTS,bg=bg,fg=fg,
                         activebackground=GOLD3,activeforeground=BG,
                         relief=tk.FLAT,padx=10,pady=5,cursor='hand2',**kw)

    def _build(self):
        top=tk.Frame(self,bg=BG,pady=8); top.pack(fill=tk.X,padx=16)
        tk.Label(top,text="◈  JALOPY  SAVE  EDITOR",font=FTT,bg=BG,fg=GOLD).pack(side=tk.LEFT)
        bf=tk.Frame(top,bg=BG); bf.pack(side=tk.RIGHT)
        self._btn(bf,"📂 OPEN",          self._open).pack(side=tk.LEFT,padx=3)
        self._btn(bf,"💾 SAVE",          self._save,  bg=GREEN).pack(side=tk.LEFT,padx=3)
        self._btn(bf,"⚡ MAX CONDITIONS", self._max_cond, bg=ORANGE).pack(side=tk.LEFT,padx=3)
        self._btn(bf,"🧹 CLEAN CAR",     self._clean, bg=BLUE).pack(side=tk.LEFT,padx=3)
        self._btn(bf,"💸 MAX MONEY",     self._max_money, bg=GOLD2).pack(side=tk.LEFT,padx=3)
        self._btn(bf,"🏆 BEST PARTS",    self._best_parts, bg=PURPLE).pack(side=tk.LEFT,padx=3)

        self.sv=tk.StringVar(value="No file loaded — click OPEN to begin.")
        tk.Label(self,textvariable=self.sv,font=FTS,bg=BG2,fg=TEXT2,anchor='w',padx=12,pady=4).pack(fill=tk.X)
        tk.Frame(self,bg=GOLD,height=2).pack(fill=tk.X)

        main=tk.Frame(self,bg=BG); main.pack(fill=tk.BOTH,expand=True)
        side=tk.Frame(main,bg=BG2,width=230); side.pack(side=tk.LEFT,fill=tk.Y)
        side.pack_propagate(False)
        tk.Label(side,text="CATEGORIES",font=FTB,bg=BG2,fg=GOLD,pady=10).pack(fill=tk.X,padx=8)
        tk.Frame(side,bg=BORDER,height=1).pack(fill=tk.X)
        self.cbtns={}
        for cat in CATEGORIES:
            b=tk.Button(side,text=f"  {cat}",font=FTS,bg=BG2,fg=TEXT2,
                        activebackground=BG3,activeforeground=TEXT,
                        relief=tk.FLAT,anchor='w',padx=6,pady=7,
                        command=lambda c=cat:self._show(c))
            b.pack(fill=tk.X); self.cbtns[cat]=b

        self.right=tk.Frame(main,bg=BG); self.right.pack(side=tk.LEFT,fill=tk.BOTH,expand=True)
        self.cat_lbl=tk.Label(self.right,text="Open a save file to begin",
                               font=FTH,bg=BG,fg=GOLD,pady=8,padx=16,anchor='w')
        self.cat_lbl.pack(fill=tk.X)
        tk.Frame(self.right,bg=BORDER,height=1).pack(fill=tk.X,padx=16)

        # Headers (shown for non-overview)
        self.hdr=tk.Frame(self.right,bg=BG3,pady=3)
        self.hdr.pack(fill=tk.X,padx=8,pady=(4,0))
        tk.Label(self.hdr,text="FIELD",font=FTB,bg=BG3,fg=TEXT2,width=26,anchor='w').pack(side=tk.LEFT,padx=(10,4))
        tk.Label(self.hdr,text="CURRENT",font=FTB,bg=BG3,fg=TEXT2,width=22,anchor='e').pack(side=tk.LEFT,padx=4)
        tk.Label(self.hdr,text="NEW VALUE",font=FTB,bg=BG3,fg=TEXT2,width=30,anchor='w').pack(side=tk.LEFT,padx=8)

        cf=tk.Frame(self.right,bg=BG); cf.pack(fill=tk.BOTH,expand=True,padx=6,pady=2)
        self.canvas=tk.Canvas(cf,bg=BG,highlightthickness=0)
        sb=ttk.Scrollbar(cf,orient='vertical',command=self.canvas.yview)
        self.inner=tk.Frame(self.canvas,bg=BG)
        self.inner.bind('<Configure>',lambda e:self.canvas.configure(scrollregion=self.canvas.bbox('all')))
        self.canvas.create_window((0,0),window=self.inner,anchor='nw')
        self.canvas.configure(yscrollcommand=sb.set)
        self.canvas.pack(side=tk.LEFT,fill=tk.BOTH,expand=True)
        sb.pack(side=tk.RIGHT,fill=tk.Y)
        # Only scroll canvas when mouse is over it — not globally (prevents combobox scroll hijack)
        self.canvas.bind('<Enter>', lambda e: self.canvas.bind_all('<MouseWheel>', self._on_scroll))
        self.canvas.bind('<Leave>', lambda e: self.canvas.unbind_all('<MouseWheel>'))

        tk.Frame(self,bg=BORDER,height=1).pack(fill=tk.X)
        self.hint=tk.StringVar(value="")
        tk.Label(self,textvariable=self.hint,font=FTS,bg=BG,fg=TEXT2,pady=3).pack()

    # ── File ops ──────────────────────────────────────────────
    def _open(self):
        path=filedialog.askopenfilename(title="Open Jalopy Save File",
            filetypes=[("Jalopy Save","*.sfminsk"),("Backup","*.bak"),("All","*.*")])
        if not path: return
        try:
            self.raw_data=open(path,'rb').read()
            self.save_obj,self.offsets,self.members=parse_with_offsets(self.raw_data)
            self.file_path=path; self.pending={}; self.row_w={}
            self.sv.set(f"Loaded: {os.path.basename(path)}  |  {len(self.members)} fields  |  {len(self.offsets)} editable")
            self._show("📊  Car Overview")
        except Exception as e:
            messagebox.showerror("Load Error",str(e)); import traceback; traceback.print_exc()

    def _save(self):
        if not self.raw_data: messagebox.showinfo("No file","Open a save file first."); return
        if not self.pending: messagebox.showinfo("Nothing changed","No fields modified."); return
        try:
            data=bytearray(self.raw_data)
            for fname,new_val in self.pending.items():
                if fname not in self.offsets: continue
                off,sz,pt=self.offsets[fname]
                if pt==PT_BOOLEAN:   data[off]=1 if new_val else 0
                elif pt==PT_SINGLE:  struct.pack_into('<f',data,off,float(new_val))
                elif pt==PT_INT32:   struct.pack_into('<i',data,off,int(new_val))
                elif pt==PT_BYTE:    data[off]=int(new_val)&0xFF
            bak=self.file_path+".bak"
            if not os.path.exists(bak): shutil.copy2(self.file_path,bak)
            with open(self.file_path,'wb') as f: f.write(data)
            self.raw_data=bytes(data); n=len(self.pending); self.pending={}
            self.sv.set(f"✓ Saved {n} change(s) to {os.path.basename(self.file_path)}")
            messagebox.showinfo("Saved",f"Saved {n} field(s).\nBackup: {bak}")
            if self.active_cat=="📊  Car Overview": self._show(self.active_cat)
        except Exception as e:
            messagebox.showerror("Save Error",str(e))

    def _max_cond(self):
        if not self.save_obj: messagebox.showinfo("No file","Open a save file first."); return
        changed=0
        for cfield, id_field in COND_TO_ID.items():
            if cfield in self.offsets:
                part_id=self.save_obj.get(id_field)
                max_c=get_max_condition(id_field, part_id)
                self.pending[cfield]=float(max_c); self.save_obj[cfield]=float(max_c); changed+=1
        if 'batteryCharges' in self.offsets:
            self.pending['batteryCharges']=100.0; self.save_obj['batteryCharges']=100.0; changed+=1
        if self.active_cat: self._show(self.active_cat)
        self.sv.set(f"⚡ Set {changed} conditions to max for each installed part — click SAVE.")

    def _clean(self):
        if not self.save_obj: messagebox.showinfo("No file","Open a save file first."); return
        changed=0
        for fname in DIRT_FIELDS:
            if fname in self.offsets:
                self.pending[fname]=0.0; self.save_obj[fname]=0.0; changed+=1
        if self.active_cat: self._show(self.active_cat)
        self.sv.set(f"🧹 Zeroed {changed} dirt fields — click SAVE.")

    def _max_money(self):
        if not self.save_obj: messagebox.showinfo("No file","Open a save file first."); return
        if 'moneyAmount' in self.offsets:
            self.pending['moneyAmount']=99999.0; self.save_obj['moneyAmount']=99999.0
        if self.active_cat: self._show(self.active_cat)
        self.sv.set("💸 Money set to 99999 — click SAVE.")

    def _best_parts(self):
        if not self.save_obj: messagebox.showinfo("No file","Open a save file first."); return
        hsk={'carEngineID':27,'ignitionCoilID':27,'fuelTankID':27,'carburettorID':27,
             'airFilterID':27,'waterTankID':3,'batteryID':6,
             'flWheelID':2,'frWheelID':2,'rlWheelID':2,'rrWheelID':2}
        changed=0
        for fname,val in hsk.items():
            if fname in self.offsets:
                self.pending[fname]=val; self.save_obj[fname]=val; changed+=1
        for cf in ['flCompoundID','frCompoundID','rlCompoundID','rrCompoundID']:
            if cf in self.offsets:
                self.pending[cf]=3.0; self.save_obj[cf]=3.0; changed+=1
        if self.active_cat: self._show(self.active_cat)
        self.sv.set(f"🏆 Set {changed} parts to HSK — click SAVE.")

    # ── Dashboard ─────────────────────────────────────────────
    def _build_dashboard(self):
        self.hdr.pack_forget()
        for w in self.inner.winfo_children(): w.destroy()
        self.canvas.yview_moveto(0)

        if not self.save_obj:
            tk.Label(self.inner,text="Open a save file to see the overview.",
                     font=FT,bg=BG,fg=TEXT2).pack(pady=40)
            return

        stats=calc_car_stats(self.save_obj)
        p=self.inner; pad=dict(padx=14,pady=4)

        def section(title, color=GOLD):
            f=tk.Frame(p,bg=BG2,pady=6); f.pack(fill=tk.X,padx=8,pady=(10,2))
            tk.Label(f,text=f"  {title}",font=FTB,bg=BG2,fg=color).pack(side=tk.LEFT)
            return f

        def stat_row(parent, label, value, color=TEXT, indent=0):
            f=tk.Frame(parent,bg=parent['bg']); f.pack(fill=tk.X,padx=14+indent,pady=1)
            tk.Label(f,text=label,font=FTS,bg=f['bg'],fg=TEXT2,width=26,anchor='w').pack(side=tk.LEFT)
            tk.Label(f,text=value,font=FTS,bg=f['bg'],fg=color,anchor='w').pack(side=tk.LEFT)

        def health_bar(parent, label, pct):
            f=tk.Frame(parent,bg=parent['bg']); f.pack(fill=tk.X,padx=14,pady=2)
            color = GREEN if pct>=70 else (ORANGE if pct>=35 else RED)
            tk.Label(f,text=label,font=FT8,bg=f['bg'],fg=TEXT2,width=16,anchor='w').pack(side=tk.LEFT)
            # bar background
            bar_bg=tk.Frame(f,bg=BORDER,height=12,width=200); bar_bg.pack(side=tk.LEFT,padx=4)
            bar_bg.pack_propagate(False)
            filled=max(1,int(200*pct/100))
            bar=tk.Frame(bar_bg,bg=color,height=12,width=filled); bar.place(x=0,y=0)
            tk.Label(f,text=f"{pct}%",font=FT8,bg=f['bg'],fg=color,width=5,anchor='w').pack(side=tk.LEFT)

        # ── PERFORMANCE ──────────────────────────────────────
        section("⚡  PERFORMANCE")
        perf=tk.Frame(p,bg=BG); perf.pack(fill=tk.X,padx=8)

        # Speed gauge
        gf=tk.Frame(perf,bg=BG3,padx=16,pady=10); gf.pack(side=tk.LEFT,padx=8,pady=4)
        tk.Label(gf,text="TOP SPEED",font=FT8,bg=BG3,fg=TEXT2).pack()
        spd=stats['top_speed']; eff=stats['effective_speed']
        spd_color=GREEN if eff>=spd*0.8 else (ORANGE if eff>=spd*0.5 else RED)
        tk.Label(gf,text=f"{eff}",font=("Courier New",32,"bold"),bg=BG3,fg=spd_color).pack()
        tk.Label(gf,text="km/h (effective)",font=FT8,bg=BG3,fg=TEXT2).pack()
        if eff < spd:
            tk.Label(gf,text=f"(max: {spd} km/h)",font=FT8,bg=BG3,fg=TEXT2).pack()

        right_perf=tk.Frame(perf,bg=BG); right_perf.pack(side=tk.LEFT,padx=8,pady=4,fill=tk.X,expand=True)
        stat_row(right_perf,"Acceleration",f"{stats['accel']} sec (0→80 km/h)")
        stat_row(right_perf,"Fuel Efficiency",f"{stats['fuel_efficiency']} km/L")
        stat_row(right_perf,"Fuel Capacity",f"{stats['fuel_capacity']} L  (current: {stats['fuel_amount']:.1f} L)")
        stat_row(right_perf,"Engine Protection",f"{stats['engine_prot']}% (air filter)")
        stat_row(right_perf,"Water Capacity",f"{stats['water_capacity']:.1f} L")
        stat_row(right_perf,"Ignition Cost",f"{stats['ignition_cost']:.3f} L  ({stats['ignition_time']:.3f} s)")
        stat_row(right_perf,"Total Part Weight",f"~{stats['total_weight']} kg")

        # ── PART HEALTH ───────────────────────────────────────
        section("🔧  PART HEALTH")
        hf=tk.Frame(p,bg=BG); hf.pack(fill=tk.X,padx=8)
        left_h=tk.Frame(hf,bg=BG); left_h.pack(side=tk.LEFT,fill=tk.X,expand=True)
        right_h=tk.Frame(hf,bg=BG); right_h.pack(side=tk.LEFT,fill=tk.X,expand=True)
        health=stats['health']
        items=list(health.items())
        mid=len(items)//2
        for label,pct in items[:mid]:  health_bar(left_h,  label, pct)
        for label,pct in items[mid:]:  health_bar(right_h, label, pct)

        # ── INSTALLED PARTS ───────────────────────────────────
        section("🔩  INSTALLED PARTS")
        parts_f=tk.Frame(p,bg=BG); parts_f.pack(fill=tk.X,padx=8)
        left_p=tk.Frame(parts_f,bg=BG); left_p.pack(side=tk.LEFT,fill=tk.X,expand=True,padx=4)
        right_p=tk.Frame(parts_f,bg=BG); right_p.pack(side=tk.LEFT,fill=tk.X,expand=True,padx=4)

        part_list=[
            ('Engine',    'carEngineID'),
            ('Fuel Tank', 'fuelTankID'),
            ('Carburettor','carburettorID'),
            ('Air Filter','airFilterID'),
        ]
        for lbl,fid in part_list:
            pid=self.save_obj.get(fid)
            name=id_to_label(fid,pid) if pid is not None else '—'
            ps=get_part_stats(fid,pid)
            stat_row(left_p, lbl, name, GOLD)
            for sk,sv in ps.items():
                stat_row(left_p,'',f"  {sk}: {sv}", TEXT2)

        part_list2=[
            ('Ignition Coil','ignitionCoilID'),
            ('Water Tank',   'waterTankID'),
            ('Battery',      'batteryID'),
        ]
        for lbl,fid in part_list2:
            pid=self.save_obj.get(fid)
            name=id_to_label(fid,pid) if pid is not None else '—'
            ps=get_part_stats(fid,pid)
            stat_row(right_p, lbl, name, GOLD)
            for sk,sv in ps.items():
                stat_row(right_p,'',f"  {sk}: {sv}", TEXT2)

        tyre_names={1:'Road',2:'Off-Road',3:'Wet'}
        cmp_names={0:'Soft',1:'Medium',2:'Hard',3:'Hard+'}
        for wlbl,wfid,cfid in [('FL Tyre','flWheelID','flCompoundID'),
                                ('FR Tyre','frWheelID','frCompoundID'),
                                ('RL Tyre','rlWheelID','rlCompoundID'),
                                ('RR Tyre','rrWheelID','rrCompoundID')]:
            wid=self.save_obj.get(wfid)
            cid_val=self.save_obj.get(cfid)
            wname=tyre_names.get(int(wid),'?') if wid else '?'
            cname=cmp_names.get(int(float(cid_val)),'?') if cid_val is not None else '?'
            stat_row(right_p, wlbl, f"{wname}  ({cname} compound)", GOLD)

        # ── JOURNEY STATS ─────────────────────────────────────
        section("📈  JOURNEY STATS")
        jf=tk.Frame(p,bg=BG); jf.pack(fill=tk.X,padx=8)
        left_j=tk.Frame(jf,bg=BG); left_j.pack(side=tk.LEFT,fill=tk.X,expand=True,padx=4)
        right_j=tk.Frame(jf,bg=BG); right_j.pack(side=tk.LEFT,fill=tk.X,expand=True,padx=4)
        money=stats['money']
        stat_row(left_j, "Money",       f"${money:,.0f}")
        stat_row(left_j, "Days Passed", f"{stats['days']}")
        stat_row(left_j, "Odometer",    f"{stats['odometer']:.1f} km")
        stat_row(right_j,"Top Speed Record", f"{stats['top_speed_record']:.0f} km/h")
        fused=self.save_obj.get('fuelUsedStats') or 0
        stat_row(right_j,"Fuel Used",   f"{fused:.1f} L")
        stat_row(right_j,"Footsteps",   f"{self.save_obj.get('footStepsCounter',0)}")

    # ── Category view ─────────────────────────────────────────
    def _show(self, cat):
        for c,b in self.cbtns.items():
            b.configure(bg=BG3 if c==cat else BG2, fg=GOLD if c==cat else TEXT2)
        self.active_cat=cat
        lbl=cat.split('  ',1)[1] if '  ' in cat else cat
        self.cat_lbl.configure(text=lbl)

        if cat=="📊  Car Overview":
            self._build_dashboard()
            return

        self.hdr.pack(fill=tk.X,padx=8,pady=(4,0))
        for w in self.inner.winfo_children(): w.destroy()
        self.canvas.yview_moveto(0)
        self.row_w={}

        if not self.save_obj:
            tk.Label(self.inner,text="Open a save file first.",font=FT,bg=BG,fg=TEXT2).pack(pady=40)
            return

        fields=CATEGORIES[cat] or []
        for idx,(fname,label,kind) in enumerate(fields):
            val=self.pending.get(fname, self.save_obj.get(fname))
            self._add_row(idx,fname,label,kind,val)

    def _add_row(self, idx, fname, label, kind, val):
        rb=BG if idx%2==0 else BG2
        f=tk.Frame(self.inner,bg=rb,pady=3); f.pack(fill=tk.X,padx=8,pady=1)
        tk.Label(f,text=label,font=FT,bg=rb,fg=TEXT,width=26,anchor='w').pack(side=tk.LEFT,padx=(10,4))

        if kind=='partid':        cur_text=id_to_label(fname,val)
        elif kind=='compoundid':  cur_text=_COMPOUND_NAMES.get(int(float(val)) if val is not None else 0,'?')
        else:                     cur_text=self._fmt(val,kind)
        cur=tk.Label(f,text=cur_text,font=FTS,bg=rb,fg=TEXT2,width=22,anchor='e'); cur.pack(side=tk.LEFT,padx=4)

        if fname not in self.offsets:
            tk.Label(f,text="[not editable]",font=FTS,bg=rb,fg=BORDER).pack(side=tk.LEFT,padx=8); return

        off,sz,pt=self.offsets[fname]; var=None

        if kind=='partid':
            var=tk.StringVar(value=id_to_label(fname,val))

            # Stats label (updates when part changes)
            ps=get_part_stats(fname,val)
            tip=' | '.join(f"{k}: {v}" for k,v in list(ps.items())[:3]) if ps else ''
            stats_lbl=tk.Label(f,text=tip,font=FT8,bg=rb,fg=TEXT2)
            stats_lbl.pack(side=tk.RIGHT,padx=8)

            # Button that opens the picker popup
            btn=tk.Button(f,textvariable=var,font=FTS,bg=BG3,fg=GOLD,
                          relief=tk.FLAT,anchor='w',padx=10,pady=3,
                          cursor='hand2',width=28,activebackground=BG4,activeforeground=GOLD3)
            btn.pack(side=tk.LEFT,padx=4)

            def open_picker(fn=fname, v=var, sl=stats_lbl, rb=rb):
                cur_id_val=self.save_obj.get(fn)
                cur_id=int(cur_id_val) if cur_id_val is not None else 0
                def on_select(pid, name, fn=fn, v=v, sl=sl):
                    v.set(name)
                    ps2=get_part_stats(fn,pid)
                    tip2=' | '.join(f"{k}: {vv}" for k,vv in list(ps2.items())[:3]) if ps2 else ''
                    sl.configure(text=tip2)
                    self._change_partid(fn, pid, name)
                self._open_part_picker(fn, cur_id, on_select)

            btn.configure(command=open_picker)
            # Also re-bind var trace to no-op (we handle via on_select)
            var=None  # skip generic var trace below

        elif kind=='compoundid':
            labels=[l for _,l in COMPOUND_OPTS]
            fval=float(val) if val is not None else 0.0
            cur_lbl=next((l for oid,l in COMPOUND_OPTS if float(oid)==fval),labels[0])
            var=tk.StringVar(value=cur_lbl)
            w=ttk.Combobox(f,textvariable=var,values=labels,width=16,state='readonly',font=FTS)
            w.pack(side=tk.LEFT,padx=8)

        elif kind=='condition':
            # Dynamic presets based on installed part's max durability
            id_field=COND_TO_ID.get(fname)
            part_id=self.save_obj.get(id_field) if id_field else None
            max_c=get_max_condition(id_field, part_id) if id_field else 3
            presets=[str(float(max_c))]+[str(x) for x in [3.0,2.5,2.0,1.5,1.0,0.5,0.0] if float(x)<float(max_c)]
            cur_val=min(float(val),float(max_c)) if val is not None else 0.0
            var=tk.StringVar(value=f"{cur_val:.4f}")
            w=ttk.Combobox(f,textvariable=var,values=presets,width=10,font=FTS)
            w.pack(side=tk.LEFT,padx=8)
            tk.Label(f,text=f"max={max_c}",font=FT8,bg=rb,fg=TEXT2).pack(side=tk.LEFT)
            tk.Label(f,text=" ",bg=self._cond_color(val,float(max_c)),width=3).pack(side=tk.LEFT,padx=2)

        elif kind=='bool':
            var=tk.StringVar(value="True" if val else "False")
            w=ttk.Combobox(f,textvariable=var,values=["True","False"],width=10,state='readonly',font=FTS)
            w.pack(side=tk.LEFT,padx=8)

        elif kind in('float01','dirt'):
            presets=DIRT_PRESETS if kind=='dirt' else FLOAT01_PRESETS
            var=tk.StringVar(value=f"{val:.4f}" if val is not None else "0.0")
            w=ttk.Combobox(f,textvariable=var,values=presets,width=10,font=FTS)
            w.pack(side=tk.LEFT,padx=8)

        elif kind=='float':
            var=tk.StringVar(value=f"{val:.4f}" if val is not None else "0.0")
            w=tk.Entry(f,textvariable=var,width=16,bg=BG3,fg=TEXT,insertbackground=GOLD,relief=tk.FLAT,font=FT)
            w.pack(side=tk.LEFT,padx=8)

        elif kind=='int':
            var=tk.StringVar(value=str(int(val)) if val is not None else "0")
            w=tk.Entry(f,textvariable=var,width=16,bg=BG3,fg=TEXT,insertbackground=GOLD,relief=tk.FLAT,font=FT)
            w.pack(side=tk.LEFT,padx=8)

        if var:
            self.row_w[fname]=(var,cur,rb,pt,kind)
            var.trace_add('write',lambda *a,fn=fname:self._change(fn))
        elif kind=='partid':
            # partid rows use popup, store sentinel so _change_partid can find cur label
            self.row_w[fname]=(None,cur,rb,pt,kind)

    def _change_partid(self, fname, pid, name):
        """Handle part ID selection from popup picker."""
        self.pending[fname]=pid; self.save_obj[fname]=pid
        # Update current label in the row
        if fname in self.row_w:
            _,cur,rb,pt,kind=self.row_w[fname]
            cur.configure(fg=GOLD, text=name)
        self.hint.set(f"  ✎  {fname} = {name}  (unsaved — click SAVE FILE)")

    def _change(self, fname):
        if fname not in self.row_w: return
        var,cur,rb,pt,kind=self.row_w[fname]
        if var is None: return  # partid rows handled by _change_partid
        raw=var.get()
        try:
            if kind=='partid':
                opts=PART_ID_OPTIONS.get(fname,[])
                v=next((oid for oid,lbl in opts if lbl==raw),None)
                if v is None: return
                display=raw
            elif kind=='compoundid':
                v=next((float(oid) for oid,lbl in COMPOUND_OPTS if lbl==raw),None)
                if v is None: return
                display=raw
            elif kind=='bool':
                v=raw.lower() in('true','1','yes'); display=str(v)
            elif kind=='condition':
                v=float(raw)
                id_field=COND_TO_ID.get(fname)
                part_id=self.save_obj.get(id_field) if id_field else None
                max_c=float(get_max_condition(id_field, part_id)) if id_field else 3.0
                v=min(v, max_c)
                display=f"{v:.3f}"
            elif kind in('float','float01','dirt'):
                v=float(raw); display=f"{v:.3f}"
            else:
                v=int(float(raw)); display=str(v)
            self.pending[fname]=v; self.save_obj[fname]=v
            cur.configure(fg=GOLD,text=display)
            self.hint.set(f"  ✎  {fname} = {display}  (unsaved — click SAVE FILE)")
        except: cur.configure(fg=RED)

    def _fmt(self,v,kind=''):
        if v is None: return "None"
        if isinstance(v,list): return f"[{len(v)} items]"
        if isinstance(v,dict): return "{...}"
        if kind=='bool' or isinstance(v,bool): return str(bool(v))
        if isinstance(v,float): return f"{v:.3f}"
        return str(v)[:20]

    def _on_scroll(self, e):
        self.canvas.yview_scroll(int(-1*(e.delta/120)),'units')

    def _cond_color(self,val,mx):
        if val is None or mx==0: return BORDER
        r=max(0.0,min(1.0,(val or 0)/mx))
        if r>0.66: return GREEN
        if r>0.33: return ORANGE
        return RED

    def _open_part_picker(self, fname, current_id, on_select):
        """Open a full part picker popup dialog."""
        opts = PART_ID_OPTIONS.get(fname, [])
        if not opts: return

        dlg = tk.Toplevel(self)
        dlg.title("Select Part")
        dlg.configure(bg=BG)
        dlg.geometry("780x520")
        dlg.resizable(True, True)
        dlg.grab_set()  # modal

        # Header
        hf = tk.Frame(dlg, bg=BG2, pady=8)
        hf.pack(fill=tk.X)
        part_display = {
            'carEngineID':'ENGINE','fuelTankID':'FUEL TANK','carburettorID':'CARBURETTOR',
            'airFilterID':'AIR FILTER','ignitionCoilID':'IGNITION COIL',
            'waterTankID':'WATER TANK','batteryID':'BATTERY',
            'flWheelID':'FRONT LEFT TYRE','frWheelID':'FRONT RIGHT TYRE',
            'rlWheelID':'REAR LEFT TYRE','rrWheelID':'REAR RIGHT TYRE',
        }
        tk.Label(hf, text=f"SELECT  {part_display.get(fname, fname.upper())}",
                 font=FTH, bg=BG2, fg=GOLD, padx=16).pack(side=tk.LEFT)
        tk.Button(hf, text="✕  CANCEL", font=FTS, bg=BG2, fg=TEXT2,
                  relief=tk.FLAT, padx=10, command=dlg.destroy).pack(side=tk.RIGHT, padx=8)

        tk.Frame(dlg, bg=GOLD, height=2).pack(fill=tk.X)

        # Column headers for engine/part stats
        stat_labels = {
            'carEngineID':    ['Part Name','Top Speed','Accel 0→80','Weight','Durability','Price'],
            'fuelTankID':     ['Part Name','Capacity','Weight','Durability','Price'],
            'carburettorID':  ['Part Name','Efficiency','Weight','Durability','Price'],
            'airFilterID':    ['Part Name','Protection','Weight','Durability','Price'],
            'ignitionCoilID': ['Part Name','Induction','Ign. Time','Weight','Durability','Price'],
            'waterTankID':    ['Part Name','Capacity','Weight','Durability','Price'],
            'batteryID':      ['Part Name','Charge','Weight','Durability','Price'],
        }
        cols = stat_labels.get(fname, ['Part Name'])

        # Table header
        thdr = tk.Frame(dlg, bg=BG3, pady=4)
        thdr.pack(fill=tk.X, padx=8, pady=(6,0))
        col_widths = [28] + [10]*(len(cols)-1)
        for i, col in enumerate(cols):
            tk.Label(thdr, text=col, font=FTB, bg=BG3, fg=TEXT2,
                     width=col_widths[i] if i==0 else 10, anchor='w').pack(side=tk.LEFT, padx=4)

        # Scrollable list
        cf = tk.Frame(dlg, bg=BG); cf.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)
        cvs = tk.Canvas(cf, bg=BG, highlightthickness=0)
        sb2 = ttk.Scrollbar(cf, orient='vertical', command=cvs.yview)
        inner = tk.Frame(cvs, bg=BG)
        inner.bind('<Configure>', lambda e: cvs.configure(scrollregion=cvs.bbox('all')))
        cvs.create_window((0,0), window=inner, anchor='nw')
        cvs.configure(yscrollcommand=sb2.set)
        cvs.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb2.pack(side=tk.RIGHT, fill=tk.Y)
        cvs.bind('<Enter>', lambda e: cvs.bind_all('<MouseWheel>', lambda ev: cvs.yview_scroll(int(-1*(ev.delta/120)),'units')))
        cvs.bind('<Leave>', lambda e: cvs.unbind_all('<MouseWheel>'))

        selected_id = tk.IntVar(value=current_id if current_id is not None else -1)

        def make_row(pid, name, idx):
            is_sel = (pid == (current_id or -1))
            rb = GOLD2 if is_sel else (BG if idx%2==0 else BG2)
            fg_name = BG if is_sel else GOLD if is_sel else TEXT

            f = tk.Frame(inner, bg=rb, pady=3, cursor='hand2')
            f.pack(fill=tk.X, padx=2, pady=1)

            # Part name — full width, no truncation
            name_lbl = tk.Label(f, text=name, font=FT, bg=rb,
                                fg=GOLD if is_sel else TEXT, width=28, anchor='w')
            name_lbl.pack(side=tk.LEFT, padx=(8,4))

            # Stats columns
            ps = get_part_stats(fname, pid)
            stat_vals = list(ps.values()) if ps else []
            for i, sv in enumerate(stat_vals):
                tk.Label(f, text=sv, font=FTS, bg=rb,
                         fg=BG if is_sel else TEXT2, width=10, anchor='w').pack(side=tk.LEFT, padx=4)

            # Durability bar
            if ps and 'Durability' in ps:
                dur = int(ps['Durability'])
                bar_f = tk.Frame(f, bg=rb)
                bar_f.pack(side=tk.LEFT, padx=4)
                for d in range(4):
                    filled = d < dur
                    c = GREEN if filled and dur==4 else (GOLD if filled and dur==3 else (ORANGE if filled else BORDER))
                    tk.Frame(bar_f, bg=c, width=10, height=10).pack(side=tk.LEFT, padx=1)

            def select(p=pid, n=name, row=f):
                on_select(p, n)
                dlg.destroy()

            f.bind('<Button-1>', lambda e, p=pid, n=name: select(p, n))
            name_lbl.bind('<Button-1>', lambda e, p=pid, n=name: select(p, n))
            for child in f.winfo_children():
                child.bind('<Button-1>', lambda e, p=pid, n=name: select(p, n))

            # Hover effect
            def on_enter(e, row=f, sel=(pid==(current_id or -1))):
                if not sel: row.configure(bg=BG4)
                for c in row.winfo_children(): c.configure(bg=BG4)
            def on_leave(e, row=f, orig_bg=rb, sel=(pid==(current_id or -1))):
                if not sel:
                    row.configure(bg=orig_bg)
                    for c in row.winfo_children(): c.configure(bg=orig_bg)

            f.bind('<Enter>', on_enter); f.bind('<Leave>', on_leave)

        for idx, (pid, name) in enumerate(opts):
            make_row(pid, name, idx)

        # Scroll to current selection
        dlg.update_idletasks()
        if current_id is not None and opts:
            frac = current_id / max(len(opts)-1, 1)
            cvs.yview_moveto(max(0, frac - 0.1))


if __name__=='__main__':
    App().mainloop()