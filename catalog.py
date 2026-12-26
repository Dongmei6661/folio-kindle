"""Opt in to downloading the Project Gutenberg metadata feed. No book files."""
import csv
import gzip
from urllib.request import urlopen
from config import DATA

def update():
    dest = DATA/'pg_catalog.csv.gz'
    tmp = dest.with_suffix('.part')
    limit = 64 * 1024 * 1024
    with urlopen('https://www.gutenberg.org/cache/epub/feeds/pg_catalog.csv.gz', timeout=60) as r:
        data = r.read(limit+1)
    if len(data)>limit:
        raise ValueError('目录文件超过限制')
    tmp.write_bytes(data)
    with gzip.open(tmp, 'rt', encoding='utf-8-sig') as f:
        rows = csv.DictReader(f)
        if not {'Text#','Type','Language','Title','Authors','Subjects'}.issubset(rows.fieldnames or []):
            raise ValueError('目录格式不兼容')
        count = sum(1 for r in rows if r['Type']=='Text' and r['Language'] in ('zh','en'))
    if not count:
        raise ValueError('没有可用的书目')
    tmp.replace(dest)
    print('书目已更新，请重新启动页间。中英文条目数', count)

if __name__=='__main__':
    update()
