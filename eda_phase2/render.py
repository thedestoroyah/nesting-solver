"""Local visual QA using the installed office engine."""
from pathlib import Path
import win32com.client as win
from pywintypes import com_error
import pymupdf
from PIL import Image
out=Path('.cache/qa').resolve()
out.mkdir(parents=True,exist_ok=True)
pdf=out/'review.pdf'
office=win.DispatchEx('Word.Application')
try:
    office.Visible=False
    office.DisplayAlerts=0
    doc=office.Documents.Open(str(Path('EDA_DeepDive_Report.docx').resolve()),False,True)
    try:doc.ExportAsFixedFormat(str(pdf),17)
    finally:doc.Close(False)
finally:
    try:office.Quit()
    except com_error as err:
        if err.hresult not in (-2147023170,-2147023174,-2147417848):raise
with pymupdf.open(pdf) as d:
    print(len(d))
    for i,page in enumerate(d):
        pix=page.get_pixmap(matrix=pymupdf.Matrix(1.15,1.15))
        pix.save(str(out/f'page-{i+1}.png'))
        print(i+1,len(page.get_text()),page.get_text().splitlines()[1:3])
    for start in range(0,len(d),6):
        sheet=Image.new('RGB',(1470,1370),'#ccd4dc')
        for j in range(start,min(len(d),start+6)):
            im=Image.open(out/f'page-{j+1}.png')
            im.thumbnail((480,680))
            sheet.paste(im,(490*(j%3),685*((j-start)//3)))
        sheet.save(out/f'sheet-{start}.png')
