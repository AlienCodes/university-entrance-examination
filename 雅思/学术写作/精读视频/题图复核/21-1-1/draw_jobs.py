"""Render the IELTS 21 T1 Task 1 chart at the same 4K size as the lesson."""
import json
from pathlib import Path
from io import BytesIO
from PIL import Image
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
from matplotlib.lines import Line2D

ROOT = Path(__file__).resolve().parent
data = json.loads((ROOT / "us-jobs.json").read_text())
paper, dark, muted = "#F8F6EF", "#193F3C", "#48615D"
styles = {
    "制造业": ("#345D80", "o", "-"),
    "零售业": ("#A34B30", "s", (0, (5, 2.4))),
    "医疗保健": ("#007A72", "D", "-"),
    "农业": ("#79672C", "^", (0, (1.5, 2.1))),
}
fonts = Path("/usr/share/fonts/opentype/noto")
regular = FontProperties(fname=fonts / "NotoSansCJK-Regular.ttc")
bold = FontProperties(fname=fonts / "NotoSansCJK-Bold.ttc")
serif = FontProperties(fname=fonts / "NotoSerifCJK-Bold.ttc")
fig = plt.figure(figsize=(16, 9), dpi=240, facecolor=paper)
def text(x, y, string, size, font=regular, color=dark, **more):
    return fig.text(x, y, string, fontsize=size, fontproperties=font, color=color, **more)
text(.071,.913,"美国四个行业的就业变化",19,bold)
text(.928,.913,"剑桥雅思 21   /   Test 1   /   Task 1",13,regular,muted,ha="right")
fig.add_artist(Line2D([.071,.929],[.885,.885], transform=fig.transFigure, lw=1, color="#9EAFA3"))
text(.068,.777,"2020 年，零售与医疗保健并列第一",36,serif)
text(.071,.704,"岗位数（百万）",16,regular,muted)
ax = fig.add_axes([.110,.131,.596,.502], facecolor=paper)
ax.set_xlim(1958.5,2021.5); ax.set_ylim(0,21)
ax.set_xticks(data["years"]); ax.set_yticks([0,5,10,15,20])
ax.tick_params(axis="both", length=0, labelsize=17, colors=muted, pad=11)
ax.yaxis.grid(True,linewidth=.78,color="#C4CEC3")
ax.set_axisbelow(True)
for name, spine in ax.spines.items():
    if name=="bottom": spine.set_color("#8B9E91"); spine.set_linewidth(1.3)
    else: spine.set_visible(False)
for label, values in data["series"].items():
    colour, marker, style = styles[label]
    ax.plot(data["years"],values,color=colour,linewidth=2.7,linestyle=style,zorder=2)
    if label=="医疗保健":
        ax.scatter(data["years"][:-1],values[:-1],s=68,marker=marker,c=colour,edgecolors=paper,zorder=4,linewidth=1)
        ax.scatter([2020],[16],s=35,marker=marker,c=colour,edgecolors=paper,zorder=5,linewidth=.7)
    elif label=="农业":
        ax.scatter(data["years"],values,s=88,marker=marker,c=colour,edgecolors=paper,zorder=4,linewidth=1.2)
    else:
        ax.scatter(data["years"],values,s=91,marker=marker,facecolors=paper,edgecolors=colour,zorder=3,linewidth=2.1)
# A ranking beside the graph also serves as a large, labelled legend.
text(.742,.657,"2020 年",19,bold)
text(.929,.657,"百万个",13,regular,muted,ha="right")
for label, y in [("零售业",.562),("医疗保健",.455),("制造业",.348),("农业",.241)]:
    colour, marker, style = styles[label]
    fig.add_artist(Line2D([.744,.77],[y+.008,y+.008],linewidth=2.5,linestyle=style,color=colour,transform=fig.transFigure))
    fig.add_artist(Line2D([.757],[y+.008],marker=marker,markersize=6,markerfacecolor=(paper if label in ("零售业","制造业") else colour),markeredgecolor=colour,markeredgewidth=1.5,transform=fig.transFigure))
    text(.782,y,label,17,bold)
    text(.93,y-.002,str(data["series"][label][-1]),22,bold,colour,ha="right")
    fig.add_artist(Line2D([.742,.93],[y-.027,y-.027],transform=fig.transFigure,linewidth=.65,color="#D1D8CC"))
buffer = BytesIO()
fig.savefig(buffer, format="png", dpi=240, facecolor=paper)
buffer.seek(0)
with Image.open(buffer) as image:
    output = ROOT.parent.parent / "片尾插图成品" / "21-1-1.webp"
    image.convert("RGB").save(output, format="WEBP", lossless=True, method=6)
