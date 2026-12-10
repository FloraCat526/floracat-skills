#!/usr/bin/env node
'use strict';
const fs = require('node:fs');
const path = require('node:path');

function requireValue(condition, message) { if (!condition) throw new Error(message); }
function number(value, label, fallback) {
  const result = value === undefined ? fallback : value;
  requireValue(typeof result === 'number' && Number.isFinite(result), `${label} 必须是有限数字`);
  return result;
}
function text(value, label) { requireValue(typeof value === 'string' && value.trim(), `${label} 不能为空`); return value; }
function readImage(source, directory) {
  text(source, 'src');
  requireValue(!/^[a-z][a-z\d+.-]*:/i.test(source) && !source.startsWith('//'), '素材必须是本地文件，不能是 URL 或 data URI');
  const filename = path.resolve(directory, source), bytes = fs.readFileSync(filename);
  let mime;
  if (bytes.subarray(0, 8).equals(Buffer.from([137,80,78,71,13,10,26,10]))) mime = 'image/png';
  else if (bytes[0] === 255 && bytes[1] === 216 && bytes[2] === 255) mime = 'image/jpeg';
  else if (bytes.toString('ascii', 0, 4) === 'RIFF' && bytes.toString('ascii', 8, 12) === 'WEBP') mime = 'image/webp';
  requireValue(mime, `仅支持真实 PNG、WebP、JPEG 素材：${source}`);
  return `data:${mime};base64,${bytes.toString('base64')}`;
}
function prepare(input, directory) {
  requireValue(input && input.version === 1, 'version 必须为 1');
  const canvas = {width:number(input.canvas?.width, 'canvas.width'),height:number(input.canvas?.height, 'canvas.height')};
  requireValue(canvas.width > 0 && canvas.height > 0, '画布尺寸必须大于 0');
  const durationMs = number(input.durationMs, 'durationMs');
  requireValue(durationMs > 0, 'durationMs 必须大于 0');
  const fit = input.fit ?? 'contain';
  requireValue(['contain','cover'].includes(fit), 'fit 只支持 contain 或 cover');
  requireValue(Array.isArray(input.motions ?? []), 'motions 必须是数组');
  const motionIds = new Set();
  const defaults = {dx:0,dy:0,scale:1,rotate:0,opacity:1,blur:0};
  const motions = (input.motions ?? []).map(motion => {
    const id = text(motion.id, 'motion.id');
    requireValue(!motionIds.has(id), `重复 motion id：${id}`); motionIds.add(id);
    requireValue(Array.isArray(motion.pivot) && motion.pivot.length === 2, `${id}.pivot 需要两个画布坐标`);
    const pivot = motion.pivot.map((n,i)=>number(n, `${id}.pivot[${i}]`));
    const easing = motion.easing ?? 'ease-out-cubic';
    requireValue(['linear','ease-out-cubic','ease-in-out-cubic'].includes(easing), `${id} 的 easing 不支持`);
    requireValue(Array.isArray(motion.keyframes) && motion.keyframes.length, `${id} 缺少关键帧`);
    let previous = -1;
    const keyframes = motion.keyframes.map(key => {
      const at = number(key.at, `${id}.at`);
      requireValue(at >= 0 && at <= durationMs && at > previous, `${id} 时间必须严格递增且位于时间线内`); previous = at;
      const frame = {at};
      for (const [field, fallback] of Object.entries(defaults)) frame[field] = number(key[field], `${id}.${field}`, fallback);
      requireValue(frame.scale > 0 && frame.opacity >= 0 && frame.opacity <= 1 && frame.blur >= 0, `${id} 的 scale、opacity 或 blur 超出范围`);
      return frame;
    });
    for (const [key,value] of Object.entries(defaults)) requireValue(Math.abs(keyframes.at(-1)[key]-value) < 1e-9, `${id} 的最后一帧 ${key} 必须回到 ${value}`);
    return {id,pivot,easing,keyframes};
  });
  requireValue(Array.isArray(input.layers) && input.layers.length, 'layers 不能为空');
  const layerIds = new Set(), imageCache = new Map();
  const asset = src => { if (!imageCache.has(src)) imageCache.set(src, readImage(src,directory)); return imageCache.get(src); };
  const layers = input.layers.map((layer,index) => {
    const id = text(layer.id,'layer.id'); requireValue(!layerIds.has(id), `重复 layer id：${id}`); layerIds.add(id);
    requireValue(['background','element'].includes(layer.role), `${id}.role 不支持`);
    const rectangle = {};
    for (const field of ['x','y','width','height','z']) rectangle[field] = number(layer[field], `${id}.${field}`);
    requireValue(Number.isInteger(rectangle.z), `${id}.z 必须是整数`);
    requireValue(rectangle.width > 0 && rectangle.height > 0, `${id} 的尺寸必须为正数`);
    if (layer.motionId !== undefined) requireValue(motionIds.has(layer.motionId), `${id} 引用了未知 motionId`);
    return {id,name:layer.name ?? id,role:layer.role,...rectangle,motionId:layer.motionId,src:asset(layer.src),order:index};
  }).sort((a,b)=>a.z-b.z || a.order-b.order);
  const floor = layers.find(l=>l.role==='background' && !l.motionId && l.x<=0 && l.y<=0 && l.x+l.width>=canvas.width && l.y+l.height>=canvas.height);
  requireValue(floor, '需要一张静止且覆盖整个画布的 background 底图');
  requireValue(layers.every((layer,index)=>layer.role!=='element' || index>layers.indexOf(floor)), '完整底图必须位于所有元素下方，包括相同 z 时的清单顺序');
  return {version:1,title:input.title ?? '图片元素拼合',canvas,durationMs,autoplay:input.autoplay !== false,controls:input.controls !== false,fit,backgroundColor:input.backgroundColor ?? '#11151d',poster:input.poster ? asset(input.poster) : null,motions,layers};
}
function build(manifestPath, outputPath) {
  const manifest = path.resolve(manifestPath), out = path.resolve(outputPath);
  const data = prepare(JSON.parse(fs.readFileSync(manifest,'utf8')),path.dirname(manifest));
  const template = fs.readFileSync(path.join(__dirname,'../assets/player.html'),'utf8');
  const serialized = JSON.stringify(data).replace(/</g,'\\u003c').replace(/\u2028/g,'\\u2028').replace(/\u2029/g,'\\u2029');
  const html = template.replace('__ASSEMBLY_DATA__',()=>serialized);
  requireValue(html !== template, 'HTML 模板缺少数据占位符');
  fs.mkdirSync(path.dirname(out),{recursive:true}); fs.writeFileSync(out,html);
  return {output:out,layers:data.layers.length,durationMs:data.durationMs,bytes:Buffer.byteLength(html),offline:true};
}
if (require.main === module) {
  const args = process.argv.slice(2), outputIndex = args.indexOf('--out');
  if (args.includes('--help') || !args.length) { console.log('用法: node build_html.cjs scene.json --out index.html'); process.exit(args.length ? 0 : 1); }
  try { requireValue(args[0] && outputIndex===1 && args[2] && args.length===3,'用法: node build_html.cjs scene.json --out index.html'); console.log(JSON.stringify(build(args[0],args[2]),null,2)); }
  catch (error) { console.error(`构建失败：${error.message}`); process.exitCode=1; }
}
module.exports={prepare,build};
