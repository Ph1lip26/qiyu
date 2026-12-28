"""Read values only. Never evaluate formulas or fetch external links."""
import zipfile,io,sys,re,xml.etree.ElementTree as ET

def rows(raw):
 out=[]
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  if len(z.infolist())>2048 or sum(f.file_size for f in z.infolist())>16*1024**2:raise ValueError('size')
  def tree(name):
   b=z.read(name)
   if b'<!' in b or b'\0' in b:raise ValueError('unsupported XML')
   return ET.fromstring(b)
  texts=[]
  if 'xl/sharedStrings.xml' in z.namelist():
   texts=[''.join(x.text or '' for x in item.findall('.//{*}t')) for item in tree('xl/sharedStrings.xml')]
  count=0
  for sheet in sorted(n for n in z.namelist() if re.fullmatch(r'xl/worksheets/sheet\d+\.xml',n)):
   out.append(sheet)
   for row in tree(sheet).findall('.//{*}row'):
    for cell in row.findall('{*}c'):
     val=cell.findtext('{*}v','') or ''
     if cell.get('t')=='s':val=texts[int(val)]
     if cell.get('t')=='inlineStr':val=''.join(x.text or '' for x in cell.findall('.//{*}t'))
     if val:
      item=cell.get('r','')+'='+val
      count+=len(item)+1
      if count>13900:raise ValueError('size')
      out.append(item)
 return '\n'.join(out)

if __name__=='__main__':
 try:print(rows(sys.stdin.buffer.read(8388609)))
 except Exception:sys.exit(1)
