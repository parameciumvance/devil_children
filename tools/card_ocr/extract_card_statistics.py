import sys,csv,json,unicodedata,re,time,concurrent.futures
from pathlib import Path
sys.path.insert(0,r'C:\Users\user\AppData\Local\Temp\devilchildren-ocr-tools')
from PIL import Image
import numpy as np
from rapidocr import RapidOCR,ModelType
ENGINE=None

def init():
 global ENGINE
 ENGINE=RapidOCR(params={'Global.log_level':'error','Global.use_det':False,'Global.use_cls':False,'Global.text_score':.01,'Rec.lang_type':'japan','Rec.model_type':ModelType.MEDIUM,'EngineConfig.onnxruntime.intra_op_num_threads':2,'EngineConfig.onnxruntime.inter_op_num_threads':1})

def run(t):
 key,path=t
 try:
  im=Image.open(path).convert('RGB');w,h=im.size;out={}
  for f,b in [('attack',(.055,.755,.195,.805)),('hp',(.055,.841,.195,.89)),('score',(.075,.90,.165,.943))]:
   cut=im.crop(tuple(round(v*(w if i%2==0 else h)) for i,v in enumerate(b)));cut=cut.resize((cut.width*4,cut.height*4))
   o=ENGINE(np.asarray(cut));text=unicodedata.normalize('NFKC',''.join(o.txts or [])).strip();conf=round(float(o.scores[0]),5) if o.scores is not None and len(o.scores) else 0
   valid=bool(re.fullmatch(r'[0-9]{1,3}',text)) and conf>=.95
   if valid:
    num=int(text)
    valid=(0<=num<=200 and num%10==0) if f in ('attack','hp') else 0<=num<=9
   out[f]={'raw_text':text,'confidence':conf,'value':int(text) if valid else None}
  return {'image_sha256':key,'fields':out,'status':'ok'}
 except Exception as e:return {'image_sha256':key,'status':'error','error':str(e)}

def main():
 sys.stdout.reconfigure(encoding='utf-8');d=Path(r'C:\Users\user\Desktop\GoogleDrive\娛 GAME\DevilChildrenTCG');p=d/'card_text'
 rows=list(csv.DictReader((d/'download_manifest.csv').open(encoding='utf-8-sig')));raw={o['image_sha256']:o for o in map(json.loads,(p/'ocr_raw.jsonl').read_text(encoding='utf-8').splitlines())}
 tasks={}
 for r in rows:
  if r['status']!='saved':continue
  o=raw[r['stored_sha256']]
  if any('仲魔' in l['text'] and sum(q[1] for q in l['box'])/4<.115 for l in o['full_lines']):tasks[r['stored_sha256']]=str(d/r['local_file'])
 cache=p/'ocr_stats_raw.jsonl';existing=set()
 if cache.exists():existing={json.loads(l)['image_sha256'] for l in cache.read_text(encoding='utf-8').splitlines()}
 tasks=[(k,v) for k,v in tasks.items() if k not in existing];print('STAT OCR',len(tasks),flush=True);start=time.time()
 with concurrent.futures.ProcessPoolExecutor(max_workers=3,initializer=init) as pool,cache.open('a',encoding='utf-8') as f:
  futures=[pool.submit(run,t) for t in tasks]
  for i,v in enumerate(concurrent.futures.as_completed(futures),1):
   f.write(json.dumps(v.result(),ensure_ascii=False)+'\n');f.flush()
   if i%50==0 or i==len(tasks):print('STATS',i,len(tasks),round(time.time()-start,1),flush=True)
if __name__=='__main__':main()
