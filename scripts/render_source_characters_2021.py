"""Source-specific presentation for reviewed structural characters; raw leaf renderer unchanged."""
import html,re
from html.parser import HTMLParser
from clml_projection import local,sha,render as raw_render,verify_rendered as verify_raw_rendered
VERSION='clml-2021-source-character-presentation-v1'
# Exact observed legislation.gov.uk XML Name and official XHTML presentation.
# This is a presentation derivation, not a replacement of any literal source leaf.
CHARACTERS={'NonBreakingSpace':'\u00a0'}
def bindings(model):
 out=[]
 def walk(n):
  if n['kind']!='element':return
  if local(n['qualifiedTag'])=='Character':
   assert n['attributes']=={'Name':'NonBreakingSpace'} and not n['children'],'Unreviewed structural character name,attributes or children'
   key=sha(n['sourceXPath']);value=CHARACTERS[n['attributes']['Name']];empty='<span class="clml-Character" data-source-node="'+key+'"></span>'
   span='<span data-source-character="'+key+'" data-source-character-name="NonBreakingSpace" data-source-character-renderer="'+VERSION+'">'+html.escape(value,quote=False)+'</span>'
   out.append({'sourceXPath':n['sourceXPath'],'sourceAttributes':dict(n['attributes']),'sourceNodeID':key,'literalDerivedCharacters':value,'derivedCharacterCodepoints':['U+'+format(ord(c),'04X') for c in value],'rawEmptyElement':empty,'derivedSpan':span,'presentedElement':empty.removesuffix('</span>')+span+'</span>'})
  for c in n['children']:walk(c)
 walk(model['tree']);return out
def render(model):
 body=raw_render(model)
 for b in bindings(model):
  assert body.count(b['rawEmptyElement'])==1
  body=body.replace(b['rawEmptyElement'],b['presentedElement'],1)
 return body
def verify_rendered(model,body):
 class Characters(HTMLParser):
  def __init__(self):super().__init__(convert_charrefs=True);self.current=None;self.rows=[];self.text=[]
  def handle_starttag(self,t,a):
   a=dict(a)
   if 'data-source-character' in a:assert self.current is None;self.current=a;self.text=[]
  def handle_data(self,s):
   if self.current is not None:self.text.append(s)
  def handle_endtag(self,t):
   if self.current is not None:self.rows.append((self.current,''.join(self.text)));self.current=None
 parser=Characters();parser.feed(body);parser.close();expected=bindings(model)
 assert len(parser.rows)==len(expected) and parser.current is None
 for (attrs,value),b in zip(parser.rows,expected):
  assert attrs=={'data-source-character':b['sourceNodeID'],'data-source-character-name':'NonBreakingSpace','data-source-character-renderer':VERSION} and value==b['literalDerivedCharacters'],'Derived source character deleted,changed,reordered or attributed to a different source node'
 original=body
 for b in expected:
  assert original.count(b['presentedElement'])==1
  original=original.replace(b['presentedElement'],b['rawEmptyElement'],1)
 verify_raw_rendered(model,original);assert body==render(model),'Character presentation or retained source markup differs'
