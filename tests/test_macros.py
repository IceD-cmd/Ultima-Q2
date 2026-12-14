#!/usr/bin/env python3
"""
tests/test_macros.py - renders the Ultima-Q2 Klipper macros (patches D and E) with Jinja2,
in the same template environment Klipper uses, and passes every resulting line through the
same parsing Klipper applies to an extended command (klippy/gcode.py: extended_r + shlex).
Catches broken templates and lines Klipper would refuse as "Malformed command" (for example
a ';' inside RESPOND MSG="...", which Klipper reads as the start of a comment).

On the printer (Jinja2 2.11.3, the same Klipper runs):  ~/klippy-env/bin/python tests/test_macros.py
Elsewhere: python3 tests/test_macros.py  (needs jinja2)
"""
import os, sys
import jinja2, configparser, re, shlex
extended_r = re.compile(r'^\s*(?:N[0-9]+\s*)?(?P<cmd>[a-zA-Z_][a-zA-Z0-9_]+)(?:\s+|$)(?P<args>[^#*;]*?)\s*(?:[#*;].*)?$')
args_r = re.compile(r'([A-Z_]+|[A-Z*])')
TRAD = re.compile(r'^[GMTN][0-9]')
class RaiseErr(Exception): pass
def klipper_parse(line):
    l=line.strip(); c=l.find(';')
    if c>=0: l=l[:c]
    if not l: return None
    # traditional gcode (G1 X..) is fine; extended needs regex + shlex
    if TRAD.match(l.upper()) and not l.upper().startswith(('M118','M117')):
        return ('trad', l)
    m=extended_r.match(line.strip())
    if not m: raise ValueError("Malformed (regex) %r"%line)
    p=[a.split('=',1) for a in shlex.split(m.group('args'))]
    for a in p:
        if len(a)!=2: raise ValueError("Malformed param %r"%line)
    return (m.group('cmd'), dict((k.upper(),v) for k,v in p))
def raise_error(m): raise RaiseErr(m)
env=jinja2.Environment('{%','%}','{','}')
def load(path):
    cp=configparser.RawConfigParser(strict=False, inline_comment_prefixes=None, comment_prefixes=('#',';'))
    cp.optionxform=str
    cp.read(path); return cp
fails=0
def trad_params(line):
    # klippy/gcode.py, traditional commands (G29, M104...): the line is upper-cased and split
    # letter by letter, so "G29 MESH=full" gives params MESH="=" and FULL="" (rawparams keeps the text)
    parts=args_r.split(line.upper())
    return dict((parts[i], parts[i+1].strip()) for i in range(3, len(parts)-1, 2))
def run(cp, sec, params, printer, label, variables=None, expect_error=False, expect=None):
    global fails
    raw=' '.join('%s=%s'%(k,v) for k,v in params.items())
    name=sec.split()[-1]
    if sec.startswith('gcode_macro ') and TRAD.match(name.upper()):
        params=trad_params(name+(' '+raw if raw else ''))
    ctx=dict(params=params, rawparams=raw, printer=printer, action_raise_error=raise_error,
             action_respond_info=lambda m:'', action_call_remote_method=lambda *a,**k:'')
    sect=cp[sec]
    for k in sect:
        if k.startswith('variable_'):
            import ast
            try: ctx[k[9:]]=ast.literal_eval(sect[k])
            except Exception: ctx[k[9:]]=sect[k]
    if variables: ctx.update(variables)
    try:
        out=env.from_string(sect['gcode']).render(**ctx)
    except RaiseErr as e:
        print('  [%s] %s: action_raise_error(%s)%s'%('ok' if expect_error else 'XX',label,e,'' if expect_error else ' UNEXPECTED'))
        if not expect_error: fails+=1
        return
    except Exception as e:
        print('  [XX] %s: render error %r'%(label,e)); fails+=1; return
    cmds=[]
    for line in out.splitlines():
        try:
            r=klipper_parse(line)
            if r: cmds.append(r)
        except Exception as e:
            print('  [XX] %s: %s'%(label,e)); fails+=1; return
    if expect and expect not in out:
        print('  [XX] %s: esperava %r na saida'%(label,expect)); fails+=1; return
    print('  [ok] %s -> %s'%(label,' | '.join((c[0]+(' '+' '.join('%s=%s'%kv for kv in c[1].items()) if isinstance(c[1],dict) else ' '+c[1]))[:110] for c in cmds) or '(nada)'))

R=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..') + os.sep
ps=load(R+'printstart/ultima_print_start.cfg'); ro=load(R+'runout/runout_remains.cfg')
def P(sv=None, gs=(0,1,1,1), homed='xyz', z=10.0, printing=True, paused=False, objects=1, profiles=('default',), kamp=True, box=True, target=210.0):
    p={'save_variables':{'variables':dict(sv or {})},
       'mmu':{'gate_status':list(gs),'print_state':'printing' if printing else 'ready'},
       'pause_resume':{'is_paused':paused},
       'extruder':{'target':target},
       'toolhead':{'homed_axes':homed,'axis_maximum':{'z':256.0,'x':270,'y':290}},
       'gcode_move':{'gcode_position':{'z':z},'homing_origin':{'z':0.0}},
       'gcode macro ULTIMA_PRINT_OPTS':{'next_mesh':''},
       'gcode_macro ULTIMA_PRINT_OPTS':{'next_mesh':''},
       'gcode_macro _MMU_SOFTWARE_VARS':{'unload_tool':False},
       'gcode_macro _MMU_SEQUENCE_VARS':{'park_toolchange':[85,287.5,1,5,1],'park_travel_speed':200,'user_pre_unload_extension':''},
       'gcode_macro _MMU_PARK':{'toolchange_z':-1},
       'gcode_macro _ULTIMA_TOOLPATH_APPLY':{'prev_extension':''},
       'exclude_object':{'objects':[{}]*objects},
       'bed_mesh':{'profiles':{k:{} for k in profiles}}}
    if box: p['gcode_macro BOX_CUSTOM_PARK']={}
    if kamp: p['gcode_macro BED_MESH_CALIBRATE']={}
    return p
print('MMU_HEATER')
run(ps,'gcode_macro MMU_HEATER',{'DRY':'1','TEMP':'35','TIMER':'9'},P(),'tela, gate 0 vazio')
run(ps,'gcode_macro MMU_HEATER',{'DRY':'1','TEMP':'55','TIMER':'240','HUMIDITY':'15'},P(gs=(0,1,0,1)),'tela com HUMIDITY, 0 e 2 vazios')
run(ps,'gcode_macro MMU_HEATER',{'DRY':'1','TEMP':'35','TIMER':'9'},P(gs=(1,1,2,1)),'nenhum vazio')
run(ps,'gcode_macro MMU_HEATER',{'STOP':'1'},P(),'STOP=1')
run(ps,'gcode_macro MMU_HEATER',{'DRY':'0'},P(),'DRY=0')
run(ps,'gcode_macro MMU_HEATER',{},P(),'status')
run(ps,'gcode_macro MMU_HEATER',{'DRY':'1','TEMP':'45','TIMER':'300','GATES':'0','ROTATE':'1'},P(),'vindo do SECAR_BOX')
run(ps,'gcode_macro MMU_HEATER',{'DRY':'1','TEMP':'35'},P(sv={'ultima_dry_rotate':'off'}),'DRY_ROTATE=off')
print('SECAR_BOX')
run(ps,'gcode_macro SECAR_BOX',{},P(),'padrao')
run(ps,'gcode_macro SECAR_BOX',{'TEMP':'60','TIMER':'360'},P(gs=(1,1,1,1)),'sem vazio')
run(ps,'gcode_macro SECAR_BOX',{},P(gs=(0,0,0,0)),'todos vazios')
print('ULTIMA_PRINT_OPTS')
run(ps,'gcode_macro ULTIMA_PRINT_OPTS',{},P(),'mostrar')
run(ps,'gcode_macro ULTIMA_PRINT_OPTS',{'MESH':'saved','ONCE':'1'},P(),'MESH ONCE')
run(ps,'gcode_macro ULTIMA_PRINT_OPTS',{'MESH':'full'},P(),'MESH full')
run(ps,'gcode_macro ULTIMA_PRINT_OPTS',{'UNLOAD':'1','HEAT':'bed','CUT':'bin','END_DROP':'50','DRY_ROTATE':'off'},P(),'varios')
run(ps,'gcode_macro ULTIMA_PRINT_OPTS',{'CUT':'direct'},P(),'CUT direct')
run(ps,'gcode_macro ULTIMA_PRINT_OPTS',{'HEAT':'x'},P(),'HEAT invalido',expect_error=True)
run(ps,'gcode_macro ULTIMA_PRINT_OPTS',{'END_DROP':'400'},P(),'END_DROP invalido',expect_error=True)
run(ps,'gcode_macro ULTIMA_PRINT_OPTS',{'DRY_ROTATE':'sim'},P(),'DRY_ROTATE invalido',expect_error=True)
run(ps,'gcode_macro ULTIMA_PRINT_OPTS',{'WIPE_SPEED':'120'},P(),'WIPE_SPEED 120')
run(ps,'gcode_macro ULTIMA_PRINT_OPTS',{'WIPE_SPEED':'200'},P(),'WIPE_SPEED invalido',expect_error=True)
run(ps,'gcode_macro _ULTIMA_PRINT_OPTS_SHOW',{},P(sv={'ultima_mesh':'saved','ultima_end_drop':70.0}),'show')
run(ps,'delayed_gcode _ULTIMA_PRINT_OPTS_INIT',{},P(),'init')
run(ps,'delayed_gcode _ULTIMA_PRINT_OPTS_INIT',{},P(sv={'ultima_cut':'direct','ultima_unload':1}),'init cut=direct')
print('HEAT / CUT / END / G29')
run(ps,'gcode_macro _ULTIMA_HEAT_AT_BIN',{},P(sv={'ultima_heat':'bin'}),'heat bin')
run(ps,'gcode_macro _ULTIMA_HEAT_AT_BIN',{},P(sv={'ultima_heat':'bin'},box=False),'heat bin sem BOX_CUSTOM_PARK')
run(ps,'gcode_macro _ULTIMA_HEAT_AT_BIN',{},P(),'heat padrao (bed)')
run(ps,'gcode_macro _ULTIMA_TOOLPATH_APPLY',{},P(),'toolpath apply')
run(ps,'gcode_macro _ULTIMA_CUT_LIFT',{},P(),'cut lift imprimindo')
run(ps,'gcode_macro _ULTIMA_CUT_LIFT',{},P(printing=False),'cut lift parado')
run(ps,'gcode_macro _ULTIMA_END_LOWER_BED',{'Z':'20.4'},P(z=20.4),'fim Z20.4')
run(ps,'gcode_macro _ULTIMA_END_LOWER_BED',{'Z':'230'},P(z=230),'fim Z230 (limite)')
run(ps,'gcode_macro _ULTIMA_END_LOWER_BED',{'Z':'252'},P(z=252),'fim acima do limite')
for mode,kw in [('adaptive',{}),('saved',{}),('full',{}),('adaptive sem objetos',{'objects':0}),('saved sem default',{'profiles':()})]:
    m=mode.split()[0]
    run(ps,'gcode_macro G29',{} ,P(sv={'ultima_mesh':m},**kw),'G29 '+mode)
run(ps,'gcode_macro G29',{'MESH':'xx'},P(),'G29 invalido',expect_error=True)
run(ps,'gcode_macro G29',{'MESH':'full'},P(),'G29 MESH=full (parametros como o Klipper le)',expect='_BED_MESH_CALIBRATE PROFILE=default')
run(ps,'gcode_macro G29',{'mesh':'saved'},P(),'G29 mesh=saved (minusculas)',expect='BED_MESH_PROFILE LOAD=default')
run(ps,'gcode_macro G29',{'MESH':'full'},P(kamp=False),'G29 MESH=full sem KAMP',expect='BED_MESH_CALIBRATE PROFILE=default')
run(ps,'gcode_macro G29',{},P(homed=''),'G29 sem home')
print('WIPE')
run(ps,'gcode_macro WIPE',{},P(),'wipe padrao (100%)')
run(ps,'gcode_macro WIPE',{},P(sv={'ultima_wipe_speed':120.0}),'wipe 120%')
run(ps,'gcode_macro WIPE',{},P(target=0),'wipe sem alvo de temperatura')
run(ps,'gcode_macro BOX_CLEAR_FLUSH',{},P(),'flush troca padrao (100%)')
run(ps,'gcode_macro BOX_CLEAR_FLUSH',{},P(sv={'ultima_wipe_speed':100.0}),'flush troca 100% (AIO)')
print('runout')
run(ro,'gcode_macro _MMU_RUNOUT_REMAINS_WIPE',{},P(),'wipe')
run(ro,'gcode_macro _MMU_RUNOUT_REMAINS_PARK',{},P(homed='z'),'park')
print('nivelar')
import math
nv=load(R+'nivelar/ultima_nivelar.cfg')
NV={'bed_temp':60,'clean_temp':250,'probe_temp':140,'max_min':6,'paper_z':0.1}
STA={'screw1':[30.0,30.0],'screw2':[240.0,30.0],'screw3':[240.0,240.0],'screw4':[30.0,240.0],'screw_thread':'CW-M4'}
def stilt(zs, factor=0.7):
    # mesmo calculo do klippy/extras/screws_tilt_adjust.py (base = screw1, rosca CW)
    out={}; zb=zs[0]
    for i,z in enumerate(zs):
        k='screw%d'%(i+1)
        if i==0: out[k]={'z':z,'sign':'CW','adjust':'00:00','is_base':True}; continue
        d=zb-z; adj=0 if abs(d)<0.001 else d/factor
        sign='CW' if adj>=0 else 'CCW'; adj=abs(adj); ft=math.trunc(adj); mn=round((adj-ft)*60,0)
        out[k]={'z':z,'sign':sign,'adjust':'%02d:%02d'%(ft,mn),'is_base':False}
    return out
def PN(state='standby', results=None, homed='xyz', m4031=True, opts=True, sta=True, clear=True):
    p=P(homed=homed)
    p['print_stats']={'state':state}
    p['gcode_macro _ULTIMA_NIV_VARS']=dict(NV)
    p['configfile']={'settings':({'screws_tilt_adjust':STA} if sta else {})}
    p['screws_tilt_adjust']={'results':results or {},'error':False,'max_deviation':None}
    if m4031: p['gcode_macro M4031']={}
    if clear: p['gcode_macro CLEAR_NOZZLE']={}
    if not opts:
        p.pop('gcode_macro ULTIMA_PRINT_OPTS',None); p.pop('gcode macro ULTIMA_PRINT_OPTS',None)
    return p
run(nv,'gcode_macro ULTIMA_NIVELAR',{},PN(),'menu')
run(nv,'gcode_macro ULTIMA_NIVELAR',{},PN(m4031=False),'menu sem M4031')
run(nv,'gcode_macro ULTIMA_NIVELAR',{},PN(state='printing'),'menu imprimindo',expect_error=True)
run(nv,'gcode_macro ULTIMA_NIVELAR',{},PN(sta=False),'menu sem screws_tilt_adjust',expect_error=True)
run(nv,'gcode_macro _ULTIMA_NIV_EQUILIBRAR',{},PN(),'equilibrar')
run(nv,'gcode_macro _ULTIMA_NIV_PREPARAR',{'MODE':'medir'},PN(homed=''),'preparar medir')
run(nv,'gcode_macro _ULTIMA_NIV_PREPARAR',{'MODE':'papel','LIMPAR':'0'},PN(),'preparar papel sem limpar')
run(nv,'gcode_macro _ULTIMA_NIV_PREPARAR',{},PN(clear=False),'preparar sem CLEAR_NOZZLE')
run(nv,'gcode_macro _ULTIMA_NIV_MEDIR',{},PN(homed=''),'medir sem home')
run(nv,'gcode_macro _ULTIMA_NIV_RESULTADO',{},PN(results=stilt([2.4875,2.36,2.41,2.52])),'resultado torto')
run(nv,'gcode_macro _ULTIMA_NIV_RESULTADO',{},PN(results=stilt([2.40,2.41,2.395,2.43])),'resultado quase ok')
run(nv,'gcode_macro _ULTIMA_NIV_RESULTADO',{},PN(results=stilt([2.0,2.0,2.0,2.0])),'resultado nivelado')
run(nv,'gcode_macro _ULTIMA_NIV_RESULTADO',{},PN(results=stilt([2.0,3.4,1.1,2.2])),'resultado muito torto (>1 volta)')
run(nv,'gcode_macro _ULTIMA_NIV_RESULTADO',{},PN(),'resultado vazio')
for n in ('0','1','3','4'):
    run(nv,'gcode_macro _ULTIMA_NIV_PAPEL',{'N':n},PN(),'papel N=%s'%n)
run(nv,'gcode_macro _ULTIMA_NIV_FIM',{'MALHA':'1'},PN(),'fim com malha')
run(nv,'gcode_macro _ULTIMA_NIV_FIM',{'MALHA':'1'},PN(opts=False),'fim com malha sem patch E')
run(nv,'gcode_macro _ULTIMA_NIV_FIM',{},PN(homed=''),'fim sem home')
run(nv,'gcode_macro _ULTIMA_NIV_VARS',{},PN(),'vars')
print('FALHAS:',fails)
sys.exit(1 if fails else 0)
