"""Verify a UK2023 storage candidate against its frozen official source entities."""
from pathlib import Path
from collections import Counter
import copy,gzip,html,json,sys,xml.etree.ElementTree as E
from clml_projection import L,local,sha,source_paths,verify_source_partition
from render_source_characters_2023 import render,verify_rendered,bindings as character_bindings,VERSION
from display_rules_2022 import css_for
from build_site import build,BASE
from html_guards import validate_html,Page
R=Path(__file__).resolve().parents[1]
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def main():
 assert len(sys.argv)==3,'Pass frozen UK2023 capture directory and a fresh output report'
 T=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve();assert not out.exists()
 assembly=load(T/'candidate-assembly.json');assert assembly['capacityPassed']
 scope=load(T/'scoped-rights-edition-wording-review.json');assert scope['individualScopedRightsEditionAndRepeatedWordingReviewPassed'] and scope['all28ReferenceContextsRead']
 comp=load(T/'official-html-event-diagnostic-v1.json');assert comp['equalWithinDiagnosticScope']==47 and comp['differencesHeldForSourceReview']==1;assert load(T/'dormant-assets-punctuation-source-review.json')['passedSourceDiscrepancyReview']
 for name in ['source-character-display-review.json','source-list-display-review.json']:assert load(T/name)['passed']
 inv=load(T/'clml-source-unit-inventory.json');private=load(T/'private-projection-review.json');pins=load(T/'clml-projection-pins.json');units={u['sourceIdentifier']:u for u in inv['units']};catalog=load(R/'catalog.json');docs=[d for d in catalog['documents'] if d['year']==2022];release='releases/ukpga-2022-20261217/'
 assert BASE=='https://nanalab.kr/world-law-uk-02/' and docs==load(R/release/'catalog.json')['documents']
 assert len(docs)==1919 and {d['id'] for d in docs}=={d['id'] for d in private['documents'] if d['eligibilityReview']=='substantive-candidate'}
 assert len({d['id'] for d in docs})==len({d['canonicalUrl'] for d in docs})==len({d['sourceIdentifier'] for d in docs})==1919
 assert load(R/'content/documents.json')['documents']==catalog['documents'] and len(catalog['documents'])==4449
 for name,expected in [('clml_projection.py',pins['rendererSHA256']),('render_source_characters_2023.py',sha((T/'render_source_characters_2023.py').read_bytes())),('display_rules_2022.py',load(T/'source-list-display-review.json')['newDisplaySHA256'])]:assert sha((R/'scripts'/name).read_bytes())==expected
 maps={};counts=Counter();negative=Counter();punc=set();overrides=set();chars=set();bullets=set()
 for a in load(T/'structured-source-intake.json')['sources']:
  for kind in ['XML','HTML']:assert sha((T/a[kind]['localPath']).read_bytes())==a[kind]['sha256']
  x=E.parse(T/a['XML']['localPath']).getroot();xp=source_paths(x);maps[a['number']]=(xp,{p:n for n,p in xp.items()})
 assert len(maps)==48
 paths=build(check=True);assert len(paths)==assembly['HTMLPages']==4570;parsed={}
 def reject(fn,label):
  try:fn()
  except (AssertionError,KeyError,ValueError):negative[label]+=1;return
  raise AssertionError('Actual corruption accepted: '+label)
 def require_rule(text,rule):assert rule in text
 fullLabels=load(T/'source-list-display-review.json')['sourceBoundInstances'];labelMap={(r['actNumber'],r['sourceXPath']):r for r in fullLabels}
 for i,d in enumerate(docs,1):
  xp,byPath=maps[d['actNumber']];u=units[d['sourceIdentifier']];node=byPath[d['sourceXPath']];packed=(R/d['sourceModelPath']).read_bytes();assert sha(packed)==d['modelPackedSHA256'];rawModel=gzip.decompress(packed);assert sha(rawModel)==d['modelUncompressedSHA256'];m=json.loads(rawModel)
  verify_source_partition(node,xp,m);body=render(m);verify_rendered(m,body);assert sha(body)==d['bodySHA256']
  assert d['presentationRenderer']==VERSION and d['presentationRendererSHA256']==sha((R/'scripts/render_source_characters_2023.py').read_bytes())
  for field in ['ownHeading','sourcePnumber','structuralContexts']:assert d[field]==u[field]
  assert d['sourceUnitAttributes']==u['attributes'] and d['canonicalUrl']==BASE+d['path'].removesuffix('index.html') and '/ukpga/2022/' in d['sourcePage']
  raw=(R/d['path']).read_bytes();text=raw.decode();page=validate_html(raw,d['path']);parsed[d['path']]=page
  start='<article lang="en" data-source-id="'+html.escape(d['sourceIdentifier'],quote=True)+'">';assert text.count(start)==1
  actual=text.split(start,1)[1].split('</article>',1)[0];verify_rendered(m,actual);assert actual==body and page.leaves==[(l['id'],l['text']) for l in m['retainedLeaves']]
  css,bindings=css_for(m);assert ('<style>'+css+'</style>') in text if css else '<style>' not in text
  assert not d['ownHeading'] or html.escape(d['ownHeading'],quote=True) in text
  leaf=next(l for l in m['retainedLeaves'] if l['text'].strip());wrong=actual.replace('data-source-leaf="'+leaf['id']+'">','data-source-leaf="'+leaf['id']+'">Z',1);reject(lambda:verify_rendered(m,wrong),'actual-public-retained-source-character-changed')
  bad=copy.deepcopy(m);bad['tree']['attributes']['RestrictExtent']='INVENTED';reject(lambda:verify_source_partition(node,xp,bad),'source-extent-invented')
  for b in bindings:
   if b['kind']=='explicit-number-punctuation':
    sel='.source-text [data-source-node="'+sha(b['sourceXPath'])+'"].clml-Pnumber';pseudo='::before' if b['attribute']=='PuncBefore' else '::after';rule=sel+pseudo+'{content:'+json.dumps(b['value'])+'}';assert rule in text;punc.add((d['id'],b['sourceXPath']));reject(lambda:require_rule(text.replace(rule,rule.replace('content:','content:"WRONG";x:')),rule),'actual-explicit-number-punctuation-changed')
   if b['kind']=='explicit-source-list-label':
    row=labelMap[(d['actNumber'],b['sourceXPath'])];assert b['value']==row['attributes']['NumberOverride'] and b['display']==row['derivedCoreLabel'];rule='.source-text [data-source-node="'+sha(b['sourceXPath'])+'"].clml-ListItem:before{content:'+json.dumps(row['derivedCoreLabel'],ensure_ascii=False)+'}';assert rule in text;overrides.add((d['id'],b['sourceXPath']));reject(lambda:require_rule(text.replace(rule,''),rule),'actual-source-list-override-deleted')
   if b['kind']=='source-bullet-list':
    rule='.source-text [data-source-node="'+sha(b['sourceXPath'])+'"]>.clml-ListItem{display:list-item;list-style-type:disc;list-style-position:outside}';assert rule in text;bullets.add((d['id'],b['sourceXPath']))
  for b in character_bindings(m):
   chars.add((d['id'],b['sourceXPath']));assert b['literalDerivedCharacters']=='\u00a0\u00a0';wrong=actual.replace(b['presentedElement'],b['presentedElement'].replace('\u00a0\u00a0',' '),1);reject(lambda:verify_rendered(m,wrong),'actual-copyable-source-structural-space-changed')
  counts.update(bodyPages=1,retainedLeaves=len(m['retainedLeaves']),omissions=len(m['omissions']))
  if i%300==0:print({'source2022BodiesValidated':i},flush=True)
 assert len(overrides)==12 and len(chars)==2
 assert len(punc)==0 and load(T/'actual-number-punctuation-ownership-review-v2.json')['sourceNodes']==1
 for a in inv['acts']:
  text=(R/'acts/2022'/str(a['number'])/'index.html').read_text(encoding='utf-8');byPath=maps[a['number']][1]
  for h in a['unassignedPrimaryTextForActOverviewNotDiscarded']:
   n=byPath[h['sourceXPath']];assert sha(E.tostring(n,encoding='utf-8'))==h['sourceSubtreeSHA256'] and html.escape(''.join(n.itertext()),quote=True) in text
 for path in paths:
  if path not in parsed:parsed[path]=validate_html((R/path).read_bytes(),path)
 ns='{http://www.sitemaps.org/schemas/sitemap/0.9}';urls=[n.text for n in E.parse(R/'sitemap.xml').findall(ns+'url/'+ns+'loc')];assert len(urls)==len(paths) and set(urls)=={BASE+p.removesuffix('index.html') for p in paths}
 relURLs=[n.text for n in E.parse(R/release/'sitemap.xml').findall(ns+'url/'+ns+'loc')];assert len(relURLs)==1972 and set(relURLs)<set(urls) and all(d['canonicalUrl'] in relURLs for d in docs)
 held=[d for d in private['documents'] if d['eligibilityReview']!='substantive-candidate'];assert len(held)==14 and not any(d['id'] in path for d in held for path in paths)
 fs=[p for p in R.rglob('*') if p.is_file() and '.git' not in p.parts and '__pycache__' not in p.parts];size=sum(p.stat().st_size for p in fs);largest=max(p.stat().st_size for p in fs);assert size<700000000 and largest<95000000
 heldReview=load(T/'held-source-label-and-discrepancy-correction.json');assert heldReview['passed'] and len(heldReview['sourceHeadingsAndNumberingForAllHeldUnits'])==14
 for h in heldReview['sourceHeadingsAndNumberingForAllHeldUnits']:
  text=(R/h['page']).read_text(encoding='utf-8');assert html.escape(h['label'],quote=True) in text and html.escape(h['sourceIdentifier'],quote=True) in text
 numberedHeld=[h for h in heldReview['sourceHeadingsAndNumberingForAllHeldUnits'] if h['sourcePnumberOrNumberAttributes'].get('PuncAfter')];assert len(numberedHeld)==1 and numberedHeld[0]['label']=='29A.'
 old=assembly['oldFiles'];allowed=set(assembly['allowedChangedOldFiles'])
 for name,binding in old.items():
  if name not in allowed:assert sha((R/name).read_bytes())==binding['sha256'],'Old archive changed: '+name
 oldCatalog=load(T/'published-prior-export/catalog.json');assert catalog['documents'][:len(oldCatalog['documents'])]==oldCatalog['documents']
 assert load(T/'prior-published-native-validation.json')['passed'] and load(T/'prior-published-native-exit.json')['exitCode']==0
 repealBindings=load(R/release/'display-source-bindings.json');repeals=[b for b in repealBindings if b['kind']=='retained-repeal-source-marker'];ownership=load(T/'retained-repeal-unit-ownership-review.json');assert ownership['passed'] and len(repeals)==ownership['candidateRetainedMarkers']==171 and ownership['outsideNativeHeadingMarkers']==3
 for h in ownership['headingBindings']:
  node=maps[h['actNumber']][1][h['sourceXPath']];assert dict(node.attrib)==h['attributes'] and sha(E.tostring(node,encoding='utf-8'))==h['sourceMarkerSHA256']
  assert html.escape(h['completeHeading'],quote=True) in (R/h['owningPage']).read_text(encoding='utf-8')
 assert load(R/release/'outside-native-change-markers.json')==ownership['headingBindings']
 for b in repeals:
  d=next(d for d in docs if d['id']==b['id']);text=(R/d['path']).read_text(encoding='utf-8');assert 'No current legal effect is inferred' in text and html.escape(b['attributes']['ChangeId'],quote=True) in text
 discrepancy=load(T/'dormant-assets-punctuation-source-review.json');special=[d for d in docs if d['actNumber']==5 and d['kind']=='schedule' and d['sourceIdentifier']=='http://www.legislation.gov.uk/id/ukpga/2022/5/schedule/1'];assert len(special)==1
 text=(R/special[0]['path']).read_text(encoding='utf-8');assert html.escape(discrepancy['notice'],quote=True) in text and 'data-source-representation-notice="2022-5-schedule1"' in text
 m=json.loads(gzip.decompress((R/special[0]['sourceModelPath']).read_bytes()));leaf=next(l for l in m['retainedLeaves'] if l['sourceXPath']==discrepancy['bound']['sourceAppendXPath'] and l['text']==';');assert leaf['text']==';'
 result={'passed':True,'sourceXMLHTMLPairs':48,'sourceYear':2022,'sourceBodyPages':1919,'sourceActs':48,'sourceActsWithSubstantiveBodies':48,'heldNonSubstantiveUnits':14,'allHTML':len(paths),'counts':dict(counts),'allSourceModelsAndActualBodiesReplayed':True,'allHTMLFourPublishersAndNoScriptAndLocalPrivacyAndBanner':True,'allCanonicalAndLocalLinksAndSitemap':True,'allOutsideUnitSourceHeadingsReplayed':True,'sourceNumberPunctuationNodes':len(punc),'sourceListOverrideLabels':len(overrides),'sourceDeclaredBulletLists':len(bullets),'sourceCopyableStructuralCharacters':len(chars),'actualCorruptionsRejected':dict(negative),'deterministicBuild':True,'totalCandidateBytes':size,'largestFileBytes':largest,'oldPublishedUKFilesModified':False,'publicDeploymentClaimed':False}
 out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n');print(result,flush=True)
if __name__=='__main__':main()
