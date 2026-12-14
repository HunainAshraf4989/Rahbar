#!/usr/bin/env python3
"""Independently paint every SVG in Chrome and compare it with the ID buffer.

Also exercise the local preview's view selector, rotation and hidden-part buttons.
Requires an installed Chrome and websocket-client; never contacts a provider.
"""
import argparse
import base64
import io
import json
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image
import websocket

ROOT=Path(__file__).resolve().parent.parent


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('asset')
    args=parser.parse_args()
    out=ROOT/'asset_gen/out/components'/args.asset
    manifest=json.loads((out/'manifest.json').read_text())
    cache=ROOT/'.cache'/f'browser-{args.asset}';cache.mkdir(parents=True,exist_ok=True)
    chrome=shutil.which('google-chrome') or shutil.which('chromium')
    if not chrome: raise RuntimeError('Chrome is required for browser verification')
    port=9337
    with (cache/'chrome.log').open('w') as log:
        process=subprocess.Popen([chrome,'--headless','--no-sandbox','--disable-gpu',
            '--disable-background-networking','--disable-renderer-backgrounding',
            '--disable-background-timer-throttling',f'--user-data-dir={cache / "profile"}',
            f'--remote-debugging-port={port}','about:blank'],stdout=log,stderr=log)
        try:
            for _ in range(100):
                try:
                    tabs=json.load(urllib.request.urlopen(f'http://127.0.0.1:{port}/json',timeout=1))
                    break
                except OSError: time.sleep(.1)
            else: raise RuntimeError('Chrome did not start')
            ws=websocket.create_connection(tabs[0]['webSocketDebuggerUrl'],suppress_origin=True,timeout=30)
            serial=0
            def call(method,params=None):
                nonlocal serial
                serial+=1;ws.send(json.dumps(dict(id=serial,method=method,params=params or {})))
                while True:
                    result=json.loads(ws.recv())
                    if result.get('id')==serial:
                        if 'error' in result: raise RuntimeError(result['error'])
                        return result.get('result',{})
            def evaluate(expression):
                value=call('Runtime.evaluate',dict(expression=expression,returnByValue=True,awaitPromise=True))
                if 'exceptionDetails' in value: raise RuntimeError(value['exceptionDetails'])
                return value['result'].get('value')
            call('Page.enable')
            call('Page.bringToFront')
            call('Emulation.setDeviceMetricsOverride',dict(width=manifest['width'],height=manifest['height'],deviceScaleFactor=1,mobile=False))
            checks=[]
            for view,frames in manifest['views'].items():
                for frame in frames:
                    svg=(out/frame['svg']).read_text()
                    palette=[(255,255,255)]+[((23+i*73)%251,(49+i*37)%251,(80+i*19)%251) for i in range(len(frame['id_palette'])-1)]
                    if max(max(p) for p in palette)>255: raise RuntimeError('Palette needs expansion')
                    css=''.join(f'#{pid}{{fill:rgb{palette[i]}}}' for i,pid in enumerate(frame['id_palette']) if i)
                    doc='<style>html,body{margin:0;background:white}svg{display:block}path{shape-rendering:crispEdges}'+css+'</style>'+svg
                    call('Runtime.evaluate',dict(expression=f'document.open();document.write({json.dumps(doc)});document.close()'))
                    evaluate('document.body.offsetHeight')
                    png=base64.b64decode(call('Page.captureScreenshot',dict(format='png'))['data'])
                    actual=np.asarray(Image.open(io.BytesIO(png)).convert('RGB'))
                    mask=np.asarray(Image.open(out/frame['id_buffer']))
                    expected=np.asarray(palette,dtype=np.uint8)[mask]
                    mismatches=int(np.any(actual!=expected,axis=2).sum())
                    if mismatches:
                        (cache/f'{view}_{frame["index"]}_failure.png').write_bytes(png)
                        raise AssertionError(f'{view}/{frame["index"]}: {mismatches} browser mask mismatches')
                    checks.append(dict(view=view,frame=frame['index'],browser_mask_mismatched_pixels=mismatches))
            call('Emulation.setDeviceMetricsOverride',dict(width=1280,height=1100,deviceScaleFactor=1,mobile=False))
            call('Page.navigate',dict(url=(out/'preview.html').as_uri()))
            for _ in range(100):
                if evaluate('document.readyState === "complete" && typeof D !== "undefined"'):break
                time.sleep(.05)
            for view,frames in manifest['views'].items():
                for i,frame in enumerate(frames):
                    state=evaluate(f'''(()=>{{$('view').value={json.dumps(view)};$('rotation').value={i};draw();return {{paths:[...document.querySelectorAll('.part')].map(p=>p.id), enabled:[...$('parts').children].filter(b=>!b.disabled).length}}}})()''')
                    assert sorted(state['paths'])==sorted(frame['parts'])
                    assert state['enabled']==len(frame['parts'])
            first=manifest['views']['cutaway'][0]
            target='element' if 'element' in first['parts'] else first['parts'][-1]
            evaluate(f"$('view').value='cutaway';$('rotation').value=0;chosen={json.dumps(target)};draw()")
            evaluate("new Promise(resolve=>{if($('picture').complete)resolve();else $('picture').onload=resolve})")
            screenshot=base64.b64decode(call('Page.captureScreenshot',dict(format='png'))['data'])
            (out/'preview_checked.png').write_bytes(screenshot)
            report=dict(asset_id=args.asset,frames_checked=len(checks),checks=checks,
                preview_controls='passed',hidden_parts_disabled=True,
                screenshot='preview_checked.png',trade_review='not performed')
            (out/'browser_validation.json').write_text(json.dumps(report,indent=2)+'\n')
            print(f'Chrome verified {len(checks)} overlays and all preview frames for {args.asset}')
            ws.close()
        finally:
            process.terminate()
            try:process.wait(timeout=10)
            except subprocess.TimeoutExpired:process.kill();process.wait()


if __name__=='__main__':main()
