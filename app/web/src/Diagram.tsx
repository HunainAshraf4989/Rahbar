import { createElement, useEffect, useLayoutEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { RotateCcw, RotateCw, ScanLine } from 'lucide-react';
import type { AssetManifest, VisualTarget } from './api/contracts.generated';
import { partCaption } from './partNotes';
import { copy } from './copy';
import type { Language } from './copy';

type View = AssetManifest['views'][number];
type Frame = { image: HTMLImageElement; overlay: Document };

async function decode(view: View): Promise<[View, Frame]> {
  const image = new Image();
  image.src = view.image;
  const overlay = new DOMParser().parseFromString(view.overlay, 'image/svg+xml');
  await image.decode();
  return [view, {image, overlay}];
}

const geometry: Record<string, string[]> = {
  g: ['transform'],
  path: ['d', 'transform', 'fillRule'],
  polygon: ['points', 'transform'],
  polyline: ['points', 'transform'],
  rect: ['x', 'y', 'width', 'height', 'rx', 'ry', 'transform'],
  circle: ['cx', 'cy', 'r', 'transform'],
  ellipse: ['cx', 'cy', 'rx', 'ry', 'transform'],
};

function outline(element: Element, key: number): ReactNode {
  const tag = element.localName;
  const allowed = Object.hasOwn(geometry, tag) ? geometry[tag] : undefined;
  if (!allowed) return null;
  const props: Record<string, string | number> = { key };
  for (const name of allowed) {
    const value = element.getAttribute(name === 'fillRule' ? 'fill-rule' : name);
    if (value !== null) props[name] = value;
  }
  // Scanline masks are adjacent one-pixel strips. Antialiasing their shared
  // edges would leave seams that the outline filter treats as borders.
  if (tag === 'path' && /v1h-\d+zM/.test(String(props.d))) {
    props.shapeRendering = 'crispEdges';
  }
  return createElement(tag, props, tag === 'g' ? Array.from(element.children, outline) : undefined);
}

export function Diagram({ asset, active, language, explore, loading, onDecoded }: {
  explore: boolean;
  onDecoded: (asset: AssetManifest) => void;
  loading?: boolean; asset?: AssetManifest; active?: VisualTarget | null; language: Language;
}) {
  const t = copy[language];
  const [selected, select] = useState('exterior');
  const [inspection, inspect] = useState<{ id: string; above: boolean }>();
  const tooltip = useRef<HTMLDivElement>(null);
  const pointer = useRef<{ clientX: number; clientY: number } | null>(null);
  function positionCaption() {
    const tip = tooltip.current;
    const stage = tip?.parentElement;
    if (!tip || !stage) return;
    const point = pointer.current;
    tip.toggleAttribute('data-floating', !!point);
    if (!point) {
      tip.style.transform = '';
      return;
    }
    const bounds = stage.getBoundingClientRect();
    const x = point.clientX - bounds.left;
    const y = point.clientY - bounds.top;
    const width = tip.offsetWidth;
    const height = tip.offsetHeight;
    const left = x + width + 18 > bounds.width && x >= width + 18 ? x - width - 14 : x + 14;
    const top = y + height + 22 <= bounds.height ? y + 18 : y - height - 12;
    const clamp = (value: number, limit: number) => Math.max(4, Math.min(value, limit - 4));
    tip.style.transform = `translate(${clamp(left, bounds.width - width)}px, ${clamp(top, bounds.height - height)}px)`;
  }
  useLayoutEffect(positionCaption, [inspection, language]);
  const [angle, setAngle] = useState<number>();
  const drag = useRef<{ x: number; angle: number } | null>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const [decoded, setDecoded] = useState<{ asset: AssetManifest; frames: Map<View, Frame> }>();
  useEffect(() => {
    if (!asset) return;
    let cancelled = false;
    void Promise.allSettled(asset.views.map(decode)).then(results => {
      if (cancelled) return;
      const frames = new Map<View, Frame>();
      for (const entry of results) {
        if (entry.status === 'fulfilled') frames.set(...entry.value);
      }
      setDecoded({asset, frames});
      onDecoded(asset);
    });
    return () => { cancelled = true; };
  }, [asset, onDecoded]);
  const ready = decoded?.asset === asset ? decoded?.frames : undefined;
  const targetView = active && active.asset_id === asset?.asset_id && active.asset_version === asset.asset_version
    && asset.parts.some(part => part.part_id === active.part_id)
    ? asset.views.find(view => view.view_id === active.view_id && (view.frame_id ?? null) === (active.frame_id ?? null)
      && view.visible_parts.includes(active.part_id))
    : undefined;
  const view = targetView ?? asset?.views.find(item => item.view_id === selected) ?? asset?.views[0];
  const frames = asset?.views.filter(v => v.view_id === view?.view_id && v.frame_id != null && ready?.has(v)) ?? [];
  const frameCount = frames.length;
  const initial = Math.max(0, view ? frames.indexOf(view) : 0);
  const step = (delta: number) => setAngle(previous => ((previous ?? initial) + delta + frameCount) % frameCount);
  useEffect(() => { setAngle(undefined); }, [view?.view_id]);
  const displayed = angle !== undefined && frames[angle] ? frames[angle] :
    view && ready?.has(view) ? view : frames[0];
  const frame = displayed && ready?.get(displayed);
  useLayoutEffect(() => {
    if (!frame || !canvas.current) return;
    const {width, height} = canvas.current;
    const context = canvas.current.getContext('2d');
    context?.clearRect(0, 0, width, height);
    context?.drawImage(frame.image, 0, 0, width, height);
  }, [frame]);
  const cachedOverlay = frame?.overlay;
  const box = displayed ? '0 0 ' + displayed.width + ' ' + displayed.height : '';
  useLayoutEffect(() => { inspect(undefined); }, [frame, explore]);
  const overlay = cachedOverlay?.documentElement.getAttribute('viewBox') === box ? cachedOverlay : null;
  const hovered = explore && inspection;
  const partId = hovered ? hovered.id : targetView && active?.part_id;
  const selectedPart = partId ? overlay?.getElementById(partId) : null;
  const part = selectedPart && asset?.parts.find(item => item.part_id === partId);
  const caption = part && asset && partCaption(asset.asset_id, part, language);
  const viewName = (name: string) => name === 'cutaway' ? t.cutaway : name === 'exterior' ? t.exterior : name.replace(/[_-]/g, ' ');

  return <section className="panel diagram" aria-labelledby="diagram-title">
    <div className="panel-heading">
      <h2 id="diagram-title"><ScanLine size={18} aria-hidden="true" />{t.visual}</h2>
      {asset && <div className="view-switch" role="group" aria-label={t.visual}>
        {asset.views.filter((v, i, all) => all.findIndex(x => x.view_id === v.view_id) === i).map(item => <button type="button" key={item.view_id}
          aria-pressed={view?.view_id === item.view_id}
          disabled={!!targetView}
          onClick={() => { select(item.view_id); setAngle(undefined); }}>{viewName(item.view_id)}</button>)}
      </div>}
    </div>
    <div className="diagram-stage">
      {(!ready && (asset || loading)) &&
        <div className="diagram-loading" role="status">{language === 'ur' ? 'تصویر لوڈ ہو رہی ہے…' : 'Loading diagram…'}</div>}
      {view && displayed && frame ? <div className="diagram-art" style={{ aspectRatio: displayed ? displayed.width + '/' + displayed.height : undefined }}
        data-rotatable={frameCount > 1}
        onPointerDown={event => {
          if (event.button !== 0) return;
          if (!(event.target as Element).closest('[data-part]')) inspect(undefined);
          if (frameCount < 2) return;
          drag.current = { x: event.clientX, angle: angle ?? initial };
          event.currentTarget.setPointerCapture(event.pointerId);
        }}
        onPointerMove={event => {
          if (!drag.current || !frameCount) return;
          const index = drag.current.angle + Math.round((event.clientX - drag.current.x) / 12);
          setAngle(((index % frameCount) + frameCount) % frameCount);
        }}
        onPointerLeave={event => { if (event.pointerType !== 'touch') inspect(undefined); }}
        onPointerCancel={() => inspect(undefined)}
        onKeyDown={event => { if (event.key === 'Escape') inspect(undefined); }}
        onLostPointerCapture={() => { drag.current = null; }}>
        <canvas ref={canvas} width={displayed.width} height={displayed.height} role="img"
          aria-label={asset?.variant + ' · ' + viewName(view.view_id)} />
        {explore && overlay && asset && <svg className="part-hits" viewBox={box}>
          {asset.parts.map(item => {
            const shape = overlay.getElementById(item.part_id);
            if (!shape) return null;
            const info = partCaption(asset.asset_id, item, language);
            const show = (target: SVGGElement) => {
              const bounds = target.getBoundingClientRect();
              const area = target.ownerSVGElement!.getBoundingClientRect();
              inspect({ id: item.part_id, above: bounds.top + bounds.height / 2 > area.top + area.height / 2 });
            };
            return <g key={item.part_id} data-part={item.part_id} tabIndex={0} role="img"
              aria-label={[info.name, info.description].filter(Boolean).join('. ')}
              onPointerEnter={event => {
                if (drag.current) return;
                pointer.current = event.pointerType === 'mouse' ? { clientX: event.clientX, clientY: event.clientY } : null;
                show(event.currentTarget);
              }}
              onPointerMove={event => {
                if (drag.current || event.pointerType !== 'mouse') return;
                pointer.current = { clientX: event.clientX, clientY: event.clientY };
                positionCaption();
              }}
              onPointerLeave={event => { if (event.pointerType !== 'touch') inspect(undefined); }}
              onPointerDown={event => { if (event.button === 0) show(event.currentTarget); }}
              onFocus={event => {
                if (event.currentTarget.matches(':focus-visible')) pointer.current = null;
                show(event.currentTarget);
              }}
              onBlur={() => inspect(undefined)}>
              {outline(shape, 0)}
            </g>;
          })}
        </svg>}
        {selectedPart && <svg className="part-overlay" viewBox={box} aria-hidden="true">
          <defs>
            <filter id="part-outline" filterUnits="userSpaceOnUse" x="0" y="0"
              width={displayed.width} height={displayed.height} colorInterpolationFilters="sRGB">
              <feMorphology in="SourceAlpha" operator="dilate" radius={hovered ? 1 : 2.5} result="outer"/>
              <feComposite in="outer" in2="SourceAlpha" operator="out" result="edge"/>
              <feFlood floodColor="#b77108" floodOpacity={hovered ? 0.65 : 1} result="gold"/>
              <feComposite in="gold" in2="edge" operator="in" result="border"/>
              <feFlood floodColor="#ffb328" floodOpacity={hovered ? 0 : 0.36} result="tint"/>
              <feComposite in="tint" in2="SourceAlpha" operator="in" result="fill"/>
              <feMerge><feMergeNode in="fill"/><feMergeNode in="border"/></feMerge>
            </filter>
          </defs>
          <g filter="url(#part-outline)">{outline(selectedPart, 0)}</g>
        </svg>}
      </div> : !loading && ready && <div className="diagram-empty"><ScanLine size={30} aria-hidden="true" />{t.diagramUnavailable}</div>}
      {hovered && caption ? (
        <div ref={tooltip} className="part-caption" data-above={hovered.above} role="tooltip">
          <strong>{caption.name}</strong>
          {caption.description && <span>{caption.description}</span>}
        </div>
      ) : part && view &&
        <span className="part-label" role="status"><span />{language === 'ur' ? part.label_ur : part.label_en}</span>}
    </div>
    {view && frameCount > 1 && <div className="rotation-controls">
      <button type="button" className="button secondary"
        aria-label={language === 'ur' ? 'بائیں گھمائیں' : 'Rotate left'} onClick={() => step(-1)}><RotateCcw size={17} /></button>
      <span>{language === 'ur' ? 'گھمانے کے لیے کھینچیں' : 'Drag to rotate'}</span>
      <button type="button" className="button secondary"
        aria-label={language === 'ur' ? 'دائیں گھمائیں' : 'Rotate right'} onClick={() => step(1)}><RotateCw size={17} /></button>
    </div>}
  </section>;
}
