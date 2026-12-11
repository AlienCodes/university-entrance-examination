"""Check the exact five-file ZIP and publish the 9–1 writing handouts on GitHub."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
from zipfile import ZipFile

from verify_figures import IDS, FILES, require

BASE=Path(__file__).resolve().parents[1]
NOTES=('每道题一个文件夹，每个文件夹恰有五份 PDF：视频同款精读、分步写作、逐句语法分析、范文评分报告和构思步骤。'
       '分步写作与构思步骤均收录英中范文。题干、原卷要求及中文译文均安排在讲解前；小作文附完整自制高清题图，大作文附与范文对应的主题图。'
       '评分报告按 IELTS Writing 公开四项标准给出教学评估及原文依据。下载 ZIP 即可一次取得全部文件，附校验清单。')


def digest(path):
    with path.open('rb') as file:
        return hashlib.file_digest(file,'sha256').hexdigest()


def publish(folder, sample=False):
    expected_keys=IDS[:2] if sample else IDS
    bundles=list(folder.glob('*.zip'))
    require(len(bundles)==1,'一个可一次下载的讲义 ZIP')
    expected_assets={p.name for p in folder.iterdir()}
    require(bundles[0].stat().st_size<2**31 and all(name.endswith(('.zip','.json','.tsv','.txt')) for name in expected_assets),'GitHub附件内容或大小')
    evidence=None
    for data in folder.glob('*.json'):
        values=json.loads(data.read_text(encoding='utf-8'))
        if isinstance(values,dict) and set(values)==set(expected_keys) and all(
                isinstance(v,dict) and set(v)==set(FILES) and all('source_rgb_sha256' in x for x in v.values()) for v in values.values()):
            evidence=values
            break
    require(evidence is not None,'缺独立成品图像回读记录')
    with ZipFile(bundles[0]) as package:
        files=[i.filename for i in package.infolist() if not i.is_dir()]
        require(len({n for n in files if n.lower().endswith('.pdf')})==len(expected_keys)*5,'每题应有五个唯一PDF')
        for key in expected_keys:
            b,t,k=key.split('-')
            sub=f'{b}-{t} {"小作文" if k=="1" else "大作文"}'
            members={Path(n).name:n for n in files if Path(n).parent.name==sub}
            require(len([n for n in files if Path(n).parent.name==sub])==5 and set(members)==set(FILES),key+' 文件夹')
            for kind,name in members.items():
                with package.open(name) as stream:
                    require(hashlib.file_digest(stream,'sha256').hexdigest()==evidence[key][kind]['pdf_sha256'],name+' 最终压缩包字节不同')
    checksum='SHA256SUMS.txt'
    names=sorted(expected_assets-{checksum})
    (folder/checksum).write_text(''.join(f'{digest(folder/name)}  {name}\n' for name in names),encoding='utf-8')
    release=runpy.run_path(str(BASE/'发布附件.py'))
    tag='ielts-writing-9-1-five-handouts-sample-v1' if sample else 'ielts-writing-9-1-five-handouts-v1'
    title='剑桥雅思9册 Test 1｜大小作文五类讲义样本' if sample else '剑桥雅思写作9–1册｜72篇 · 360份配图讲义'
    release['publish_files'](folder,tag,set(names)|{checksum},title,('本样包含第9册Test 1的大小作文，共10份。\n\n' if sample else '')+NOTES)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path);parser.add_argument('--sample',action='store_true')
    options=parser.parse_args();publish(options.folder,options.sample)
