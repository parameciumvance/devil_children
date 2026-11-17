"""Download original Devil Children card scans through a verified Edge session."""
import argparse, asyncio, csv, hashlib, io, json, re, shutil, sys, time
from collections import defaultdict
from pathlib import Path
from urllib.parse import quote, unquote, urljoin, urlsplit

TOOLS = Path.home() / 'AppData/Local/Temp/devilchildren-tools'
sys.path.insert(0, str(TOOLS))
from bs4 import BeautifulSoup
from PIL import Image
from playwright.async_api import async_playwright

BASE = 'https://megatenwiki.com'
MAIN = BASE + '/wiki/Shin_Megami_Tensei_Devil_Children_Card_Game'
RELEASES = [
 ('01_Goumaden', 'Cards in Shin Megami Tensei Devil Children Card Game: Goumaden'),
 ('02_Maohfuin', 'Cards in Shin Megami Tensei Devil Children Card Game: Maohfūin'),
 ('03_Messiah_Kakusei', 'Cards in Shin Megami Tensei Devil Children Card Game: Messiah Kakusei'),
 ('04_Maden_Fukkatsu', 'Cards in Shin Megami Tensei Devil Children Card Game: Maden Fukkatsu'),
 ('05_Byakusei_no_Monshou', 'Cards in Shin Megami Tensei Devil Children Card Game: Byakusei no Monshou'),
 ('06_Kakushin_Joshou', 'Cards in Shin Megami Tensei Devil Children Card Game: Kakushin Joshou'),
 ('07_D_Children_Ver_I', 'Cards in Shin Megami Tensei D-Children Card Game: Ver. I'),
 ('08_D_Children_Ver_II', 'Cards in Shin Megami Tensei D-Children Card Game: Ver. II'),
 ('09_Promo_Cards', 'Promo Cards in Shin Megami Tensei Devil Children Card Game'),
]

def digest(data):
 return hashlib.sha256(data).hexdigest()

def original_url(src):
 url=urljoin(BASE,src)
 parts=urlsplit(url)
 path=parts.path
 if '/thumb/' in path:
  parent,tail=path.split('/thumb/',1)
  chunks=tail.split('/')
  if len(chunks) != 4:
   raise ValueError('Unexpected MediaWiki thumbnail URL: '+url)
  path=parent+'/'+ '/'.join(chunks[:3])
 return parts._replace(path=path,query='',fragment='').geturl()

def parse_cards(html,folder,page_url):
 soup=BeautifulSoup(html,'html.parser')
 entries=[]
 for table in soup.select('.mw-parser-output table.wikitable'):
  rows=table.find_all('tr')
  if not rows or 'Card' not in rows[0].get_text(' ',strip=True):
   continue
  section=table.find_previous(['h2','h3','h4'])
  section=section.get_text(' ',strip=True).replace('[edit]','').strip() if section else ''
  for row in rows:
   cells=row.find_all(['td','th'],recursive=False)
   if len(cells)<2 or cells[0].name!='td':
    continue
   card_id=cells[0].get_text(' ',strip=True)
   if not card_id:
    card_id='—'
   images=cells[1].find_all('img')
   common={'release':folder,'section':section,'card_id':card_id,
           'name_ja':cells[2].get_text(' ',strip=True) if len(cells)>2 else '',
           'name_en':cells[3].get_text(' ',strip=True) if len(cells)>3 else '',
           'page_url':page_url}
   if not images:
    entries.append(dict(common,status='missing_on_wiki',source_url='',local_file=''))
   for img in images:
    src=img.get('src') or img.get('data-src')
    if not src: raise ValueError('Card image has no URL')
    source=original_url(src)
    if urlsplit(source).hostname!='megatenwiki.com':
     raise ValueError('Unexpected image host: '+source)
    entries.append(dict(common,status='pending',source_url=source,local_file=''))
 return entries

def encode_image(data):
 with Image.open(io.BytesIO(data)) as im:
  im.load()
  width,height=im.size
  fmt=im.format
  ext={'PNG':'.png','JPEG':'.jpg','WEBP':'.webp','GIF':'.gif'}.get(fmt)
  if ext is None: raise ValueError('Unsupported image format: '+str(fmt))
  meta={'original_bytes':len(data),'width':width,'height':height,'original_format':fmt,
        'source_sha256':digest(data),'conversion':'original'}
  if fmt=='PNG' and len(data)>=128*1024 and im.mode in ('RGB','RGBA','P','L','LA'):
   source=im.convert('RGBA')
   out=io.BytesIO()
   options={'format':'WEBP','lossless':True,'quality':100,'method':4,'exact':True}
   for key in ('icc_profile','exif'):
    if im.info.get(key): options[key]=im.info[key]
   source.save(out,**options)
   candidate=out.getvalue()
   if len(candidate)<=len(data)*0.90:
    with Image.open(io.BytesIO(candidate)) as check:
     check.load()
     if check.size!=source.size or check.convert('RGBA').tobytes()!=source.tobytes():
      raise ValueError('Lossless WebP pixel verification failed')
    data=candidate; ext='.webp'; meta['conversion']='lossless_webp_pixel_verified'
  meta.update(stored_bytes=len(data),stored_sha256=digest(data),stored_format=ext[1:])
  return data,ext,meta

def save_outputs(dest,entries):
 fields=['release','section','card_id','name_ja','name_en','status','local_file','width','height',
         'original_format','stored_format','original_bytes','stored_bytes','conversion',
         'source_url','page_url','source_sha256','stored_sha256','error']
 with (dest/'download_manifest.csv').open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore'); w.writeheader(); w.writerows(entries)
 summary={'source':MAIN,'releases':[]}
 for folder,title in RELEASES:
  rows=[e for e in entries if e['release']==folder]
  saved=[e for e in rows if e['status']=='saved']
  summary['releases'].append({'folder':folder,'card_rows':len(rows),'saved':len(saved),
   'missing_on_wiki':sum(e['status']=='missing_on_wiki' for e in rows),
   'failed':sum(e['status']=='failed' for e in rows),
   'original_bytes':sum(e['original_bytes'] for e in saved),
   'stored_bytes':sum(e['stored_bytes'] for e in saved),
   'webp_converted':sum(e['conversion']=='lossless_webp_pixel_verified' for e in saved)})
 for k in ('card_rows','saved','missing_on_wiki','failed','original_bytes','stored_bytes','webp_converted'):
  summary[k]=sum(r[k] for r in summary['releases'])
 summary['saved_bytes']=summary['original_bytes']-summary['stored_bytes']
 summary['saved_percent']=round(summary['saved_bytes']/summary['original_bytes']*100,2) if summary['original_bytes'] else 0
 summary['unique_original_images']=len({e['source_url'] for e in entries if e['status']=='saved'})
 summary['conversion_policy']='PNG >=128 KiB; lossless WebP only when >=10% smaller; exact RGBA pixel verification; no resizing.'
 (dest/'download_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
 readme=(
  'Devil Children TCG card scans\n\nSource: '+MAIN+'\n\n'
  'Cards are grouped by release in cards/. Goumaden includes its Carddass Booster cards.\n'
  'Alternative artworks are separate files. Shared scans appearing in multiple releases are included in each relevant folder.\n'
  'Only card-table scans are downloaded; packaging, icons and other illustrations are excluded.\n'
  'Original image resolution is preserved. Eligible PNGs use lossless WebP only when at least 10% smaller.\n'
  'Every converted image was decoded and compared pixel-for-pixel in RGBA with its source.\n'
  'Small PNGs, unsupported PNG modes, and PNGs without worthwhile savings retain the original file.\n'
  'Manifest: download_manifest.csv (UTF-8 BOM, Excel compatible); statistics: download_summary.json.\n'
  'Missing scans on the wiki and download failures are explicitly listed in the manifest.\n'
  'A saved count includes different variants and a shared image once per relevant release.\n\n'
  f"Saved: {summary['saved']}; missing on wiki: {summary['missing_on_wiki']}; download failures: {summary['failed']}\n"
  f"Original files: {summary['original_bytes']:,} bytes; stored: {summary['stored_bytes']:,} bytes; saved: {summary['saved_percent']}%\n"
  'Rights to original card artwork remain with their respective rights holders.\n')
 (dest/'README.txt').write_text(readme,encoding='utf-8-sig')
 return summary

async def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--destination',type=Path,required=True)
 parser.add_argument('--cdp',default='http://127.0.0.1:9224')
 args=parser.parse_args(); dest=args.destination.resolve(); dest.mkdir(parents=True,exist_ok=True)
 journal=dest/'download_progress.jsonl'
 previous={}
 if journal.exists():
  for line in journal.read_text(encoding='utf-8').splitlines():
   try:
    rec=json.loads(line)
    file=dest/rec['local_file']
    if file.is_relative_to(dest) and file.is_file() and digest(file.read_bytes())==rec['stored_sha256']:
     previous[rec['source_url']]=rec
   except (ValueError,KeyError,OSError): pass
 entries=[]
 async with async_playwright() as p:
  browser=await p.chromium.connect_over_cdp(args.cdp)
  context=browser.contexts[0]
  page=next((x for x in context.pages if 'megatenwiki.com' in x.url),None)
  if page is None: page=await context.new_page()
  for folder,title in RELEASES:
   url=BASE+'/wiki/'+quote(title.replace(' ','_'),safe=':_().')
   await page.goto(url,wait_until='domcontentloaded',timeout=60000)
   await page.wait_for_selector('.mw-parser-output',timeout=120000)
   parsed=parse_cards(await page.content(),folder,url)
   if not parsed: raise ValueError('No card rows found: '+url)
   entries.extend(parsed)
   print('INVENTORY',folder,len(parsed),'images',sum(e['status']=='pending' for e in parsed),flush=True)
  inventory=dest/'download_inventory.json'
  inventory.write_text(json.dumps(entries,ensure_ascii=False,indent=2),encoding='utf-8')
  groups=defaultdict(list)
  for e in entries:
   if e['status']=='pending': groups[e['source_url']].append(e)
  print('TOTAL',len(entries),'entries;',len(groups),'unique original images',flush=True)
  sem=asyncio.Semaphore(4); done=0
  async def process(url,rows):
   nonlocal done
   async with sem:
    try:
     old=previous.get(url)
     if old:
      data=(dest/old['local_file']).read_bytes(); ext=Path(old['local_file']).suffix
      meta={k:old[k] for k in ['original_bytes','width','height','original_format','source_sha256','conversion','stored_bytes','stored_sha256','stored_format']}
     else:
      for attempt in range(3):
       response=await context.request.get(url,timeout=60000)
       try:
        if response.status==200 and response.headers.get('content-type','').startswith('image/'):
         data=await response.body(); break
        if attempt==2: raise ValueError('Image HTTP status '+str(response.status))
       finally: await response.dispose()
       await asyncio.sleep(2*(attempt+1))
      data,ext,meta=await asyncio.to_thread(encode_image,data)
     stem=unquote(Path(urlsplit(url).path).stem)
     stem=re.sub(r'[<>:"/\\|?*\x00-\x1f]','_',stem).rstrip(' .')[:160]
     for e in rows:
      file_id=e['card_id'] if e['card_id'] not in ('—','-','?') else 'Unnumbered'
      file_id=re.sub(r'[<>:"/\\|?*\x00-\x1f]','_',file_id).rstrip(' .')
      relative=Path('cards')/e['release']/(file_id+'__'+stem+ext)
      path=dest/relative; path.parent.mkdir(parents=True,exist_ok=True)
      if path.exists() and digest(path.read_bytes())!=meta['stored_sha256']:
       raise ValueError('Refusing to overwrite different existing file: '+str(relative))
      if not path.exists():
       temp=path.with_suffix(path.suffix+'.part'); temp.write_bytes(data); temp.replace(path)
      e.update(meta,status='saved',local_file=relative.as_posix())
      with journal.open('a',encoding='utf-8') as f: f.write(json.dumps(e,ensure_ascii=False)+'\n')
    except Exception as exc:
     for e in rows: e.update(status='failed',error=str(exc))
     print('FAILED',url,str(exc),flush=True)
    done+=1
    if done%25==0 or done==len(groups):
     print('PROGRESS',done,'/',len(groups),'unique images;',sum(e['status']=='saved' for e in entries),'files saved',flush=True)
  await asyncio.gather(*(process(url,rows) for url,rows in groups.items()))
  summary=save_outputs(dest,entries)
  print('SUMMARY',json.dumps(summary,ensure_ascii=False),flush=True)
  if summary['failed']: return 2
 return 0

if __name__=='__main__':
 sys.stdout.reconfigure(encoding='utf-8')
 try: sys.exit(asyncio.run(main()))
 except Exception as exc:
  print('ERROR',str(exc),file=sys.stderr,flush=True); sys.exit(1)

