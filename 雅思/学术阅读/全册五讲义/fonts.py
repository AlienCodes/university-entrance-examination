from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
for w in [415,690]:
 f=TTFont('CN.ttf')
 instantiateVariableFont(f,{"wght":w},inplace=True)
 f['name'].setName('IELTSCN'+str(w),6,3,1,0x409)
 f.save(str(w)+'.ttf')
