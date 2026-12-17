"""Retain every literal heading slot and present only reviewed CLML source characters."""
def source_heading_text(n):
 if n.tag=='{http://www.legislation.gov.uk/namespaces/legislation}Character':
  assert dict(n.attrib)=={'Name':'NonBreakingSpace'} and not list(n) and not n.text
  return '\u00a0'
 return (n.text or '')+''.join(source_heading_text(c)+(c.tail or '') for c in n)
