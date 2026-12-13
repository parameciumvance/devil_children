"""Build a portable Traditional Chinese/Japanese card reference from local OCR caches.
The Japanese OCR remains intact; human-readable drafts and scan-specific review notes
are separate fields. Re-run with: py build_card_translation.py --root <collection>.
"""
import argparse,csv,json,re,unicodedata,collections,html,sys
sys.stdout.reconfigure(encoding="utf-8")
from pathlib import Path
from urllib.parse import quote

DEFAULT_ROOT=Path(r'C:\Users\user\Desktop\GoogleDrive\娛 GAME\DevilChildrenTCG')
RACES={'アクマ':'惡魔','ヨウマ':'妖魔','オニ':'鬼','リュウ':'龍','レイ':'靈','ボス':'首領','ミュート':'變異者','テンシ':'天使','カミ':'神','マジュウ':'魔獸','ケモノ':'野獸'}
RACE_CORRECTIONS={'才二':'オニ','オ二':'オニ','力三':'カミ','カ三':'カミ','ポス':'ボス','ホス':'ボス','ミュー卜':'ミュート','レィ':'レイ'}
RELEASES={
 '01_Goumaden':'Goumaden｜降魔傳',
 '02_Maohfuin':'Maohfuin｜魔王封印',
 '03_Messiah_Kakusei':'Messiah Kakusei｜救世主覺醒',
 '04_Maden_Fukkatsu':'Maden Fukkatsu｜魔傳復活',
 '05_Byakusei_no_Monshou':'Byakusei no Monshou',
 '06_Kakushin_Joshou':'Kakushin Joshou｜革新序章',
 '07_D_Children_Ver_I':'D-Children Ver. I',
 '08_D_Children_Ver_II':'D-Children Ver. II',
 '09_Promo_Cards':'Promo Cards｜宣傳卡'}

def read_json(file):return json.loads(file.read_text(encoding='utf-8'))
def center(line,axis):return sum(p[axis] for p in line['box'])/4

def metadata(ocr):
 kind='';race_ja='';race_zh='';notes=[]
 for line in ocr.get('full_lines',[]):
  if center(line,0)<.68 or center(line,1)>.155:continue
  t=unicodedata.normalize('NFKC',line['text']).strip()
  for word in ['仲魔','魔源','降魔','魔装','封魔']:
   if word in t:kind=word.replace('装','裝')
  if .075<center(line,1)<.15:
   candidate=RACE_CORRECTIONS.get(t,t)
   if candidate in RACES:
    race_ja=t;race_zh=RACES[candidate]
    if candidate!=t:notes.append('種族欄依常見 OCR 字形修正，仍須核對。')
 if not kind and race_zh:
  kind='仲魔';notes.append('類型依種族欄推定。')
 return kind,race_ja,race_zh,notes

def statistics(ocr,cropped,review):
 result={};notes=[];candidates={}
 for field,(lo,hi) in {'attack':(.748,.805),'hp':(.842,.89),'score':(.897,.947)}.items():
  values=[]
  for line in ocr.get('full_lines',[]):
   t=unicodedata.normalize('NFKC',line['text']).strip().replace(' ','')
   if center(line,0)>=.205 or not lo<center(line,1)<hi or line['confidence']<.95:continue
   if not re.fullmatch(r'[+\-−]?[0-9]{1,3}',t):continue
   n=int(t.replace('−','-'))
   if field=='score' and not 0<=n<=9:continue
   if field!='score' and (abs(n)>200 or n%10):continue
   values.append((n,line['confidence'],'全圖 OCR'))
  crop=cropped.get('fields',{}).get(field,{})
  if crop.get('value') is not None:values.append((crop['value'],crop['confidence'],'數值區 OCR'))
  if field in review.get('stats',{}):
   result[field]=review['stats'][field];notes.append(field+'：已看原圖。')
  elif values and len(set(v[0] for v in values))==1:
   result[field]=values[0][0]
  else:
   result[field]=None
   if values:notes.append(field+'：OCR 讀值互相矛盾，留空。')
  candidates[field]={'full_or_crop_candidates':values,'crop_raw':crop}
 return result,notes,candidates

def write_csv(file,rows,columns):
 with file.open('w',encoding='utf-8-sig',newline='') as f:
  writer=csv.writer(f);writer.writerow([label for key,label in columns])
  for row in rows:writer.writerow([row.get(key,'') if row.get(key) is not None else '' for key,label in columns])

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--root',type=Path,default=DEFAULT_ROOT);args=parser.parse_args()
 root=args.root;p=root/'card_text';p.mkdir(exist_ok=True)
 manifest=list(csv.DictReader((root/'download_manifest.csv').open(encoding='utf-8-sig',newline='')))
 raw_rows=[json.loads(l) for l in (p/'ocr_raw.jsonl').read_text(encoding='utf-8').splitlines()]
 ocr={r['image_sha256']:r for r in raw_rows};assert len(ocr)==len(raw_rows)
 stats_raw={r['image_sha256']:r for r in map(json.loads,(p/'ocr_stats_raw.jsonl').read_text(encoding='utf-8').splitlines())}
 cleaned={r['image_sha256']:r for r in read_json(p/'cleaned_effects.json')}
 names={(r['name_ja'],r['name_en']):r['name_zh_tw'] for r in read_json(p/'name_translations.json')}
 effects={**read_json(p/'effect_auto_translations.json'),**read_json(p/'effect_semantic_translations.json')}
 review=read_json(p/'image_reviewed_overrides.json')
 inventory=read_json(p/'effect_inventory.json')
 assert all(not r['text_ja'] or r['key'] in effects for r in inventory)
 results=[]
 for i,m in enumerate(manifest,1):
  assert (m['name_ja'],m['name_en']) in names
  r={'entry_id':i,'release':m['release'],'release_label':RELEASES.get(m['release'],m['release']),
     'section':m['section'],'card_id':m['card_id'],'name_ja':m['name_ja'],'name_zh_tw':names[(m['name_ja'],m['name_en'])],
     'name_en':m['name_en'],'source_status':m['status'],'local_file':m['local_file'],'image_sha256':m['stored_sha256'],
     'source_url':m['source_url'],'page_url':m['page_url'],'image_href':quote('../'+m['local_file'],safe='/') if m['local_file'] else '',
     'type_ocr':'','race_ja_ocr':'','race_zh_tw':'','attack':None,'hp':None,'score':None,'stat_notes':'','stats_raw_json':'',
     'effect_ja_ocr':'','effect_ja_corrected':'','effect_zh_tw':'','ocr_full_ja':'','ocr_effect_raw_ja':'','ocr_confidence':None,
     'translation_method':'','review_scope':'','review_status':'','needs_attention':False,'notes':''}
  if m['status']!='saved':
   r.update(effect_zh_tw='網站未提供此卡圖，無法提取卡面文字或翻譯效果。',review_status='網站缺圖',needs_attention=True,
            notes='僅依網站清單翻譯卡名。')
  else:
   assert (root/m['local_file']).is_file(),m['local_file'];assert m['stored_sha256'] in ocr
   o=ocr[m['stored_sha256']];assert o['status']=='ok';c=cleaned[m['stored_sha256']];v=effects.get(c['effect_key'],{})
   rv=review.get(m['stored_sha256'],{});kind,ja,zh,meta_notes=metadata(o)
   numeric,numeric_notes,candidates=statistics(o,stats_raw.get(m['stored_sha256'],{}),rv)
   effect_zh=v.get('text_zh_tw') or '效果欄未辨識出文字，可能為空白；請查看原圖。'
   if rv.get('text_zh_tw') is not None:effect_zh=rv['text_zh_tw']
   fixed=rv.get('text_ja_corrected')
   # Japanese OCR and image-reviewed text are independent fields.
   r.update(type_ocr=kind,race_ja_ocr=ja,race_zh_tw=zh,**numeric,
            stat_notes=' '.join(numeric_notes),stats_raw_json=json.dumps(candidates,ensure_ascii=False),
            effect_ja_ocr=c['text_ja'],effect_ja_corrected=fixed if fixed is not None else '',effect_zh_tw=effect_zh,
            ocr_full_ja=o['raw_text'],ocr_effect_raw_ja=o['body_text'],ocr_confidence=o['body_mean_confidence'],
            translation_method=v.get('method','no_effect_text_detected'),review_scope=rv.get('review_scope',''),
            review_status='有原圖核對' if rv else '譯稿待核對')
   if fixed is not None:r['display_ja']=fixed or '（效果欄空白）'
   else:r['display_ja']=c['text_ja'] or '（效果文字未辨識）'
   problems=[]
   if re.search('未辨識|未能|辨識不清|待核對|不完整|未完整|未確認|原文末尾|〔|僅辨識',effect_zh):problems.append('含未辨識或不確定片段。')
   if re.search('符號.*(對照|原圖|卡圖)|魔力.*(見原|所示)',effect_zh):problems.append('魔力符號請看原圖。')
   if kind=='仲魔' and any(numeric[k] is None for k in numeric):problems.append('部分數值未取得可靠讀值。')
   if o['body_mean_confidence']<.78 and not rv and c['text_ja']:problems.append('效果 OCR 信心值較低。')
   r['needs_attention']=bool(problems);r['notes']=' '.join(meta_notes+problems)
   if rv:r['notes']+=' 原圖核對限於所列範圍，其他欄位仍屬譯稿。'
  results.append(r)
 # Same ID may have alternate illustrations and appear in several releases.
 counts=collections.Counter(r['release'] for r in results);saved=[r for r in results if r['source_status']=='saved'];missing=[r for r in results if r['source_status']!='saved']
 flagged=[r for r in saved if r['needs_attention']];reviewed=[r for r in saved if r['review_scope']]
 summary={'manifest_entries':len(results),'saved_card_images':len(saved),'distinct_images_ocr':len(ocr),
          'distinct_nonempty_ocr_effects_translated':sum(bool(e['text_ja']) for e in inventory),
          'missing_images':len(missing),'visually_reviewed_distinct_scans':len(review),'entries_with_visual_review':len(reviewed),
          'entries_with_attention_flags':len(flagged),'release_counts':dict(counts),
          'blank_or_unrecognized_effect_entries':sum(r['translation_method']=='no_effect_text_detected' for r in saved),
          'numeric_fields_readable':{k:sum(r[k] is not None for r in saved) for k in ['attack','hp','score']},
          'translation_language':'zh-TW','translation_status':'繁體中文譯稿；部分效果／數值經原圖核對，並非全卡人工校對'}
 (p/'translation_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
 (p/'cards_bilingual.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
 columns=[('entry_id','清單序號'),('release','Release'),('section','區段'),('card_id','卡號'),('name_ja','卡名（日文）'),('name_zh_tw','卡名（繁體中文）'),('name_en','卡名（英文）'),
          ('type_ocr','卡片類型（OCR）'),('race_ja_ocr','種族（日文 OCR）'),('race_zh_tw','種族（中文譯稿）'),('attack','攻擊力（讀值）'),('hp','HP（讀值）'),('score','分數（讀值）'),('stat_notes','數值核對備註'),
          ('effect_ja_ocr','效果（日文 OCR 整理）'),('effect_ja_corrected','效果（日文原圖補正）'),('effect_zh_tw','效果（繁體中文譯稿）'),('review_status','核對狀態'),('review_scope','原圖核對範圍'),('notes','待核對說明'),
          ('ocr_confidence','效果 OCR 平均信心值'),('ocr_full_ja','卡片完整 OCR 原文'),('ocr_effect_raw_ja','效果欄 OCR 原文'),('local_file','本機卡圖（相對收藏根目錄）'),('source_url','來源卡圖'),('page_url','來源頁面'),('image_sha256','卡圖 SHA256')]
 write_csv(p/'卡片文字_日中對照.csv',results,columns)
 write_csv(p/'待核對卡片.csv',flagged,columns)
 write_csv(p/'網站缺圖清單.csv',missing,columns[:7]+columns[-3:-1])
 # Embed data: opening the HTML directly needs no server, package, or network.
 compact=[{k:r[k] for k in ['entry_id','release','release_label','section','card_id','name_ja','name_zh_tw','name_en','type_ocr','race_ja_ocr','race_zh_tw','attack','hp','score','effect_ja_ocr','effect_ja_corrected','effect_zh_tw','review_status','review_scope','notes','needs_attention','image_href','page_url','source_status','ocr_full_ja','ocr_effect_raw_ja']} for r in results]
 data=json.dumps(compact,ensure_ascii=False,separators=(',',':')).replace('<',chr(92)+'u003c').replace('>',chr(92)+'u003e').replace('&',chr(92)+'u0026')
 template=Path(__file__).with_name('card_reference_template.html').read_text(encoding='utf-8')
 output=template.replace('@@DATA@@',data).replace('@@SAVED@@',str(len(saved))).replace('@@MISSING@@',str(len(missing))).replace('@@ENTRIES@@',str(len(results)))
 (p/'卡片中文翻譯.html').write_text(output,encoding='utf-8')
 text=f'''卡片文字與繁體中文翻譯

入口：卡片中文翻譯.html（直接雙擊，用 Edge／Chrome 開啟；無須網路）
表格：卡片文字_日中對照.csv（UTF-8 BOM，Excel 可直接開啟）
檢查：待核對卡片.csv、網站缺圖清單.csv
資料：cards_bilingual.json、translation_summary.json

範圍
原下載清單 {len(results)} 筆，已下載卡圖 {len(saved)} 張；包含異圖、重印及跨 release 重複。
{len(ocr)} 張不同卡圖已完成日文 OCR；{sum(bool(e['text_ja']) for e in inventory)} 種非空 OCR 效果文字已產生繁中譯稿。
網站缺圖 {len(missing)} 筆，僅提供卡名翻譯，沒有虛構卡面效果。
{len(review)} 張不同掃描圖有原圖核對紀錄；僅核對紀錄所列條件、數字或效果。

閱讀方式
HTML 可依 release、核對狀態篩選，搜尋卡號、日／中／英文卡名與效果。
點擊卡圖可看原尺寸。日文先顯示原圖補正文（如有），否則顯示 OCR 整理結果；展開原文可查看原始辨識文字。
CSV 每筆與 download_manifest.csv 對應；同卡號可能有不同圖或屬於不同 release，不應僅用卡號去除重複。
攻擊力、HP、分數採可信 OCR 讀值或個別原圖核對值；讀不到或互相矛盾時留空，空白不代表 0。

用語
マスター＝玩家；仲魔＝仲魔；山札＝牌庫；手札＝手牌；トラッシュ＝棄牌區。
バトルサークル＝戰鬥區；ベンチ＝替補區；ハーモナイズ＝協調合體（部分譯文稱融合）。
ランクアップ＝升階；気絶＝擊倒／氣絕；ダメージカウンター＝傷害指示物；魔装＝魔裝／裝備。
此卡牌遊戲的屬性以卡面為準：熱、風、水、聖、闇等。
例如ジオ在這套卡牌中造成風屬性傷害，ブフ為水屬性；不套用其他作品的同名技能屬性。
○以無屬性魔力表述；其他彩色魔力符號未完整轉寫時，須對照原圖。
卡名與技能名採非官方中文意譯或音譯，日文名稱保留供查找。

品質說明
這是一份可供查閱的繁中譯稿，不是全卡人工校對的官方規則文本。
低解析度、反光、注音、彩色符號可能導致 OCR 漏字或誤讀；高信心值也不能保證規則正確。
部分條件依語意整理，明顯不確定的片段已註記；是否可操作、得分與數字請以原卡圖核實。
沒有辨識到效果文字的卡片，除已看圖確認空白者外，均註明「可能空白」，不宣稱確定無效果。
「有原圖核對」只代表所列範圍，不代表整張卡的所有文字與數值均已核對。
原圖、download_manifest.csv 與原始 OCR 均保留，未因翻譯改動或刪除。

追溯
ocr_raw.jsonl：日文辨識全文、效果欄、信心值及文字座標。
ocr_stats_raw.jsonl：數值區辨識候選結果；低信心值不直接作為卡片數值。
image_reviewed_overrides.json：逐張圖的原圖補正與核對範圍。
name_translations.json：日／英／中文名稱對照。
effect_*_translations.json：效果譯文，原始日文另行保留。
'''
 (p/'閱讀說明.txt').write_text(text,encoding='utf-8-sig')
 print(json.dumps(summary,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
