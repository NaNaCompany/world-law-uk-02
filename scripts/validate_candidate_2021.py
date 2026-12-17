"""Replay all new native bodies against captured XML and preserve all old archive bytes."""
from pathlib import Path
from collections import Counter
import copy,gzip,html,json,sys,xml.etree.ElementTree as E
from clml_projection import L,local,sha,source_paths,verify_source_partition,omission_reason
from render_source_characters_2021 import render,verify_rendered,bindings as character_bindings,VERSION
from display_rules_2021 import css_for
from source_heading_2021 import source_heading_text
from build_site import build,BASE
from html_guards import validate_html
R=Path(__file__).resolve().parents[1]
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def main():
 assert len(sys.argv)==3
 T=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve();assert not out.exists()
 assembly=load(T/'candidate-assembly.json');assert assembly['capacityPassed']
 scope=load(T/'scoped-rights-edition-wording-review.json');assert scope['individualScopedRightsEditionAndRepeatedWordingReviewPassed'] and scope['all31ReferenceContextsRead']
 comp=load(T/'official-html-event-diagnostic-v7.json');assert comp['equalWithinDiagnosticScope']==32 and comp['differencesHeldForSourceReview']==3
 for name in ['new-source-presentation-semantic-review.json','source-list-display-review.json','source-bound-comparison-v7-negative-tests.json','armed-forces-source-punctuation-variance-review.json']:assert load(T/name)['passed']
 inv=load(T/'clml-source-unit-inventory.json');private=load(T/'private-projection-review.json');pins=load(T/'clml-projection-pins.json');units={u['sourceIdentifier']:u for u in inv['units']};catalog=load(R/'catalog.json');docs=[d for d in catalog['documents'] if d['year']==2021];release='releases/ukpga-2021-20261217/'
 assert BASE=='https://nanalab.kr/world-law-uk-02/' and docs==load(R/release/'catalog.json')['documents']
 assert len(docs)==1204 and len(catalog['documents'])==5653 and load(R/'content/documents.json')['documents']==catalog['documents']
 assert {d['id'] for d in docs}=={d['id'] for d in private['documents'] if d['eligibilityReview']=='substantive-candidate'}
 assert len({d['id'] for d in docs})==len({d['canonicalUrl'] for d in docs})==len({d['sourceIdentifier'] for d in docs})==1204
 for n,h in [('clml_projection.py',pins['rendererSHA256']),('render_source_characters_2021.py',sha((T/'render_source_characters_2021.py').read_bytes())),('display_rules_2021.py',load(T/'source-list-display-review.json')['newDisplaySHA256'])]:assert sha((R/'scripts'/n).read_bytes())==h
 maps={};roots={};counts=Counter();negative=Counter();punc=set();expectedPunc=set();overrides=set();chars=set();bodyRepeals=set();strongs=set()
 for a in load(T/'structured-source-intake.json')['sources']:
  for k in ['XML','HTML']:assert sha((T/a[k]['localPath']).read_bytes())==a[k]['sha256']
  x=E.parse(T/a['XML']['localPath']).getroot();xp=source_paths(x);maps[a['number']]=(xp,{p:n for n,p in xp.items()});roots[a['number']]=x
 assert len(maps)==35
 paths=build(check=True);assert len(paths)==5814==assembly['HTMLPages'];parsed={}
 def reject(fn,label):
  try:fn()
  except (AssertionError,KeyError,ValueError):negative[label]+=1;return
  raise AssertionError('Actual corruption accepted: '+label)
 def require_rule(text,rule):assert rule in text
 labelMap={(x['actNumber'],x['sourceXPath']):x for x in load(T/'source-list-display-review.json')['sourceBoundInstances']}
 def expected(node,xp,act):
  if omission_reason(node):return
  if node.tag==L+'Pnumber':
   for key in ['PuncBefore','PuncAfter']:
    if key in node.attrib:expectedPunc.add((act,xp[node],key,node.get(key)))
  for n in node:expected(n,xp,act)
 for i,d in enumerate(docs,1):
  xp,bypath=maps[d['actNumber']];u=units[d['sourceIdentifier']];node=bypath[d['sourceXPath']];expected(node,xp,d['actNumber']);packed=(R/d['sourceModelPath']).read_bytes();assert sha(packed)==d['modelPackedSHA256'];rawModel=gzip.decompress(packed);assert sha(rawModel)==d['modelUncompressedSHA256'];m=json.loads(rawModel)
  verify_source_partition(node,xp,m);body=render(m);verify_rendered(m,body);assert sha(body)==d['bodySHA256'] and d['presentationRenderer']==VERSION and d['presentationRendererSHA256']==sha((R/'scripts/render_source_characters_2021.py').read_bytes())
  for f in ['ownHeading','sourcePnumber','structuralContexts']:assert d[f]==u[f]
  assert d['sourceUnitAttributes']==u['attributes'] and d['canonicalUrl']==BASE+d['path'].removesuffix('index.html') and '/ukpga/2021/' in d['sourcePage']
  raw=(R/d['path']).read_bytes();text=raw.decode();page=validate_html(raw,d['path']);parsed[d['path']]=page;start='<article lang="en" data-source-id="'+html.escape(d['sourceIdentifier'],quote=True)+'">';assert text.count(start)==1;actual=text.split(start,1)[1].split('</article>',1)[0];verify_rendered(m,actual);assert actual==body and page.leaves==[(l['id'],l['text']) for l in m['retainedLeaves']]
  css,bindings=css_for(m);assert ('<style>'+css+'</style>') in text if css else '<style>' not in text
  leaf=next(l for l in m['retainedLeaves'] if l['text'].strip());wrong=actual.replace('data-source-leaf="'+leaf['id']+'">','data-source-leaf="'+leaf['id']+'">Z',1);reject(lambda:verify_rendered(m,wrong),'actual-public-retained-source-character-changed')
  bad=copy.deepcopy(m);bad['tree']['attributes']['RestrictExtent']='INVENTED';reject(lambda:verify_source_partition(node,xp,bad),'source-extent-invented')
  for b in bindings:
   if b['kind']=='explicit-number-punctuation':
    sel='.source-text [data-source-node="'+sha(b['sourceXPath'])+'"].clml-Pnumber';pseudo='::before' if b['attribute']=='PuncBefore' else '::after';rule=sel+pseudo+'{content:'+json.dumps(b['value'])+'}';assert rule in text;punc.add((d['actNumber'],b['sourceXPath'],b['attribute'],b['value']));reject(lambda:require_rule(text.replace(rule,''),rule),'actual-source-explicit-punctuation-rule-deleted')
   if b['kind']=='explicit-source-list-label':
    row=labelMap[(d['actNumber'],b['sourceXPath'])];assert b['value']==row['attributes']['NumberOverride'] and b['display']==row['derivedCoreLabel'];rule='.source-text [data-source-node="'+sha(b['sourceXPath'])+'"].clml-ListItem:before{content:'+json.dumps(row['derivedCoreLabel'],ensure_ascii=False)+'}';assert rule in text;overrides.add((d['actNumber'],b['sourceXPath']));reject(lambda:require_rule(text.replace(rule,''),rule),'actual-source-list-override-deleted')
   if b['kind']=='retained-repeal-source-marker':
    bodyRepeals.add((d['actNumber'],b['sourceXPath']));assert 'No current legal effect is inferred' in text and html.escape(b['attributes']['ChangeId'],quote=True) in text
  for b in character_bindings(m):
   chars.add((d['actNumber'],b['sourceXPath']));assert b['literalDerivedCharacters']=='\u00a0';wrong=actual.replace(b['presentedElement'],b['presentedElement'].replace('\u00a0',' '),1);reject(lambda:verify_rendered(m,wrong),'actual-copyable-source-structural-space-changed')
  def retainedStrong(n):
   if n['kind']!='element':return
   if n['qualifiedTag']==L+'Strong':
    strongs.add((d['actNumber'],n['sourceXPath']));assert actual.count('<strong class="clml-Strong" data-source-node="'+sha(n['sourceXPath'])+'"')==1
   for c in n['children']:retainedStrong(c)
  retainedStrong(m['tree']);counts.update(bodyPages=1,retainedLeaves=len(m['retainedLeaves']),omissions=len(m['omissions']))
  if i%300==0:print({'source2021BodiesValidated':i},flush=True)
 ownership=load(T/'source-character-display-ownership-review-v2.json');assert ownership['passed'] and ownership['actualSourceCharacterNodes']==ownership['outsideHeadingOwnedSourceCharacters']==10 and ownership['bodyOwnedSourceCharacters']==0
 assert punc==expectedPunc and len(punc)==3518 and len(overrides)==527 and len(chars)==0
 assert sha((R/'scripts/source_heading_2021.py').read_bytes())==ownership['sourceHeadingHelperSHA256']
 for h in ownership['headings']:
  node=maps[h['actNumber']][1][h['headingXPath']];presented=source_heading_text(node);assert presented==h['presentedText'] and presented.count('\u00a0')==1
  text=(R/h['candidatePage']).read_text(encoding='utf-8');markup='<p data-source-heading="'+html.escape(h['headingXPath'],quote=True)+'">'+html.escape(presented,quote=True)+'</p>';assert text.count(markup)==1
  wrong=text.replace(markup,markup.replace('\u00a0',' '),1);reject(lambda:require_rule(wrong,markup),'actual-outside-heading-source-character-changed')
 for a in load(R/release/'act-structural-headings.json'):
  text=(R/'acts/2021'/str(a['actNumber'])/'index.html').read_text(encoding='utf-8')
  for h in a['headings']:
   node=maps[a['actNumber']][1][h['sourceXPath']];assert sha(E.tostring(node,encoding='utf-8'))==h['sourceSubtreeSHA256'] and ''.join(node.itertext())==h['text']
   assert html.escape(source_heading_text(node),quote=True) in text
 for a in inv['acts']:
  text=(R/'acts/2021'/str(a['number'])/'index.html').read_text(encoding='utf-8');byPath=maps[a['number']][1]
  for h in a['unassignedPrimaryTextForActOverviewNotDiscarded']:
   n=byPath[h['sourceXPath']];assert sha(E.tostring(n,encoding='utf-8'))==h['sourceSubtreeSHA256'] and html.escape(''.join(n.itertext()),quote=True) in text
 for path in paths:
  if path not in parsed:parsed[path]=validate_html((R/path).read_bytes(),path)
 ns='{http://www.sitemaps.org/schemas/sitemap/0.9}';urls=[n.text for n in E.parse(R/'sitemap.xml').findall(ns+'url/'+ns+'loc')];relurls=[n.text for n in E.parse(R/release/'sitemap.xml').findall(ns+'url/'+ns+'loc')];assert len(urls)==len(paths) and set(urls)=={BASE+p.removesuffix('index.html') for p in paths} and len(relurls)==1244 and set(relurls)<set(urls) and all(d['canonicalUrl'] in relurls for d in docs)
 held=[d for d in private['documents'] if d['eligibilityReview']!='substantive-candidate'];assert len(held)==25 and not any(d['id'] in path for d in held for path in paths)
 for h in load(T/'held-source-label-review-v2.json')['sourceHeadingsAndNumberingForAllHeldUnits']:
  text=(R/h['page']).read_text(encoding='utf-8');assert html.escape(h['label'],quote=True) in text and html.escape(h['sourceIdentifier'],quote=True) in text
 outside=load(R/release/'outside-native-change-markers.json');outsideSet={(b['actNumber'],b['sourceXPath']) for b in outside};allRepeals={(a,n['sourceXPath']) for a in roots for n in load(T/'retained-vocabulary-review.json')['retainedRepealSourceNodes'] if n['actNumber']==a};assert len(allRepeals)==29 and bodyRepeals.isdisjoint(outsideSet) and bodyRepeals|outsideSet==allRepeals
 for b in outside:
  n=maps[b['actNumber']][1][b['sourceXPath']];assert dict(n.attrib)==b['attributes'] and sha(E.tostring(n,encoding='utf-8'))==b['sourceMarkerSHA256'];assert html.escape(b['completeHeading'],quote=True) in (R/b['owningPage']).read_text(encoding='utf-8')
 army=load(T/'armed-forces-source-punctuation-variance-review.json');special=next(d for d in docs if d['sourceIdentifier']==army['candidateSourceIdentifierRequiringNotice']);text=(R/special['path']).read_text(encoding='utf-8');assert html.escape(army['notice'],quote=True) in text and 'data-source-representation-notice="2021-35-schedule5"' in text;m=json.loads(gzip.decompress((R/special['sourceModelPath']).read_bytes()))
 for case in army['auditedScopedDifferenceCases']:assert any(l['sourceXPath']==case['sourceAppendXPath'] and l['text']==case['sourceAppendValue'] for l in m['retainedLeaves'])
 for n,v in assembly['oldFiles'].items():
  if n not in assembly['allowedChangedOldFiles']:assert sha((R/n).read_bytes())==v['sha256'],'Old archive changed: '+n
 old=load(T/'published-prior-export/catalog.json');assert catalog['documents'][:len(old['documents'])]==old['documents'] and len(old['documents'])==4449
 assert load(T/'prior-published-native-validation.json')['passed'] and load(T/'prior-published-native-exit.json')['exitCode']==0
 fs=[p for p in R.rglob('*') if p.is_file() and '.git' not in p.parts and '__pycache__' not in p.parts];size=sum(p.stat().st_size for p in fs);largest=max(p.stat().st_size for p in fs);assert size<700000000 and largest<95000000
 result={'passed':True,'sourceXMLHTMLPairs':35,'sourceYear':2021,'sourceBodyPages':1204,'sourceActs':35,'sourceActsWithSubstantiveBodies':33,'heldNonSubstantiveUnits':25,'allHTML':len(paths),'counts':dict(counts),'allSourceModelsAndActualBodiesReplayed':True,'allHTMLFourPublishersAndNoScriptAndLocalPrivacyAndBanner':True,'allCanonicalAndLocalLinksAndSitemap':True,'allOutsideUnitSourceHeadingsReplayed':True,'sourceNumberPunctuationNodes':len(punc),'sourceListOverrideLabels':len(overrides),'sourceCopyableStructuralCharacters':len(chars)+ownership['outsideHeadingOwnedSourceCharacters'],'bodyOwnedSourceCharacters':len(chars),'outsideHeadingSourceCharacters':10,'heldNativeStructuralHeadingsRetained':len(ownership['heldNativeHeadingsAdded']),'bodyStrongElements':len(strongs),'bodyRepealMarkers':len(bodyRepeals),'outsideRepealMarkers':len(outsideSet),'actualCorruptionsRejected':dict(negative),'deterministicBuild':True,'totalCandidateBytes':size,'largestFileBytes':largest,'oldPublishedUKFilesModified':False,'publicDeploymentClaimed':False}
 out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n');print(result,flush=True)
if __name__=='__main__':main()
