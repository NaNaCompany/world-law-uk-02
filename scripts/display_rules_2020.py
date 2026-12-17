"""Display only source-declared CLML list and quotation attributes."""
import json
from clml_projection import local,sha

def css_for(model):
    rules=[]; inventory=[]
    def walk(n,parent=None):
        if n['kind']!='element':return
        name=local(n['qualifiedTag']); a=n['attributes']; selector='[data-source-node="'+sha(n['sourceXPath'])+'"]'
        if name=='OrderedList':
            assert set(a)<= {'Type','Decoration','Start'},a
            if 'Type' not in a:
                assert not a and n['children'] and all(c['kind']=='element' and local(c['qualifiedTag'])=='ListItem' and c['attributes'].get('NumberOverride') for c in n['children']),'Untyped ordered list requires an explicit reviewed label on every source item'
                typ=None
            else:typ={'alpha':'lower-alpha','roman':'lower-roman','arabic':'decimal','alphaUpper':'upper-alpha'}[a['Type']]
            decoration=a.get('Decoration','none'); assert decoration in ['parens','period','none']
            counter='n'+sha(n['sourceXPath'])[:16]; start=int(a.get('Start','1'))-1
            content={'parens':'"(" counter('+counter+','+typ+') ")"','period':'counter('+counter+','+typ+') "."','none':'counter('+counter+','+typ+')'}[decoration] if typ is not None else None
            if typ is not None:rules.extend([selector+'{counter-reset:'+counter+' '+str(start)+'}',selector+'>.clml-ListItem{counter-increment:'+counter+'}',selector+'>.clml-ListItem:before{content:'+content+'}'])
            inventory.append({'sourceXPath':n['sourceXPath'],'kind':name,'attributes':a,'cssCounter':counter})
        if name=='UnorderedList':
            assert set(a)<={'Decoration','Class'} and a.get('Decoration') in ['none','bullet']
            if a['Decoration']=='bullet':
                rules.append('.source-text '+selector+'>.clml-ListItem{display:list-item;list-style-type:disc;list-style-position:outside}')
                inventory.append({'sourceXPath':n['sourceXPath'],'kind':'source-bullet-list','attributes':a})
        if name=='ListItem' and 'NumberOverride' in a:
            value=a['NumberOverride'];assert isinstance(value,str) and __import__('re').fullmatch(r'(?:\([A-Za-z0-9]+\)|“?[A-Za-z0-9]+)',value),'Unreviewed explicit list label'
            assert parent is not None and local(parent['qualifiedTag'])=='OrderedList'
            decoration=parent['attributes'].get('Decoration','none')
            assert decoration in ['parens','period','none']
            display=value if value.startswith('(') and value.endswith(')') else '('+value+')' if decoration=='parens' else value+'.' if decoration=='period' else value
            rules.append('.source-text '+selector+'.clml-ListItem:before{content:'+json.dumps(display,ensure_ascii=False)+'}')
            inventory.append({'sourceXPath':n['sourceXPath'],'kind':'explicit-source-list-label','attribute':'NumberOverride','value':value,'decoration':decoration,'display':display})
        if name=='Repeal':
            assert set(a) in [{'ChangeId','CommentaryRef','RetainText'},{'ChangeId','CommentaryRef','RetainText','SubstitutionRef'},{'ChangeId','CommentaryRef','RetainText','Extent'}] and a.get('RetainText')=='true'
            if 'Extent' in a:assert a['Extent'] in {'E','E+N.I.','N.I.','E+W'}
            assert __import__('re').fullmatch(r'[A-Za-z0-9_-]+',a['ChangeId']) and a['CommentaryRef']
            assert all(c['kind']=='text' or (c['kind']=='element' and local(c['qualifiedTag']) in {'Repeal','Addition','Substitution'}) for c in n['children'])
            inventory.append({'sourceXPath':n['sourceXPath'],'kind':'retained-repeal-source-marker','attributes':a,'display':'Retained source text; official LegRepeal class has no decoration. Effect is not inferred; source markers are disclosed in page metadata.'})
        if name=='Character':
            assert a=={'Name':'NonBreakingSpace'} and not n['children'],'Unreviewed source structural character'
            inventory.append({'sourceXPath':n['sourceXPath'],'kind':'source-structural-character','attributes':a,'display':'literal DOM U+00A0 bound to official XHTML; separate pinned character presentation module'})
        if name=='Pnumber':
            explicit='.source-text '+selector+'.clml-Pnumber'
            for attribute,pseudo in [('PuncBefore','::before'),('PuncAfter','::after')]:
                if attribute in a:
                    assert a[attribute] in ['', '.', '(', ')', '.068.', '.070.', '.24.']
                    rules.append(explicit+pseudo+'{content:'+json.dumps(a[attribute])+'}')
                    inventory.append({'sourceXPath':n['sourceXPath'],'kind':'explicit-number-punctuation','attribute':attribute,'value':a[attribute]})
        if name=='BlockAmendment':
            fmt=a.get('Format'); assert fmt in ['double','single','none','default',None],fmt
            if fmt is None:assert not a,'Unreviewed attributes on an amendment with absent Format'
            if fmt in ['double','single']:
                left,right=('“','”') if fmt=='double' else ('‘','’')
                rules.extend([selector+':before{content:'+json.dumps(left)+'}',selector+':after{content:'+json.dumps(right)+'}'])
            inventory.append({'sourceXPath':n['sourceXPath'],'kind':name,'attributes':a,'display':'source-declared quotation format; default uses block indentation only'})
        for c in n['children']:walk(c,n)
    walk(model['tree']); return '\n'.join(rules),inventory
