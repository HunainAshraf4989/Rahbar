#!/usr/bin/env python3
"""Render ONE component, with same-camera images and exact part-ID overlays.

Example: python asset_gen/render_component.py fuse_blade_std --frames 24
Keeps old relay and flat assets intact. Output: asset_gen/out/components/<id>.
"""
import argparse
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image, ImageDraw

import render3d as rt
from components import MODELS as COMPONENT_MODELS
from battery_model import BATTERY_MODEL

MODELS = {**COMPONENT_MODELS, "battery_lead_acid": BATTERY_MODEL}

ROOT = Path(__file__).resolve().parent


def overlay(mask, ids, asset, view, path):
    """Lossless pixel-edge runs preserve holes and disconnected regions.

    One SVG path per part, even when multiple surfaces share that ID. No
    simplification can bleed a highlight across foreground occluders.
    """
    h,w = mask.shape
    lines = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" data-asset="{asset}" data-view="{view}">']
    visible = []
    for i,pid in enumerate(ids):
        if not np.any(mask == i):
            continue
        runs = []
        for y in range(h):
            edges = np.diff(np.r_[False, mask[y] == i, False].astype(np.int8))
            for x0,x1 in zip(np.flatnonzero(edges == 1),np.flatnonzero(edges == -1)):
                runs.append(f'M{x0},{y}h{x1-x0}v1h{x0-x1}z')
        lines.append(f'<path class="part" id="{pid}" d="{"".join(runs)}"/>')
        visible.append(pid)
    lines.append('</svg>')
    path.write_text('\n'.join(lines)+'\n')
    return visible


def verify_overlay(path, mask, ids):
    """Independently decode SVG commands and compare every filled pixel."""
    import re
    tree = ET.parse(path).getroot()
    decoded = np.full(mask.shape,-1,dtype=np.int16)
    for element in tree:
        pid = element.attrib['id']
        data = element.attrib['d']
        runs = re.findall(r'M(\d+),(\d+)h(\d+)v1h(-\d+)z',data)
        assert ''.join(f'M{x},{y}h{w}v1h{neg}z' for x,y,w,neg in runs) == data
        for x,y,w,neg in runs:
            x,y,w,neg = map(int,(x,y,w,neg))
            assert neg == -w and 0<=y<mask.shape[0] and 0<=x<x+w<=mask.shape[1]
            assert np.all(decoded[y,x:x+w] == -1), 'Overlapping parts'
            decoded[y,x:x+w] = ids.index(pid)
    assert np.array_equal(decoded,mask), 'Overlay does not match the ID buffer'
    assert np.all(mask[0] == -1) and np.all(mask[-1] == -1)
    assert np.all(mask[:,0] == -1) and np.all(mask[:,-1] == -1), 'Clipped component'


def render_frame(model, cutaway, azimuth, width, height, ss):
    rt.W,rt.H = width*ss,height*ss
    target = rt.v3(*model['camera_target'])
    cam = rt.orbit(model['distance'],model['elevation'],azimuth,target[1])
    scene = model['build'](cutaway)
    ids = sorted(model['parts'])
    assert {p['id'] for p in scene} <= set(ids)
    color,ids_high = rt.render(scene,ids,cam,target,opts={
        'bg_top':rt.v3(.97,.98,.99),'bg_bot':rt.v3(.97,.98,.99),
        'relay_seam':False, 'materials':model.get('materials',{}),
    })
    rgb = (rt.tonemap(rt.downsample(color,ss))*255).astype(np.uint8)
    mask = rt.downsample_ids(ids_high,ss)
    return rgb,mask,ids


def contact_sheet(out, frames, name):
    samples = frames
    thumb_w,thumb_h = 320,256
    sheet = Image.new('RGB',(thumb_w*4,(thumb_h+28)*((len(samples)+3)//4)), '#edf2f7')
    draw = ImageDraw.Draw(sheet)
    for n,frame in enumerate(samples):
        pic=Image.open(out/frame['png']).convert('RGB'); pic.thumbnail((thumb_w,thumb_h))
        x,y=(n%4)*thumb_w,(n//4)*(thumb_h+28)
        sheet.paste(pic,(x,y));draw.text((x+10,y+thumb_h+5),f"{name} / {frame['azimuth_deg']:.0f} degrees",fill='#17263e')
    sheet.save(out/f'{name}_contact_sheet.jpg',quality=92)


def preview(out, manifest):
    # A local inspection artifact with the demo's image + registered SVG pattern.
    # No server, providers, synthetic timings, or production app changes.
    data=[]
    for view,frames in manifest['views'].items():
        for fr in frames:
            data.append(dict(view=view,**fr,svg_markup=(out/fr['svg']).read_text()))
    payload=json.dumps({'manifest':manifest,'frames':data},ensure_ascii=False).replace('</','<\\/')
    document='''<!doctype html><meta charset="utf-8"><title>Rahbar component inspection</title>
<style>body{margin:0;background:#eff3f8;color:#17263e;font:16px system-ui}main{max-width:1180px;margin:40px auto;padding:24px}h1{margin-bottom:8px}.layout{display:grid;grid-template-columns:2fr 1fr;gap:28px}.stage{position:relative;background:white;border-radius:18px;overflow:hidden}.stage img{width:100%;display:block}.stage svg{position:absolute;inset:0;width:100%;height:100%}.part{fill:transparent;cursor:pointer}.part.active,.part:hover{fill:#f7b731;fill-opacity:.55}button,select,input{font:inherit;margin:5px;padding:9px;border:1px solid #c4cfdd;border-radius:7px;background:white}button.active{background:#ffdf94}button:disabled{opacity:.4}aside{padding:16px}small{color:#52647b}#ur{font-size:24px}#note{line-height:1.6}</style>
<main><small>RAHBAR · COMPONENT REVIEW</small><h1 id="title"></h1><div id="ur" dir="rtl"></div><p id="note"></p>
<select id="view"></select><input id="rotation" type="range" min="0"><span id="angle"></span>
<div class="layout"><div class="stage"><img id="picture"><div id="overlay"></div></div><aside><h2>Explore the parts</h2><div id="parts"></div><p id="status"></p></aside></div></main>
<script>const D=__DATA__;let chosen=null;const $=id=>document.getElementById(id);$('title').textContent=D.manifest.title_en;$('ur').textContent=D.manifest.title_ur;$('note').textContent=D.manifest.limitations.join(' ');for(const v of Object.keys(D.manifest.views)){$('view').add(new Option(v,v));}function draw(){const frames=D.frames.filter(f=>f.view===$('view').value);$('rotation').max=frames.length-1;let f=frames[+$('rotation').value]||frames[0];$('picture').src=f.png;$('overlay').innerHTML=f.svg_markup;$('angle').textContent=f.azimuth_deg+'°';$('parts').replaceChildren();for(const [id,labels]of Object.entries(D.manifest.parts)){let b=document.createElement('button');b.textContent=labels.join(' · ');b.disabled=!f.parts.includes(id);b.className=chosen===id?'active':'';b.onclick=()=>{chosen=id;draw()};$('parts').append(b)}for(const p of document.querySelectorAll('.part')){p.classList.toggle('active',p.id===chosen);p.onclick=()=>{chosen=p.id;draw()}}$('status').textContent=f.parts.length+' visible parts in this frame. '+D.manifest.status;} $('view').onchange=()=>{$('rotation').value=0;draw()};$('rotation').oninput=draw;draw();</script>'''
    (out/'preview.html').write_text(document.replace('__DATA__',payload))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('asset',choices=MODELS)
    parser.add_argument('--frames',type=int,default=1)
    parser.add_argument('--width',type=int,default=960)
    parser.add_argument('--ss',type=int,default=2)
    args=parser.parse_args()
    if args.frames < 1 or args.width < 320 or args.width % 5 or args.ss < 1:
        parser.error('positive frames/SS and width >=320 divisible by 5 required')
    model=MODELS[args.asset]
    out=ROOT/'out'/'components'/args.asset;out.mkdir(parents=True,exist_ok=True)
    manifest={k:v for k,v in model.items() if k!='build'}
    manifest.update(asset_id=args.asset,width=args.width,height=args.width*4//5,
        status='Draft: rendered and mechanically validated; visual/trade review tracked separately',
        reviewed_by=None,image_model_used=False,
        method='Analytic ray tracing; lossless SVG pixel runs from same render ID buffer',
        overlay_format='SVG path; consumer must support paths, not only legacy polygons',views={})
    checks=[]
    for view,cut in [('exterior',False),('cutaway',True)]:
        frames=[]
        for i in range(args.frames):
            az=model['hero_azimuth']+i*360/args.frames
            print(f'{args.asset} {view} {i+1}/{args.frames}',flush=True)
            rgb,mask,ids=render_frame(model,cut,az,args.width,args.width*4//5,args.ss)
            stem=f'{view}_{i:02d}'
            Image.fromarray(rgb).save(out/f'{stem}.png')
            Image.fromarray((mask+1).astype(np.uint8)).save(out/f'{stem}.ids.png')
            visible=overlay(mask,ids,args.asset,view,out/f'{stem}.svg')
            verify_overlay(out/f'{stem}.svg',mask,ids)
            if view=='exterior' and args.asset=='fuse_blade_std':
                assert 'element' not in visible
            frames.append(dict(index=i,azimuth_deg=round(az%360,3),png=f'{stem}.png',svg=f'{stem}.svg',
                id_buffer=f'{stem}.ids.png',id_palette=['background']+ids,parts=visible))
            checks.append(dict(view=view,frame=i,overlay_mismatched_pixels=0,clipped=False,
                pixel_count={p:int(np.sum(mask==ids.index(p))) for p in visible}))
        manifest['views'][view]=frames
        contact_sheet(out,frames,view)
    visible={p for frames in manifest['views'].values() for fr in frames for p in fr['parts']}
    assert visible==set(model['parts']),f'Parts never visible: {set(model["parts"])-visible}'
    for frames in manifest['views'].values():
        for fr in frames:
            fr['sha256']={k:hashlib.sha256((out/fr[k]).read_bytes()).hexdigest() for k in ['png','svg','id_buffer']}
    (out/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
    (out/'validation.json').write_text(json.dumps({'asset_id':args.asset,'checks':checks,'visual_review':'pending'},indent=2)+'\n')
    preview(out,manifest)
    print(f'Validated {len(checks)} frames: {out}',flush=True)


if __name__=='__main__':
    main()
