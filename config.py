"""Keep personal files out of the checkout, including generated device plugins."""
import argparse
import ipaddress
import json
import os
from pathlib import Path
import secrets
import shutil

ROOT = Path(__file__).resolve().parent
PORT = int(os.environ.get('FOLIO_PORT') or 18746)
if not 1024 <= PORT <= 65535:
    raise ValueError('FOLIO_PORT must be a port between 1024 and 65535')
DATA = Path(os.environ.get('FOLIO_HOME') or Path.home()/'.folio-kindle').expanduser().resolve()
if DATA.is_relative_to(ROOT):
    raise ValueError('FOLIO_HOME 必须位于代码仓库之外')
DATA.mkdir(parents=True, exist_ok=True, mode=0o700)
DAILY = DATA/'daily'
if (DATA/'daily-path.txt').is_file():
    DAILY = Path((DATA/'daily-path.txt').read_text('utf8'))
else:
    DAILY.mkdir(exist_ok=True)
PAIR = DATA/'pair.json'

def home_address(value):
    ip = ipaddress.IPv4Address(value)
    if not any(ip in ipaddress.ip_network(net) for net in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')):
        raise ValueError('请填写电脑在家庭网络中的 IPv4 地址')
    return str(ip)

def load_pair():
    if not PAIR.exists():
        return '', ''
    pair = json.loads(PAIR.read_text('utf8'))
    return home_address(pair['host']) if pair['host'] else '', pair['key']

def configure(host):
    _, key = load_pair()
    key = key or secrets.token_hex(32)
    folder = DATA/'device'/'bookdrop.koplugin'
    if host:
        host = home_address(host)
        folder.mkdir(parents=True, exist_ok=True)
        for name in ('_meta.lua', 'main.lua', 'receive.lua', 'highlights.lua'):
            shutil.copyfile(ROOT/'bookdrop.koplugin'/name, folder/name)
        (folder/'pair.lua').write_text(
            f'return {{url="http://{host}:{PORT}", key="{key}"}}\n', 'ascii')
        print('请将此文件夹完整复制到 Kindle 的 koreader/plugins 目录', folder)
    PAIR.write_text(json.dumps(dict(host=host, key=key)), 'utf8')

def set_daily(directory):
    path = directory.expanduser().resolve()
    if not path.is_dir() or path.is_relative_to(ROOT):
        raise ValueError('请选择程序目录外已有的日记文件夹')
    (DATA/'daily-path.txt').write_text(str(path), 'utf8')

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='配置页间，完成后重启 desk.py')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--host', type=home_address, help='电脑的家庭 IPv4 地址')
    mode.add_argument('--local', action='store_true', help='关闭家庭网络监听')
    parser.add_argument('--daily', type=Path, help='现有的 Obsidian 日记目录')
    args = parser.parse_args()
    if args.daily:
        path = args.daily.expanduser().resolve()
        set_daily(path)
        DAILY = path
    if args.host or args.local:
        configure(args.host or '')
    print('个人数据', DATA)
    print('日记目录', DAILY)
