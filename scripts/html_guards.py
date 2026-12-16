"""Replay retained CLML source, actual HTML, headings, links and integration guards."""
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit,unquote
from collections import Counter
import copy,gzip,hashlib,json,re,sys,xml.etree.ElementTree as ET
from clml_projection import L,sha,source_paths,verify_source_partition,verify_rendered,render
from build_site import build,BASE
from display_rules_2023 import css_for
R=Path(__file__).resolve().parents[1]
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
VOID={'area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'}
class Page(HTMLParser):
    def __init__(self):super().__init__(convert_charrefs=True);self.links=[];self.canonical=[];self.noscript=False;self.inNo=False;self.leaves=[];self.active=None;self.text=[];self.stack=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag not in VOID:self.stack.append(tag)
        if tag=='noscript':self.inNo=True
        if tag=='iframe' and self.inNo and a.get('src')=='https://www.googletagmanager.com/ns.html?id=GTM-NV2WWQXB':self.noscript=True
        if tag=='link' and a.get('rel')=='canonical':self.canonical.append(a['href'])
        if tag in ['a','link'] and a.get('href'):self.links.append(a['href'])
        if tag=='script' and a.get('src'):self.links.append(a['src'])
        if 'data-source-leaf' in a:assert self.active is None;self.active=(a['data-source-leaf'],len(self.stack));self.text=[]
    def handle_endtag(self,tag):
        if tag in VOID:return
        assert self.stack and self.stack[-1]==tag,('Mismatched HTML nesting',tag,self.stack[-3:])
        if self.active and self.active[1]==len(self.stack):self.leaves.append((self.active[0],''.join(self.text)));self.active=None
        self.stack.pop()
        if tag=='noscript':self.inNo=False
    def handle_data(self,s):
        if self.active:self.text.append(s)
def validate_html(raw,path):
    text=raw.decode('utf-8');p=Page();p.feed(text);p.close();assert not p.stack
    assert p.canonical==[BASE+path.removesuffix('index.html')] and p.noscript
    for required in ['G-2ZYSF0173P','GTM-NV2WWQXB','9f3423bb0d034d91bbe1a12afeff2429','ca-pub-9767176956440077','https://nanalab.kr/src_cdn/banner/astra.js','data-nana-local-guard','data-nana-url-privacy','http-equiv="Content-Security-Policy"']:
        assert required in text,required
    assert text.index('data-nana-local-guard')<text.index('https://nanalab.kr/src_cdn/banner/astra.js')
    assert 'noindex' not in text.lower()
    for href in p.links:
        u=urlsplit(href)
        if u.scheme or href.startswith('//') or href.startswith('#'):continue
        target=(R/path).parent/unquote(u.path)
        if not u.path:continue
        target=target.resolve();assert target.is_relative_to(R.resolve())
        if href.endswith('/'):target=target/'index.html'
        assert target.is_file(),('Missing local link',path,href)
    return p