import sys,json,csv,re
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0,r'C:\Users\user\AppData\Local\Temp\devilchildren-tools')
from playwright.sync_api import sync_playwright,expect
root=Path(r'C:\Users\user\Desktop\GoogleDrive\娛 GAME\DevilChildrenTCG');d=root/'card_text';temp=Path(r'C:\Users\user\AppData\Local\Temp')
manifest=list(csv.DictReader((root/'download_manifest.csv').open(encoding='utf-8-sig')));records=json.loads((d/'cards_bilingual.json').read_text(encoding='utf-8'));summary=json.loads((d/'translation_summary.json').read_text(encoding='utf-8'))
assert len(records)==len(manifest)==1156
assert len({r['entry_id'] for r in records})==1156
for m,r in zip(manifest,records):
 assert all(m[k]==r[k] for k in ['release','card_id','name_ja','name_en','local_file','source_status'] if k!='source_status')
 assert m['status']==r['source_status']
 assert r['name_zh_tw'] and r['effect_zh_tw']
 if r['local_file']:assert (root/r['local_file']).is_file()
for file,count in [('卡片文字_日中對照.csv',1156),('待核對卡片.csv',512),('網站缺圖清單.csv',175)]:
 assert (d/file).read_bytes().startswith(b'\xef\xbb\xbf');data=list(csv.DictReader((d/file).open(encoding='utf-8-sig',newline='')));assert len(data)==count,(file,len(data))
html=(d/'卡片中文翻譯.html').read_text(encoding='utf-8');assert '@@DATA@@' not in html
payload=re.search(r'<script id="card-data" type="application/json">(.*?)</script>',html,re.S).group(1);embedded=json.loads(payload)
assert len(embedded)==1156
for r,e in zip(records,embedded):
 for key in e:assert r[key]==e[key],(key,r['card_id'])
print('DATA CHECKS PASSED',flush=True)
errors=[]
with sync_playwright() as p:
 browser=p.chromium.launch(executable_path=r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',headless=True)
 page=browser.new_page(viewport={'width':1440,'height':1050},device_scale_factor=1)
 page.on('pageerror',lambda e:errors.append(str(e)))
 page.goto((d/'卡片中文翻譯.html').as_uri(),wait_until='load')
 page.wait_for_selector('.card');assert page.locator('.card').count()==40
 page.locator('.card img').first.wait_for(state='visible');page.wait_for_timeout(500)
 assert page.locator('.card').first.locator('h2').inner_text()==records[0]['name_zh_tw'],page.locator('.card').first.locator('h2').inner_text()
 assert '熱屬性' in page.locator('.card').first.locator('.zh').inner_text()
 assert page.evaluate('Array.from(document.images).filter(i=>i.complete && !i.naturalWidth).length')==0
 page.screenshot(path=str(temp/'devilchildren-translation-preview.png'),full_page=False)
 page.locator('#search').fill('FD-001 熱');page.wait_for_timeout(250);assert page.locator('.card').count()==1
 page.locator('#resetFilters').click();page.locator('#status').select_option('missing');expect(page.locator('#count')).to_contain_text('175');expect(page.locator('.card img')).to_have_count(0)
 page.locator('#resetFilters').click();page.locator('#status').select_option('review');expect(page.locator('#count')).to_contain_text('50');page.locator('#next').click();expect(page.locator('.card')).to_have_count(10)
 page.locator('#resetFilters').click();page.locator('#release').select_option('08_D_Children_Ver_II');page.locator('#status').select_option('saved');expect(page.locator('.card')).to_have_count(9)
 page.locator('#resetFilters').click();page.locator('#search').fill('完全不存在的卡片999999');page.wait_for_timeout(250);assert page.locator('.empty').count()==1
 page.locator('#resetFilters').click();page.set_viewport_size({'width':390,'height':844});page.wait_for_timeout(200)
 assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'), 'mobile overflow'
 page.screenshot(path=str(temp/'devilchildren-translation-mobile.png'),full_page=False)
 assert not errors,errors
 browser.close()
print('BROWSER CHECKS PASSED: image rendering, Chinese text, search, release/status filters, pagination, empty state, mobile width',flush=True)
(d/'validation_report.json').write_text(json.dumps({'data_checks':'passed','browser_checks':'passed','javascript_errors':errors,'manifest_entries':1156,'downloaded_images':981,'missing_images':175,'checked':['CSV encoding and row counts','one output entry per manifest entry','original image links exist','HTML JSON preserves Chinese/Japanese text','first page image loading','multiword search','missing/review/release filters','pagination','empty search result','390px mobile layout'],'scope':'Output integrity and interface checks; does not certify all OCR or translation content.'},ensure_ascii=False,indent=2),encoding='utf-8')
