"""Windowed entry point for the self-contained Windows release."""
import ctypes
import os
from pathlib import Path
import socket
import sys
import threading


def settings():
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    import config

    win = tk.Tk()
    win.title('Folio 页间 · 设置')
    win.iconbitmap(str(config.ROOT/'Folio.ico'))
    win.configure(bg='white')
    win.resizable(False, False)
    style = ttk.Style()
    style.theme_use('clam')
    style.configure('.', font=('Microsoft YaHei UI', 10), background='white')
    style.configure('TButton', padding=(10, 6), borderwidth=0, background='#edf1ff', foreground='#002fa7')
    style.configure('Title.TLabel', font=('Georgia', 30, 'bold'), foreground='#002fa7')
    panel = ttk.Frame(win, padding=24)
    panel.pack()
    def line(text, **opts):
        ttk.Label(panel, text=text, **opts).pack(anchor='w', pady=(7, 4))
    line('Folio.', style='Title.TLabel')
    line('家庭网络　/　仅限可信 Wi-Fi，HTTP 传输未加密')
    saved, _ = config.load_pair()
    options = []
    try:
        for addr in socket.gethostbyname_ex(socket.gethostname())[2]:
            try:
                options.append(config.home_address(addr))
            except ValueError:
                pass
    except OSError:
        pass
    network = tk.BooleanVar(value=bool(saved))
    host = tk.StringVar(value=saved or next(iter(options), ''))
    net = ttk.Frame(panel)
    net.pack(fill='x', pady=4)
    ttk.Checkbutton(net, text='启用家庭网络并生成 Kindle 插件', variable=network).pack(side='left')
    ttk.Combobox(net, textvariable=host, values=options, width=18).pack(side='right')
    line('选择电脑的家庭 IPv4 地址。保存后将 bookdrop.koplugin 文件夹\n复制到 Kindle 的 koreader/plugins 下，再重启 KOReader。')
    line('Obsidian　/　日记文件夹')
    daily = tk.StringVar(value=str(config.DAILY))
    def browse():
        folder = filedialog.askdirectory(parent=win, mustexist=True, initialdir=daily.get())
        if folder:
            daily.set(folder)
    paths = ttk.Frame(panel)
    paths.pack(fill='x')
    ttk.Entry(paths, textvariable=daily, state='readonly', width=46).pack(side='left')
    ttk.Button(paths, text='选择…', command=browse).pack(side='right')
    line('公开书目　/　仅更新 Project Gutenberg 元数据')
    def update():
        import catalog
        refresh.configure(state='disabled', text='正在下载书目…')
        def download():
            try:
                catalog.update()
                tip = '书目已更新，重启页间后生效'
            except Exception:
                tip = '更新失败，请检查网络后重试'
            win.after(0, lambda: refresh.configure(state='normal', text=tip))
        threading.Thread(target=download, daemon=True).start()
    refresh = ttk.Button(panel, text='更新中英文书目', command=update)
    refresh.pack(anchor='w', pady=5)
    line('更改设置后，请在「设备」中关闭电脑端服务，再双击页间。')
    def save():
        try:
            addr = config.home_address(host.get().strip()) if network.get() else ''
            if Path(daily.get()) != config.DAILY:
                config.set_daily(Path(daily.get()))
            if addr or saved:
                config.configure(addr)
            if addr:
                os.startfile(config.DATA/'device')
        except (ValueError, OSError) as exc:
            messagebox.showerror('未完成设置', str(exc), parent=win)
            return
        messagebox.showinfo('设置已保存','请关闭电脑端服务，再重新打开页间。',parent=win)
        win.destroy()
    ttk.Button(panel, text='保存设置', command=save).pack(anchor='e', pady=(10, 0))
    win.mainloop()


if __name__ == '__main__':
    ctypes.windll.user32.SetProcessDPIAware()
    try:
        if '--settings' in sys.argv:
            settings()
        else:
            import desk
            desk.launch()
    except Exception as exc:
        if '--quiet' in sys.argv:
            raise
        tip = '端口已被占用，请关闭另一份页间后重试。' if getattr(exc,'winerror',None)==10048 else str(exc)
        ctypes.windll.user32.MessageBoxW(None, tip, 'Folio 页间 · 启动失败', 16)
        sys.exit(1)
