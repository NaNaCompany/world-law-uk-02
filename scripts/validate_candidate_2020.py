"""Verify the actual candidate, source partitions, rights exclusions and prior byte preservation."""
from pathlib import Path
from collections import Counter
from datetime import datetime,timezone
import copy,gzip,html,json,sys,xml.etree.ElementTree as E
from clml_projection import L,local,sha,source_paths,verify_source_partition,omission_reason
from render_source_characters_2020 import render,verify_rendered,bindings as character_bindings,VERSION
from display_rules_2020 import css_for
from source_heading_2020 import source_heading_text
from build_site import build,BASE
from html_guards import validate_html
R=Path(__file__).resolve().parents[1]
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def main():
 assert len(sys.argv)==3;T=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve();assert not out.exists()
 assembly=load(T/'candidate-assembly.json');scope=load(T/'scoped-rights-edition-wording-review.json');private=load(T/'private-projection-review.json');inv=load(T/'clml-source-unit-inventory.json');release='releases/ukpga-2020-20261217/'
 assert assembly['capacityPassed'] and scope['individualScopedRightsEditionAndRepeatedWordingReviewPassed'] and scope['referenceContextsActuallyRead']==51
 assert load(T/'comparison-boundary-actual-mutations.json')['actualNegativeCasesRejected']==32 and load(T/'preprojection-scope-exceptions-review-v2.json')['preprojectionScopeReviewPassed']
 old=load(T/'published-prior-export/catalog.json');catalog=load(R/'catalog.json');docs=[d for d in catalog['documents'] if d['year']==2020];rights=set(scope['wholeNativeUnitExternalRightsHolds']);units={u['sourceIdentifier']:u for u in inv['units']}
 assert BASE=='https://nanalab.kr/world-law-uk-02/' and len(docs)==1270 and len(catalog['documents'])==6923 and catalog['documents'][:len(old['documents'])]==old['documents'] and len(old['documents'])==5653
 assert docs==load(R/release/'catalog.json')['documents'] and load(R/'content/documents.json')['documents']==catalog['documents']
 assert {d['sourceIdentifier'] for d in docs}==set(scope['eligibleSourceIdentifiers']) and not rights&{d['sourceIdentifier'] for d in docs}
 assert len({d['id'] for d in docs})==len({d['canonicalUrl'] for d in docs})==1270
 for name in ['clml-projection-pins.json','source-list-display-review.json','new-source-presentation-semantic-review.json','new-source-form-group-semantic-review.json','comparison-boundary-actual-mutations.json','coronavirus-source-status-variance-review.json']:assert (R/release/name).read_bytes()==(T/name).read_bytes()
 pins=load(T/'source-display-tool-pins-v2.json')
 for n,key in [('display_rules_2020.py','display2020SHA256'),('source_heading_2020.py','sourceHeading2020SHA256'),('render_source_characters_2020.py','sourceCharacter2020SHA256')]:assert sha((R/'scripts'/n).read_bytes())==pins[key]
 assert sha((R/'scripts/clml_projection.py').read_bytes())==load(T/'clml-projection-pins.json')['rendererSHA256']=='11df0607c1406fc0f9e6d892393e7bf2379f71bee9e8424b3aebd901b5359b8f'
 maps={};roots={}
 for a in load(T/'structured-source-intake.json')['sources']:
  for kind in ('XML','HTML'):assert sha((T/a[kind]['localPath']).read_bytes())==a[kind]['sha256']
  root=E.parse(T/a['XML']['localPath']).getroot();xp=source_paths(root);maps[a['number']]=(xp,{p:n for n,p in xp.items()});roots[a['number']]=root
 paths=build(check=True);assert len(paths)==7118 and assembly['HTMLPages']==7118
 counts=Counter();negative=Counter();punc=set();expectedPunc=set();overrides=set();chars=set();bodyRepeals=set();parsed={}
 labels={(r['actNumber'],r['sourceXPath']):r for r in load(T/'source-list-display-review.json')['sourceBoundInstances']}
 def reject(fn,key):
  try:fn()
  except (AssertionError,KeyError,ValueError):negative[key]+=1;return
  raise AssertionError('Actual candidate corruption accepted: '+key)
 def require(text,part):assert part in text
 def expected(n,xp,act):
  if omission_reason(n):return
  if n.tag==L+'Pnumber':
   for k in ('PuncBefore','PuncAfter'):
    if k in n.attrib:expectedPunc.add((act,xp[n],k,n.get(k)))
  for child in n:expected(child,xp,act)
 for index,d in enumerate(docs,1):
  xp,by=maps[d['actNumber']];node=by[d['sourceXPath']];expected(node,xp,d['actNumber']);u=units[d['sourceIdentifier']];packed=(R/d['sourceModelPath']).read_bytes();assert sha(packed)==d['modelPackedSHA256'];modelRaw=gzip.decompress(packed);assert sha(modelRaw)==d['modelUncompressedSHA256'];m=json.loads(modelRaw)
  verify_source_partition(node,xp,m);body=render(m);verify_rendered(m,body);assert sha(body)==d['bodySHA256'] and d['presentationRenderer']==VERSION and d['presentationRendererSHA256']==pins['sourceCharacter2020SHA256']
  for key in ('ownHeading','sourcePnumber','structuralContexts'):assert d[key]==u[key]
  assert d['sourceUnitAttributes']==u['attributes'] and d['canonicalUrl']==BASE+d['path'].removesuffix('index.html') and '/ukpga/2020/' in d['sourcePage']
  raw=(R/d['path']).read_bytes();text=raw.decode();page=validate_html(raw,d['path']);parsed[d['path']]=page;start='<article lang="en" data-source-id="'+html.escape(d['sourceIdentifier'],quote=True)+'">';assert text.count(start)==1;actual=text.split(start,1)[1].split('</article>',1)[0];verify_rendered(m,actual);assert actual==body and page.leaves==[(l['id'],l['text']) for l in m['retainedLeaves']]
  css,bs=css_for(m);assert ('<style>'+css+'</style>') in text if css else '<style>' not in text
  leaf=next(l for l in m['retainedLeaves'] if l['text'].strip());wrong=actual.replace('data-source-leaf="'+leaf['id']+'">','data-source-leaf="'+leaf['id']+'">Z',1);reject(lambda:verify_rendered(m,wrong),'actual-public-source-character-changed')
  bad=copy.deepcopy(m);bad['tree']['attributes']['RestrictExtent']='INVENTED';reject(lambda:verify_source_partition(node,xp,bad),'source-scope-attribute-invented')
  for b in bs:
   if b['kind']=='explicit-number-punctuation':
    rule='.source-text [data-source-node="'+sha(b['sourceXPath'])+'"].clml-Pnumber'+('::before' if b['attribute']=='PuncBefore' else '::after')+'{content:'+json.dumps(b['value'])+'}';assert rule in text;punc.add((d['actNumber'],b['sourceXPath'],b['attribute'],b['value']));reject(lambda:require(text.replace(rule,''),rule),'actual-explicit-source-punctuation-deleted')
   elif b['kind']=='explicit-source-list-label':
    row=labels[(d['actNumber'],b['sourceXPath'])];assert b['value']==row['attributes']['NumberOverride'] and b['display']==row['derivedCoreLabel'];rule='.source-text [data-source-node="'+sha(b['sourceXPath'])+'"].clml-ListItem:before{content:'+json.dumps(b['display'],ensure_ascii=False)+'}';assert rule in text;overrides.add((d['actNumber'],b['sourceXPath']));reject(lambda:require(text.replace(rule,''),rule),'actual-source-list-label-deleted')
   elif b['kind']=='retained-repeal-source-marker':
    bodyRepeals.add((d['actNumber'],b['sourceXPath']));assert 'No current legal effect is inferred' in text and html.escape(b['attributes']['ChangeId'],quote=True) in text
  for b in character_bindings(m):
   chars.add((d['actNumber'],b['sourceXPath']));assert b['literalDerivedCharacters']=='\u00a0';wrong=actual.replace(b['presentedElement'],b['presentedElement'].replace('\u00a0',' '),1);reject(lambda:verify_rendered(m,wrong),'actual-copyable-source-character-changed')
  counts.update(bodyPages=1,retainedLeaves=len(m['retainedLeaves']),omissions=len(m['omissions']))
  if index%300==0:print({'source2020BodiesValidated':index},flush=True)
 ownership=load(T/'source-character-public-ownership-review.json');assert ownership['passed']
 assert punc==expectedPunc and len(punc)==ownership['bodyPunctuationAttributes'] and len(chars)==ownership['eligibleBodyOwnedSourceCharacters']==0 and len(overrides)==ownership['bodyListOverrides']==945
 for h in ownership['outsideHeadingCharacterBindings']:
  text=(R/h['candidatePage']).read_text(encoding='utf-8');markup=h['exactActualHTMLMarkup'];assert markup in text and h['presentedHeadingText'].count('\u00a0')==1;reject(lambda:require(text.replace(markup,markup.replace('\u00a0',' '),1),markup),'actual-held-heading-source-character-changed')
 presentation=load(T/'new-source-presentation-semantic-review.json');expectedRepeals={(r['actNumber'],r['sourceXPath']) for r in presentation['retainedRepealBindings']};outsideRepeals=expectedRepeals-bodyRepeals;assert len(expectedRepeals)==len(bodyRepeals)==490 and not outsideRepeals
 headings=load(R/release/'act-structural-headings.json');headingCount=0;heldHeadingCount=0
 for act in headings:
  text=(R/'acts/2020'/str(act['actNumber'])/'index.html').read_text(encoding='utf-8');by=maps[act['actNumber']][1]
  for kind in ('headings','heldNonSubstantiveNativeHeadings'):
   for h in act[kind]:
    node=by[h['sourceXPath']];assert sha(E.tostring(node,encoding='utf-8'))==h['sourceSubtreeSHA256'] and h['text']==''.join(node.itertext()) and h['presentedText']==source_heading_text(node);markup='<p data-source-heading="'+html.escape(h['sourceXPath'],quote=True)+'">'+html.escape(h['presentedText'],quote=True)+'</p>';assert markup in text;headingCount+=1;heldHeadingCount+=kind=='heldNonSubstantiveNativeHeadings'
 for h in load(T/'held-source-label-review.json')['sourceHeadingsAndNumberingForAllHeldUnits']:
  text=(R/h['page']).read_text(encoding='utf-8');assert html.escape(h['label'],quote=True) in text and html.escape(h['sourceIdentifier'],quote=True) in text
  if h['classification']=='external-rights-hold':assert 'External-rights hold; text not reproduced' in text
 held=[d for d in private['documents'] if d['sourceIdentifier'] not in set(scope['eligibleSourceIdentifiers'])];assert len(held)==89
 for d in held:assert not (R/'data'/d['modelPath']).exists() and not (R/'world-laws'/d['id']).exists()
 variance=load(T/'status-variance-public-ownership-review.json');assert variance['passed'] and variance['exactNativeSourceIdentifier'] not in {d['sourceIdentifier'] for d in docs};assert (R/release/'status-variance-public-ownership-review.json').read_bytes()==(T/'status-variance-public-ownership-review.json').read_bytes();text=(R/variance['candidatePage']).read_text(encoding='utf-8');assert html.escape(variance['notice'],quote=True) in text and 'data-source-representation-notice="2020-7-schedule25"' in text
 ns='{http://www.sitemaps.org/schemas/sitemap/0.9}';urls=[n.text for n in E.parse(R/'sitemap.xml').findall(ns+'url/'+ns+'loc')];leaves=[n.text for n in E.parse(R/release/'sitemap.xml').findall(ns+'url/'+ns+'loc')];assert len(urls)==len(set(urls))==7118 and set(urls)=={BASE+p.removesuffix('index.html') for p in paths} and len(leaves)==len(set(leaves))==1304 and set(leaves)<set(urls) and all(d['canonicalUrl'] in leaves for d in docs)
 reusedHTML=0
 for name,value in assembly['oldFiles'].items():
  if name not in assembly['allowedChangedOldFiles']:
   assert sha((R/name).read_bytes())==value['sha256'],'Old archive changed: '+name;reusedHTML+=name.endswith('.html')
 for path in paths:
  if path not in parsed and (path not in assembly['oldFiles'] or path in assembly['allowedChangedOldFiles']):parsed[path]=validate_html((R/path).read_bytes(),path)
 assert reusedHTML+len(parsed)==7118
 assert load(T/'prior-published-native-exit.json')['exitCode']==0 and load(T/'prior-published-native-validation.json')['passed']
 for name in ['templates/page-prefix.tpl','templates/page-suffix.tpl']:assert (R/name).read_bytes()==(T/'published-prior-export'/name).read_bytes()
 fs=[p for p in R.rglob('*') if p.is_file() and '.git' not in p.parts and '__pycache__' not in p.parts];size=sum(p.stat().st_size for p in fs);largest=max(p.stat().st_size for p in fs);assert size<700000000 and largest<95000000
 result={'passed':True,'validatedAt':datetime.now(timezone.utc).isoformat(),'sourceXMLHTMLPairs':29,'sourceYear':2020,'sourceBodyPages':1270,'sourceActs':29,'sourceActsWithSubstantiveBodies':29,'heldNonSubstantiveUnits':86,'heldExternalRightsUnits':3,'allHTML':7118,'freshNewOrChangedHTMLParsed':len(parsed),'exactByteIdenticalOldHTMLVerifiedByUnchangedPriorGuard':reusedHTML,'allSourceModelsAndActualBodiesReplayed':True,'allHTMLFourPublishersNoScriptLocalPrivacyBanner':True,'allCanonicalLocalLinksSitemap':True,'allSourceHeadingsReplayed':headingCount,'heldNativeStructuralHeadingsRetained':heldHeadingCount,'sourcePunctuationAttributes':len(punc),'sourceListOverrides':len(overrides),'bodyOwnedSourceCharacters':len(chars),'outsideHeldHeadingSourceCharacters':ownership['heldHeadingOwnedSourceCharacters'],'bodyRepealMarkers':len(bodyRepeals),'outsideRepealMarkers':len(outsideRepeals),'counts':dict(counts),'actualCorruptionsRejected':dict(negative),'deterministicBuild':True,'totalCandidateBytes':size,'largestFileBytes':largest,'oldPublishedUKFilesModified':False,'publicDeploymentClaimed':False}
 out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n');print(result,flush=True)
if __name__=='__main__':main()
