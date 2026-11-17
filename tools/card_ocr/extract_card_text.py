"""Extract Japanese card text, keeping source images and raw OCR separate."""
import concurrent.futures,csv,hashlib,json,os,sys,time
from pathlib import Path
sys.path.insert(0,str(Path.home()/'AppData/Local/Temp/devilchildren-ocr-tools'))
from PIL import Image,ImageEnhance
import numpy as np
from rapidocr import RapidOCR,ModelType
SMALL=None;MEDIUM=None

def initialize():
 global SMALL,MEDIUM
 common={'Global.log_level':'error','Global.use_cls':False,'Global.text_score':0.25,
 'EngineConfig.onnxruntime.intra_op_num_threads':2,'EngineConfig.onnxruntime.inter_op_num_threads':1,
 'Rec.lang_type':'japan','Det.limit_type':'max','Det.limit_side_len':1280}
 SMALL=RapidOCR(params=common)
 MEDIUM=RapidOCR(params=dict(common,**{'Rec.model_type':ModelType.MEDIUM}))

def lines_of(res,scale=1,offset=(0,0),size=(1,1)):
 if not res.txts:return []
 out=[]
 for box,text,score in zip(res.boxes,res.txts,res.scores):
  box=np.asarray(box)/scale+np.asarray(offset)
  normalized=box/np.asarray(size)
  out.append({'text':text,'confidence':round(float(score),5),'box':normalized.round(5).tolist()})
 return out

def process(task):
 key,path=task
 try:
  with Image.open(path) as im:
   im=im.convert('RGB');w,h=im.size
   scale=min(3,2200/h)
   large=im.resize((round(w*scale),round(h*scale)),Image.Resampling.LANCZOS)
   full=lines_of(SMALL(np.asarray(large)),scale,size=(w,h))
   left,top,right,bottom=round(w*.205),round(h*.70),round(w*.974),round(h*.96)
   cut=im.crop((left,top,right,bottom));body_scale=4 if w<500 else 2
   cut=cut.resize((cut.width*body_scale,cut.height*body_scale),Image.Resampling.LANCZOS)
   body=lines_of(MEDIUM(np.asarray(cut)),body_scale,offset=(left,top),size=(w,h))
   body=[r for r in body if np.asarray(r['box'])[:,1].mean()<.947 and 'デビルチルドレン' not in r['text'] and 'テビルチルトレン' not in r['text']]
   fullbody=[r for r in full if np.asarray(r['box'])[:,0].mean()>.22 and .70<np.asarray(r['box'])[:,1].mean()<.947 and 'デビル' not in r['text']]
   if not body and fullbody:body=fullbody
   return {'image_sha256':key,'status':'ok','width':w,'height':h,'full_lines':full,'body_lines':body,'body_alternative':fullbody,
           'raw_text':'\n'.join(r['text'] for r in full),'body_text':'\n'.join(r['text'] for r in body),
           'body_mean_confidence':round(sum(r['confidence'] for r in body)/len(body),5) if body else 0}
 except Exception as exc:return {'image_sha256':key,'status':'error','error':str(exc)}

def main():
 sys.stdout.reconfigure(encoding='utf-8')
 dest=Path(r'C:\Users\user\Desktop\GoogleDrive\娛 GAME\DevilChildrenTCG')
 output=dest/'card_text';output.mkdir(exist_ok=True)
 cache=output/'ocr_raw.jsonl'
 with (dest/'download_manifest.csv').open(encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
 tasks={r['stored_sha256']:str(dest/r['local_file']) for r in rows if r['status']=='saved'}
 existing={}
 if cache.exists():
  for line in cache.read_text(encoding='utf-8').splitlines():
   try:
    rec=json.loads(line)
    if rec['status']=='ok':existing[rec['image_sha256']]=rec
   except (ValueError,KeyError):pass
 pending=[(key,path) for key,path in tasks.items() if key not in existing]
 print('OCR UNIQUE IMAGES',len(tasks),'already complete',len(existing),'pending',len(pending),flush=True)
 started=time.time()
 with concurrent.futures.ProcessPoolExecutor(max_workers=3,initializer=initialize) as pool,cache.open('a',encoding='utf-8') as f:
  futures={pool.submit(process,t):t for t in pending}
  for done,future in enumerate(concurrent.futures.as_completed(futures),1):
   result=future.result();f.write(json.dumps(result,ensure_ascii=False)+'\n');f.flush()
   if result['status']!='ok':print('OCR ERROR',result,flush=True)
   if done%25==0 or done==len(pending):
    print('OCR PROGRESS',done,'/',len(pending),'elapsed_seconds',round(time.time()-started,1),flush=True)
 print('OCR COMPLETE',flush=True)

if __name__=='__main__':main()
